#!/usr/bin/env python3
"""Extract calibrated DEVON housing sections and the cord-free reference mesh."""

import hashlib
import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")

import matplotlib
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import trimesh
from vtkmodules.vtkCommonCore import vtkIdList, vtkPoints
from vtkmodules.vtkCommonDataModel import vtkCellArray
from vtkmodules.vtkFiltersGeneral import vtkContourTriangulator

ROOT = Path(__file__).resolve().parent.parent
OBJ = ROOT / "refs/obj_4dec/DEVON-2231-1-104.obj"
SLICES = ROOT / "specs/sander_1to1_slices.json"
STL = ROOT / "cad/devon_2231_mesh_1to1_nocord.stl"
PLOT = ROOT / "renders/obj_slice_extraction.png"

# Plane through the back shoulder of the molded strain-relief ring, in OBJ units.
BOOT_CUT_POINT = np.array([-0.015, 0.519, 0.423])
BOOT_CUT_NORMAL = np.array([-0.45, -0.43, 0.78])
# Begin the cut behind the palm housing and clear of the base plate, in OBJ Z.
BOOT_REGION_START = 0.25


def read_obj(path):
    """Read indexed triangles without splitting the mesh at UV or normal seams."""
    xyz, indices = bytearray(), bytearray()
    groups = []
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for line in source:
            digest.update(line)
            if line.startswith(b"v "):
                xyz.extend(line[2:])
            elif line.startswith(b"f "):
                fields = line[2:].split()
                if len(fields) != 3:
                    raise ValueError("Expected indexed triangles in the DEVON OBJ")
                for field in fields:
                    indices.extend(field.split(b"/", 1)[0] + b" ")
            elif line.startswith(b"o "):
                groups.append((line[2:].decode().strip(), len(indices)))
    vertices = np.fromstring(xyz.decode("ascii"), sep=" ").reshape(-1, 3)
    faces = np.fromstring(indices.decode("ascii"), sep=" ", dtype=np.int32).reshape(-1, 3) - 1
    if faces.min() < 0 or faces.max() >= len(vertices):
        raise ValueError("Invalid DEVON OBJ vertex index")
    ranges = {}
    face_start = 0
    for (name, start), (_, stop) in zip(groups, groups[1:] + [("", len(indices))]):
        face_stop = face_start + indices.count(b" ", start, stop) // 3
        ranges[name] = slice(face_start, face_stop)
        face_start = face_stop
    if face_start != len(faces):
        raise ValueError("Faces outside a named DEVON OBJ object")
    return vertices, faces, ranges, digest.hexdigest()


def cap_boot_rings(points, edges):
    """Triangulate each closed cut boundary without connecting separate rings."""
    neighbors = [[] for _ in points]
    for a, b in edges:
        neighbors[a].append(b)
        neighbors[b].append(a)
    if any(len(adjacent) != 2 for adjacent in neighbors):
        raise ValueError("Strain-relief cut has an open or branching boundary")

    vtk_points = vtkPoints()
    vtk_points.SetDataTypeToDouble()
    for point in points:
        vtk_points.InsertNextPoint(*point)

    remaining = set(range(len(points)))
    triangles = []
    ring_sizes = []
    while remaining:
        start = min(remaining)
        ring = [start]
        previous, current = start, neighbors[start][0]
        while current != start:
            ring.append(current)
            neighbors_at_current = neighbors[current]
            previous, current = current, next(i for i in neighbors_at_current if i != previous)
        remaining.difference_update(ring)
        ring_sizes.append(len(ring))

        polygon = vtkIdList()
        for index in ring:
            polygon.InsertNextId(index)
        cells = vtkCellArray()
        if not vtkContourTriangulator.TriangulatePolygon(polygon, vtk_points, cells):
            raise ValueError("Could not triangulate a closed strain-relief cut")
        cell = vtkIdList()
        cells.InitTraversal()
        while cells.GetNextCell(cell):
            a, b, c = (cell.GetId(n) for n in range(3))
            if np.dot(np.cross(points[b] - points[a], points[c] - points[a]), BOOT_CUT_NORMAL) < 0:
                b, c = c, b
            triangles.append((a, b, c))

    triangles = np.asarray(triangles)
    cap_edges = np.concatenate((triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]))
    cap_edges, counts = np.unique(np.sort(cap_edges, axis=1), axis=0, return_counts=True)
    if not np.array_equal(cap_edges[counts == 1], np.unique(np.sort(edges, axis=1), axis=0)):
        raise ValueError("Cap triangulation did not seal the exact cut boundary")
    return triangles, ring_sizes


