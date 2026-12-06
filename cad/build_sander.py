#!/usr/bin/env python3
"""Build and inspect the DEVON 2231-1-104 external B-Rep in millimetres."""

import json
import math
import os
import struct
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

from OCP.TopoDS import TopoDS_Shape

if __package__:
    from . import ocp_kit as cad
else:
    import ocp_kit as cad

ROOT = Path(__file__).resolve().parents[1]
MESH = ROOT / "cad/devon_2231_mesh_1to1_nocord.stl"
SLICES = ROOT / "specs/sander_1to1_slices.json"
SPECS = ROOT / "specs/measurements.json"
STEP = ROOT / "cad/devon_2231_body.step"


def load_sections(rows):
    return {float(row["level_mm"]): [np.asarray(path) for path in row["contours"]]
            for row in rows}


def segments(paths):
    return np.concatenate([np.stack((path[:-1], path[1:]), axis=1) for path in paths])


def load_stl():
    """Use the calibrated binary triangles directly, with no vertex welding."""
    with MESH.open("rb") as source:
        header = source.read(84)
    count = struct.unpack_from("<I", header, 80)[0]
    record = np.dtype([("normal", "<f4", 3), ("points", "<f4", (3, 3)), ("attribute", "<u2")])
    if MESH.stat().st_size != 84 + 50 * count:
        raise ValueError("Unexpected calibrated STL size")
    return np.memmap(MESH, mode="r", dtype=record, offset=84, shape=(count,))["points"]


class Sections:
    def __init__(self, triangles, axis):
        self.triangles = triangles
        self.axis = axis
        self.xy = ((1, 2), (0, 2), (0, 1))[axis]
        self.low = triangles[:, :, axis].min(axis=1)
        self.high = triangles[:, :, axis].max(axis=1)

    def __call__(self, level):
        plane = level + 0.0001
        take = (self.low < plane) & (self.high >= plane)
        triangles = self.triangles[take].astype(float)
        forward = np.roll(triangles, -1, axis=1)
        height = triangles[:, :, self.axis]
        end = forward[:, :, self.axis]
        hit = (height >= plane) != (end >= plane)
        a, b = triangles[hit], forward[hit]
        fraction = (plane - a[:, self.axis]) / (b[:, self.axis] - a[:, self.axis])
        points = a + fraction[:, None] * (b - a)
        return points[:, self.xy].reshape(-1, 2, 2)


def crop_section(lines, axis, boundary, keep_above=True, cap=True):
    """Clip section segments at a partition and reconstruct its planar closure."""
    lines = lines.copy()
    space = lines[:, :, axis] - boundary
    inside = space >= 0 if keep_above else space <= 0
    intersect = np.flatnonzero(inside[:, 0] != inside[:, 1])
    crossing = lines[intersect, 0] + (lines[intersect, 1] - lines[intersect, 0]) * (
        space[intersect, 0] / (space[intersect, 0] - space[intersect, 1])
    )[:, None]
    lines[intersect, inside[intersect, 0].astype(int)] = crossing
    keep = lines[inside.any(axis=1)]
    if cap and len(crossing) >= 2:
        side = crossing[:, 1 - axis]
        keep = np.concatenate((keep, crossing[[side.argmin(), side.argmax()]][None]))
    return keep


