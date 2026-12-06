#!/usr/bin/env python3
"""Verify STEP solids (validity, bounding boxes, interference) and render multi-view CAD previews."""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np

from cad.ocp_kit import (
    import_step,
    interference_volume,
    shape_metrics,
    tessellate_triangles,
)


def render_views(named_shapes, out_path: Path, title: str):
    all_tris = []
    all_pts = []
    for label, shp, color in named_shapes:
        tris = tessellate_triangles(shp, lin_defl=0.7)
        if len(tris):
            if len(tris) > 6500:
                idx = np.linspace(0, len(tris) - 1, 6500, dtype=int)
                tris = tris[idx]
            all_tris.append((label, tris, color))
            all_pts.append(tris.reshape(-1, 3))

    if not all_pts:
        return
    pts = np.vstack(all_pts)
    mins = pts.min(axis=0)
    maxs = pts.max(axis=0)
    center = 0.5 * (mins + maxs)
    span = float(np.max(maxs - mins)) * 0.58

    views = [
        ("Front (+X)", 0, 0),
        ("Right (-Y)", 0, -90),
        ("Top (+Z)", 90, -90),
        ("Isometric", 24, -42),
    ]
    fig = plt.figure(figsize=(14, 11), dpi=130, facecolor="white")
    fig.suptitle(title, fontsize=13, fontweight="bold")
    for idx, (vname, elev, azim) in enumerate(views, 1):
        ax = fig.add_subplot(2, 2, idx, projection="3d")
        ax.set_facecolor("white")
        for label, tris, color in all_tris:
            poly = Poly3DCollection(
                tris,
                facecolors=color,
                edgecolors=(0.15, 0.15, 0.15, 0.15),
                linewidths=0.22,
            )
            ax.add_collection3d(poly)
        ax.set_xlim(center[0] - span, center[0] + span)
        ax.set_ylim(center[1] - span, center[1] + span)
        ax.set_zlim(center[2] - span, center[2] + span)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=elev, azim=azim)
        ax.set_xlabel("X (mm)")
        ax.set_ylabel("Y (mm)")
        ax.set_zlabel("Z (mm)")
        ax.set_title(vname, fontsize=10)
    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)


def main():
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT
    cad = root / "cad"
    renders = root / "renders"
    renders.mkdir(exist_ok=True)

    report = {"parts": {}, "interferences_mm3": {}}
    loaded = {}

    for step in sorted(cad.glob("*.step")):
        shp = import_step(step)
        loaded[step.stem] = shp
        report["parts"][step.name] = shape_metrics(shp)
        print(f"Loaded {step.name}: {report['parts'][step.name]}")

    check_pairs = [
        ("devon_2231_body", "fixture_fixed_saddle"),
        ("devon_2231_body", "fixture_removable_jaw"),
        ("devon_2231_body", "fixture_liners"),
        ("fixture_fixed_saddle", "fixture_removable_jaw"),
        ("robot_mounting_plate_ref", "fixture_fixed_saddle"),
        ("robot_mounting_plate_ref", "fixture_removable_jaw"),
        ("robot_mounting_plate_ref", "devon_2231_body"),
    ]
    for a, b in check_pairs:
        if a in loaded and b in loaded:
            iv = interference_volume(loaded[a], loaded[b])
            report["interferences_mm3"][f"{a}__vs__{b}"] = iv
            print(f"Interference {a} vs {b}: {iv} mm^3")

    if "devon_2231_body" in loaded:
        render_views(
            [("Sander", loaded["devon_2231_body"], (0.85, 0.22, 0.18, 0.95))],
            renders / "verify_sander_body.png",
            "DEVON 2231-1-104 1:1 Body STEP Verification",
        )

    palette = {
        "devon_2231_body": (0.85, 0.22, 0.18, 0.90),
        "fixture_fixed_saddle": (0.68, 0.72, 0.78, 0.92),
        "fixture_removable_jaw": (0.25, 0.55, 0.85, 0.92),
        "fixture_liners": (0.18, 0.18, 0.20, 0.95),
        "robot_mounting_plate_ref": (0.45, 0.48, 0.52, 0.88),
        "fixture_fasteners": (0.12, 0.12, 0.14, 1.0),
    }
    asm_items = [(k, loaded[k], col) for k, col in palette.items() if k in loaded]
    if asm_items:
        render_views(
            asm_items,
            renders / "verify_full_assembly.png",
            "DEVON 2231-1-104 + Quick-Change Waist Fixture Assembly",
        )

    out_json = renders / "verification_report.json"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print("Wrote", out_json)


if __name__ == "__main__":
    main()