def trim_boot(vertices, faces):
    """Clip the remnant lead at the collar while preserving every other triangle."""
    distances = (vertices - BOOT_CUT_POINT) @ BOOT_CUT_NORMAL
    tail_coords = vertices[faces, 2]
    tail_candidates = np.any(tail_coords > BOOT_REGION_START, axis=1)
    per_face = distances[faces]
    positive = np.max(per_face, axis=1) > 0
    if np.any(tail_candidates & positive & np.any(tail_coords <= BOOT_REGION_START, axis=1)):
        raise ValueError("Tail crop boundary crosses the trim plane")
    kept = faces[~(tail_candidates & positive)]
    crossing = faces[tail_candidates & positive & (np.min(per_face, axis=1) < 0)]
    cut_vertices = []
    cut_faces = []
    cut_edges = []
    intersection_ids = {}

    def crossing_vertex(a, b):
        key = tuple(sorted((int(a), int(b))))
        if key not in intersection_ids:
            t = distances[a] / (distances[a] - distances[b])
            intersection_ids[key] = len(vertices) + len(cut_vertices)
            cut_vertices.append(vertices[a] + t * (vertices[b] - vertices[a]))
        return intersection_ids[key]

    for face in crossing:
        poly, endpoints = [], []
        for a, b in zip(face, (face[1], face[2], face[0])):
            if distances[a] <= 0:
                poly.append(a)
            if distances[a] * distances[b] < 0:
                idx = crossing_vertex(a, b)
                poly.append(idx)
                endpoints.append(idx)
        for j in range(1, len(poly) - 1):
            cut_faces.append((poly[0], poly[j], poly[j + 1]))
        if len(endpoints) != 2:
            raise ValueError("Unexpected topology at the strain-relief cut")
        cut_edges.append(endpoints)
    if not cut_edges:
        raise ValueError("Missing tail cable cut")
    cut_points = np.asarray(cut_vertices)
    caps, rings = cap_boot_rings(cut_points, np.asarray(cut_edges) - len(vertices))
    return (
        np.vstack((vertices, cut_points)),
        np.vstack((kept, np.asarray(cut_faces, dtype=np.int32), caps + len(vertices))),
        {"removed_triangles": int(np.count_nonzero(tail_candidates & (np.min(per_face, axis=1) >= 0))),
         "clipped_triangles": len(crossing), "cut_edge_count": len(cut_edges),
         "cap_triangles": len(caps), "cap_ring_sizes": rings},
    )


def strip_cord(vertices, faces, groups):
    main = next(name for name in groups if name.startswith("tripo_node_"))
    base = faces[groups[main]]
    # The original plug is a disconnected component of the primary OBJ object.
    rows = np.tile(base[:, 0], 2)
    cols = np.concatenate((base[:, 1], base[:, 2]))
    graph = coo_matrix(
        (np.ones(len(rows), dtype=np.bool_), (rows, cols)),
        shape=(len(vertices), len(vertices)),
    ).tocsr()
    _, labels = connected_components(graph, directed=False)
    used = np.unique(base)
    housing = np.bincount(labels[used]).argmax()
    primary = labels[base[:, 0]] == housing
    if not np.any(~primary):
        raise ValueError("Could not identify the separate original plug")
    coil = "Continuous_power_cord"
    kept = [base[primary]]
    kept.extend(faces[selection] for name, selection in groups.items() if name not in (main, coil))
    edited_vertices, edited_faces, tail = trim_boot(vertices, np.concatenate(kept))
    ids, inverse = np.unique(edited_faces, return_inverse=True)
    return edited_vertices[ids], inverse.reshape(-1, 3), {
        "coil_triangles_removed": len(faces[groups[coil]]),
        "plug_triangles_removed": int(np.count_nonzero(~primary)),
        "boot_end": tail,
    }


def calibrate(vertices, specs):
    pad = specs["sander_2231_1_104"]["factory_exact_specs"]
    region = vertices[(vertices[:, 1] < 0.03) & (vertices[:, 2] < 0.14)]
    low, high = region.min(axis=0), region.max(axis=0)
    mid = (low + high) / 2
    width_scale = pad["pad_width_Y"] / (high[0] - low[0])
    length_scale = pad["pad_length_X"] / (high[2] - low[2])
    height_scale = (width_scale + length_scale) / 2
    xyz = (vertices - [mid[0], low[1], mid[2]])[:, [2, 0, 1]]
    xyz *= [-length_scale, -width_scale, height_scale]
    return xyz, {
        "obj_pad_min": low.tolist(),
        "obj_pad_max": high.tolist(),
        "obj_origin": [float(mid[0]), float(low[1]), float(mid[2])],
        "scale_width_length_height": [width_scale, length_scale, height_scale],
        "cad_axes_from_obj": ["-Z", "-X", "+Y"],
        "mesh_bounds_mm": [xyz.min(axis=0).tolist(), xyz.max(axis=0).tolist()],
    }


def section_segments(triangles, heights, plane, axes):
    """Return real triangle-plane intersections, projected in the section plane."""
    active = (heights[:, 0] < plane) & (heights[:, 1] >= plane)
    triangles = triangles[active]
    coord = triangles[:, :, axes[0]]
    right = np.roll(coord, -1, axis=1)
    edge = (coord >= plane) != (right >= plane)
    triangle_idx, i = np.nonzero(edge)
    j = (i + 1) % 3
    a, b = coord[triangle_idx, i], coord[triangle_idx, j]
    start = triangles[triangle_idx, i][:, axes[1:]]
    stop = triangles[triangle_idx, j][:, axes[1:]]
    return (start + ((plane - a) / (b - a))[:, None] * (stop - start)).reshape(-1, 2, 2)


