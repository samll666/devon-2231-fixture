#!/usr/bin/env python3
"""Automated verification test suite for DEVON 2231-1-104 + Quick-Change Waist Fixture."""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cad.ocp_kit import (
    import_step,
    interference_volume,
    make_compound,
    make_cyl,
    shape_bbox,
    shape_is_valid,
    shape_solid_count,
    shape_volume,
    translate,
)

CAD = ROOT / "cad"
DRAWINGS = ROOT / "drawings"
SPECS = json.loads((ROOT / "specs" / "measurements.json").read_text(encoding="utf-8"))

REQUIRED_STEPS = [
    "devon_2231_body.step",
    "robot_mounting_plate_ref.step",
    "fixture_fixed_saddle.step",
    "fixture_removable_jaw.step",
    "fixture_liners.step",
    "fixture_fasteners.step",
    "assembly_complete.step",
    "assembly_fixture_only.step",
]


def main():
    failures = []
    loaded = {}
    print("=== 1. STEP Validity & Geometry Metrics ===")
    for name in REQUIRED_STEPS:
        p = CAD / name
        if not p.exists() or p.stat().st_size == 0:
            failures.append(f"Missing or empty STEP: {name}")
            continue
        shp = import_step(p)
        loaded[p.stem] = shp
        solids = shape_solid_count(shp)
        valid = shape_is_valid(shp)
        vol = shape_volume(shp)
        bmin, bmax = shape_bbox(shp)
        sx, sy, sz = bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2]
        print(
            f"  [OK] {name:30s} valid={valid} solids={solids:2d} "
            f"vol={vol:9.1f} mm3  size=({sx:.2f}, {sy:.2f}, {sz:.2f}) "
            f"Z=[{bmin[2]:.2f}, {bmax[2]:.2f}]"
        )
        if not valid or solids < 1 or vol <= 0:
            failures.append(f"Invalid geometry in {name}: valid={valid}, solids={solids}, vol={vol}")

    for df in ["fixture_2d_drawings.dxf", "fixture_2d_overview.pdf"]:
        dp = DRAWINGS / df
        if not dp.exists() or dp.stat().st_size < 500:
            failures.append(f"Missing or tiny 2D drawing: {df}")
        else:
            print(f"  [OK] {df:30s} size={dp.stat().st_size} bytes")

    print("\n=== 2. Pairwise Static Interference Checks ===")
    pairs = [
        ("devon_2231_body", "fixture_fixed_saddle"),
        ("devon_2231_body", "fixture_removable_jaw"),
        ("devon_2231_body", "fixture_liners"),
        ("fixture_fixed_saddle", "fixture_removable_jaw"),
        ("fixture_fixed_saddle", "fixture_liners"),
        ("fixture_removable_jaw", "fixture_liners"),
        ("robot_mounting_plate_ref", "fixture_fixed_saddle"),
        ("robot_mounting_plate_ref", "fixture_removable_jaw"),
        ("robot_mounting_plate_ref", "devon_2231_body"),
    ]
    for a, b in pairs:
        iv = interference_volume(loaded[a], loaded[b])
        status = "PASS" if iv == 0.0 else "FAIL"
        print(f"  [{status}] {a} vs {b}: {iv} mm3")
        if iv > 0.0:
            failures.append(f"Interference {a} vs {b}: {iv} mm3")

    print("\n=== 3. Fixture Outer Envelope Checks ===")
    fix_body = make_compound([loaded["fixture_fixed_saddle"], loaded["fixture_removable_jaw"]])
    bmin, bmax = shape_bbox(fix_body)
    fx, fy, fz = bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2]
    print(f"  Fixture X: [{bmin[0]:.2f}, {bmax[0]:.2f}] -> length = {fx:.2f} mm (limit <= 92.0)")
    print(f"  Fixture Y: [{bmin[1]:.2f}, {bmax[1]:.2f}] -> width  = {fy:.2f} mm (limit <= 69.0)")
    print(f"  Fixture Z: [{bmin[2]:.2f}, {bmax[2]:.2f}] -> min Z  = {bmin[2]:.2f} mm (limit >= 54.0)")
    if fy > 69.001:
        failures.append(f"Fixture width {fy:.2f} > 69.0 mm")
    if fx > 92.001:
        failures.append(f"Fixture length {fx:.2f} > 92.0 mm")
    if bmin[2] < 53.999:
        failures.append(f"Fixture min Z {bmin[2]:.2f} < 54.0 mm")

    smin, smax = shape_bbox(loaded["devon_2231_body"])
    sy, sz = smax[1] - smin[1], smax[2] - smin[2]
    print(f"  Sander Y width = {sy:.2f} mm (expected 70.0), Z height = {sz:.2f} mm (expected 118.0)")
    if abs(sy - 70.0) > 0.2:
        failures.append(f"Sander pad width {sy:.2f} != 70.0 mm")
    if abs(sz - 118.0) > 0.5:
        failures.append(f"Sander height {sz:.2f} != 118.0 mm")

    print("\n=== 4. 4x M6 Mounting Hole Coaxiality Check ===")
    cx = -4.0
    for dx, dy in SPECS["robot_mounting_plate_exact_from_SLDPRT"]["fixture_mounting_holes"]["coords_xy"]:
        hx, hy = cx + dx, dy
        probe = make_cyl(2.4, 28.0, (hx, hy, 133.0))
        iv_plate = interference_volume(probe, loaded["robot_mounting_plate_ref"])
        iv_saddle = interference_volume(probe, loaded["fixture_fixed_saddle"])
        ok = (iv_plate == 0.0 and iv_saddle == 0.0)
        print(f"  [{'PASS' if ok else 'FAIL'}] M6 hole ({hx:.3f}, {hy:.3f}): plate_hit={iv_plate}, saddle_hit={iv_saddle}")
        if not ok:
            failures.append(f"M6 hole coaxiality failed at ({hx:.3f}, {hy:.3f})")

    print("\n=== 5. Sideways (+Y) Quick-Change Extraction Simulation (0 -> 80 mm) ===")
    sander = loaded["devon_2231_body"]
    static_env = make_compound([loaded["fixture_fixed_saddle"], loaded["robot_mounting_plate_ref"]])
    max_hit = 0.0
    for dy in range(0, 85, 5):
        moved = translate(sander, 0.0, float(dy), 0.0)
        hit = interference_volume(moved, static_env)
        if hit > max_hit:
            max_hit = hit
        if hit > 0.0:
            print(f"  [FAIL] dy=+{dy:2d} mm: collision = {hit} mm3")
            failures.append(f"Extraction collision at dy=+{dy} mm: {hit} mm3")
    if max_hit == 0.0:
        print("  [PASS] All 17 steps (dy = 0..80 mm, step 5 mm): 0.0 mm3 collision!")

    print("\n=== SUMMARY ===")
    if failures:
        print(f"FAILED ({len(failures)} issues):")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    else:
        print("ALL QUANTITATIVE VERIFICATION CHECKS PASSED (0 failures).")


if __name__ == "__main__":
    main()