def radial_profile(lines, count=112, smoothing=0.55, center=None):
    """Register the outer intersections of a nearly star-shaped section."""
    ends = lines.reshape(-1, 2)
    low, high = ends.min(axis=0), ends.max(axis=0)
    center = (high + low) / 2 if center is None else np.asarray(center)
    scale = np.maximum((high - low) / 2, 0.005)
    angle = np.arange(count) * (2 * np.pi / count)
    ray = np.column_stack((np.cos(angle), np.sin(angle))) * scale
    a = lines[:, 0] - center
    d = lines[:, 1] - lines[:, 0]
    denominator = ray[:, 0, None] * d[:, 1] - ray[:, 1, None] * d[:, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        r = (a[:, 0] * d[:, 1] - a[:, 1] * d[:, 0]) / denominator
        t = (a[:, 0] * ray[:, 1, None] - a[:, 1] * ray[:, 0, None]) / denominator
    radius = np.where((t >= -1e-6) & (t <= 1 + 1e-6) & (r > 0), r, -np.inf).max(axis=1)
    good = np.flatnonzero(np.isfinite(radius))
    if len(good) < count * 0.8:
        raise ValueError("Section cannot be registered as a closed contour")
    radius = np.interp(np.arange(count), good, radius[good], period=count)
    if smoothing:
        radius = gaussian_filter1d(radius, smoothing, mode="wrap")
    return center + radius[:, None] * ray


def skirt_section(lines, level):
    # Detached clamp hardware remains outside the principal skirt at Z=21..26.
    if level < 28:
        shell = lines[(np.abs(lines[:, :, 0]) < 44.8).all(axis=1)
                      & (np.abs(lines[:, :, 1]) < 31.5).all(axis=1)]
    elif level < 84:
        shell = lines
    else:
        # The pommel and cord guard are distinct components at waist height.
        shell = crop_section(lines, 0, -49, cap=False)
    if level >= 89:
        edge = -45 + (level - 89) * 7
        shell = crop_section(shell, 0, edge)
    outline = radial_profile(shell, smoothing=0.68)
    if level > 88.5:
        # The upper loft supplies the actual skin above the junction.
        mid = np.mean(outline, axis=0)
        outline = mid + (outline - mid) * (1 - 0.06 * (level - 88.5))
    return outline


def build_skin(slices, triangles):
    horizontal = load_sections(slices["horizontal_xy_by_z"])
    transverse = load_sections(slices["transverse_yz_by_x"])
    z_triangles = Sections(triangles, 2)
    x_triangles = Sections(triangles, 0)
    z_levels = np.array(sorted(set(
        [z for z in horizontal if 22 <= z <= 90]
        + [21.5, 22.6, 23.2, 24.8, 27, 29, 30.5, 31, 31.5, 88.5, 89.5, 90.6]
    )))
    lower = []
    for z in z_levels:
        lines = segments(horizontal[z]) if z in horizontal else z_triangles(z)
        try:
            outline = skirt_section(lines, z)
        except ValueError as exc:
            raise ValueError(f"Z={z:g}: {exc}") from exc
        lower.append(np.column_stack((outline, np.full(len(outline), z))))
    lower = cad.loft_closed_spline_sections(z_levels, np.asarray(lower))

    # Supplement the 2 mm source planes around the angled cap of the boot and
    # across the forebody, beyond the transverse range of the supplied JSON.
    x_levels = np.array(sorted(set(
        [x for x in transverse if x >= -104]
        + list(np.arange(-105.8, -103.9, 0.35))
        + list(range(-103, -74, 2))
        + list(np.arange(-15, 39, 1.5))
        + [39, 40, 41, 42, 43, 43.5, 44, 44.35, 44.55]
    )))
    upper = []
    for x in x_levels:
        lines = segments(transverse[x]) if x in transverse else x_triangles(x)
        if x >= -31:
            floor = 88.0
        else:
            floor = 80.0
        lines = crop_section(lines, 1, floor)
        try:
            outline = radial_profile(lines, smoothing=0.73)
        except ValueError as exc:
            raise ValueError(f"X={x:g}: {exc}") from exc
        if -31 <= x <= 31:
            # Sink the mating underside into the neck to keep the two fitted
            # skins in positive intersection without creating an external lip.
            blend = np.clip((94 - outline[:, 1]) / 6, 0, 1)
            outline[:, 0] *= 1 - 0.045 * blend
            outline[:, 1] -= 1.5 * blend
        upper.append(np.column_stack((np.full(len(outline), x), outline)))
    upper = cad.loft_closed_spline_sections(x_levels, np.asarray(upper))
    return lower, upper


def build_devon_sander(specs, slices) -> TopoDS_Shape:
    """Return the complete closed external sander solids for fixture modelling."""
    lower, upper = build_skin(slices, load_stl())
    return cad.make_compound((lower, upper))


if __name__ == "__main__":
    shape = build_devon_sander(json.loads(SPECS.read_text()), json.loads(SLICES.read_text()))
    print(cad.shape_metrics(shape), flush=True)