def trace_sections(segments):
    """Connect section segments into open traces and closed contours."""
    rounded = np.round(segments.reshape(-1, 2), 5)
    points, index = np.unique(rounded, axis=0, return_inverse=True)
    edges = np.unique(np.sort(index.reshape(-1, 2), axis=1), axis=0)
    adj = [set() for _ in points]
    for a, b in edges:
        if a != b:
            adj[a].add(int(b))
            adj[b].add(int(a))

    def trace(node):
        chain = [node]
        while adj[node]:
            following = min(adj[node])
            adj[node].remove(following)
            adj[following].remove(node)
            chain.append(following)
            node = following
            if node == chain[0] or len(adj[node]) > 1:
                break
        return points[chain]

    traces = []
    for i, neigh in enumerate(adj):
        if len(neigh) != 2:
            while neigh:
                traces.append(trace(i))
    for i, neigh in enumerate(adj):
        while neigh:
            traces.append(trace(i))
    return traces


def sections(vertices, faces, planes, axes):
    triangles = vertices[faces].astype(np.float32)
    coord = triangles[:, :, axes[0]]
    heights = np.column_stack((coord.min(axis=1), coord.max(axis=1)))
    sections_out = []
    for plane in planes:
        # A small offset avoids coincident vertices on the flattened pad face.
        probe = plane + 0.0001
        segments = section_segments(triangles, heights, probe, axes)
        if not len(segments):
            continue
        traces = trace_sections(segments)
        sections_out.append({"level_mm": plane, "sample_level_mm": probe, "contours": [
            contour.tolist() for contour in traces if len(contour) > 2
        ]})
    return sections_out


def plot_extraction(vertices, horizontal):
    fig, axes = plt.subplots(2, 2, figsize=(13, 10), constrained_layout=True)
    fig.suptitle("DEVON 2231-1-104 | Calibrated source mesh, cord removed")
    points = vertices[::max(1, len(vertices) // 100000)]
    for ax, (a, b) in zip(axes.flat, ((0, 2), (1, 2), (0, 1))):
        ax.scatter(points[:, a], points[:, b], s=0.45, alpha=0.24, color="#a9232c")
        ax.set_xlabel("XYZ"[a] + " (mm)")
        ax.set_ylabel("XYZ"[b] + " (mm)")
    for level in (0, 10, 20, 34, 56, 62, 72, 82, 90, 100, 106, 114, 122):
        section = next(s for s in horizontal if s["level_mm"] == level)
        for contour in section["contours"]:
            path = np.asarray(contour)
            axes[1, 1].plot(path[:, 0], path[:, 1], lw=0.9, label=f"Z {level:g} mm")
    ax = axes[1, 1]
    ax.set(xlabel="X (mm)", ylabel="Y (mm)", title="Horizontal mesh sections")
    handles, labels = ax.get_legend_handles_labels()
    legend = dict(zip(labels, handles))
    ax.legend(legend.values(), legend.keys(), ncol=3, fontsize=7)
    for ax in axes.flat:
        ax.set_aspect("equal")
        ax.grid(alpha=0.2)
    fig.savefig(PLOT, dpi=145)
    plt.close(fig)


def main():
    specs = json.loads((ROOT / "specs/measurements.json").read_text())
    vertices, faces, groups, digest = read_obj(OBJ)
    source_counts = {"vertices": len(vertices), "triangles": len(faces)}
    clean, clean_faces, removal = strip_cord(vertices, faces, groups)
    xyz, calibration = calibrate(clean, specs)
    upper = float(xyz[:, 2].max())
    levels = sorted(set(range(0, int(upper) + 1, 2)).union(range(56, 91)))
    horizontal = sections(xyz, clean_faces, levels, (2, 0, 1))
    longitudinal = sections(xyz, clean_faces, range(-104, -15, 2), (0, 1, 2))

    calibrated_mesh = trimesh.Trimesh(vertices=xyz, faces=clean_faces, process=False)
    STL.write_bytes(trimesh.exchange.stl.export_stl(calibrated_mesh))
    SLICES.write_text(json.dumps({
        "source": str(OBJ.relative_to(ROOT)), "source_sha256": digest,
        "source_counts": source_counts,
        "mesh_counts": {"vertices": len(xyz), "triangles": len(clean_faces)},
        "cord_removal": removal, "calibration": calibration,
        "horizontal_xy_by_z": horizontal, "transverse_yz_by_x": longitudinal,
    }, separators=(",", ":")) + "\n")
    plot_extraction(xyz, horizontal)
    print(json.dumps({"source_counts": source_counts, "cord_removal": removal,
                      "calibration": calibration, "horizontal_sections": len(horizontal),
                      "transverse_sections": len(longitudinal)}, indent=2))


if __name__ == "__main__":
    main()
