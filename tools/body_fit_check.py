#!/usr/bin/env python3
"""Compare the v1 B-rep sander body against the calibrated cord-free scanned STL.

Outputs:
  renders/body_fit_report.json  - bidirectional nearest-neighbor distances + per-Z envelope
  renders/body_fit_compare.png  - 4-view overlay (v1 mesh wireframe over scan points)

This is a read-only analysis: it does not overwrite any delivered STEP/drawing.
"""
import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")
import numpy as np
import trimesh
from scipy.spatial import cKDTree

import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from cad.ocp_kit import import_step, tessellate_triangles

BODY_STEP = ROOT / "cad/devon_2231_body.step"
SCAN_STL = ROOT / "cad/devon_2231_mesh_1to1_nocord.stl"
REPORT = ROOT / "renders/body_fit_report.json"
PLOT = ROOT / "renders/body_fit_compare.png"

SCAN_SUBSAMPLE = 120_000      # cap scan vertices for NN query
Z_BIN = 5.0                   # mm per envelope layer


def load_v1_mesh():
    shape = import_step(BODY_STEP)
    tris = tessellate_triangles(shape, 0.35)
    vertices = np.vstack(tris)
    n = len(tris)
    faces = np.arange(n * 3).reshape(n, 3)
    return trimesh.Trimesh(vertices=vertices, faces=faces, process=False)


def percentile(arr, q):
    return round(float(np.percentile(arr, q)), 3) if len(arr) else None


def envelope_by_z(points, zmin=0.0, zmax=125.0):
    rows = []
    edges = np.arange(zmin, zmax + Z_BIN, Z_BIN)
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (points[:, 2] >= lo) & (points[:, 2] < hi)
        if m.sum() < 5:
            continue
        p = points[m]
        rows.append({
            "z_mid": round((lo + hi) / 2.0, 1),
            "n": int(m.sum()),
            "x_min": round(float(p[:, 0].min()), 1),
            "x_max": round(float(p[:, 0].max()), 1),
            "y_min": round(float(p[:, 1].min()), 1),
            "y_max": round(float(p[:, 1].max()), 1),
            "x_len": round(float(p[:, 0].max() - p[:, 0].min()), 1),
            "y_wid": round(float(p[:, 1].max() - p[:, 1].min()), 1),
        })
    return rows


def main():
    v1 = load_v1_mesh()
    scan = trimesh.load(SCAN_STL, process=False)
    scan_v = np.asarray(scan.vertices)

    # Subsample scan vertices deterministically
    if len(scan_v) > SCAN_SUBSAMPLE:
        idx = np.linspace(0, len(scan_v) - 1, SCAN_SUBSAMPLE).astype(int)
        scan_sub = scan_v[idx]
    else:
        scan_sub = scan_v

    v1_v = np.asarray(v1.vertices)

    # Bidirectional nearest-neighbor distances
    scan_tree = cKDTree(scan_sub)
    v1_tree = cKDTree(v1_v)
    d_scan_to_v1, _ = v1_tree.query(scan_sub, k=1)
    d_v1_to_scan, _ = scan_tree.query(v1_v, k=1)

    report = {
        "v1_mesh": {"vertices": int(len(v1_v)), "triangles": int(len(v1.faces)),
                    "bbox": [round(float(x), 1) for x in v1.bounds.flatten()]},
        "scan_mesh": {"vertices": int(len(scan_v)), "subsampled": int(len(scan_sub)),
                      "bbox": [round(float(x), 1) for x in scan.bounds.flatten()]},
        "distance_scan_to_v1_mm": {
            "median": percentile(d_scan_to_v1, 50),
            "p90": percentile(d_scan_to_v1, 90),
            "p95": percentile(d_scan_to_v1, 95),
            "p99": percentile(d_scan_to_v1, 99),
            "max": percentile(d_scan_to_v1, 100),
        },
        "distance_v1_to_scan_mm": {
            "median": percentile(d_v1_to_scan, 50),
            "p90": percentile(d_v1_to_scan, 90),
            "p95": percentile(d_v1_to_scan, 95),
            "p99": percentile(d_v1_to_scan, 99),
            "max": percentile(d_v1_to_scan, 100),
        },
        "envelope_v1": envelope_by_z(v1_v),
        "envelope_scan": envelope_by_z(scan_sub),
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # Overlay plot
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(13, 10), constrained_layout=True)
    fig.suptitle("v1 B-rep body vs calibrated scan (red=scan points, blue=v1 wireframe)")
    views = [(0, 2, "X-Z side"), (1, 2, "Y-Z front"), (0, 1, "X-Y top"), (1, 0, "Y-X plan")]
    for ax, (a, b, title) in zip(axes.flat, views):
        step = max(1, len(scan_sub) // 25000)
        ax.scatter(scan_sub[::step, a], scan_sub[::step, b], s=0.4, alpha=0.25, color="#a9232c")
        for tri in v1.triangles:
            ax.plot(np.append(tri[:, a], tri[0, a]), np.append(tri[:, b], tri[0, b]),
                    lw=0.35, color="#1f5fa8", alpha=0.55)
        ax.set(xlabel="XYZ"[a] + " mm", ylabel="XYZ"[b] + " mm", title=title)
        ax.set_aspect("equal"); ax.grid(alpha=0.2)
    fig.savefig(PLOT, dpi=140)
    plt.close(fig)

    print(json.dumps({
        "scan_to_v1": report["distance_scan_to_v1_mm"],
        "v1_to_scan": report["distance_v1_to_scan_mm"],
        "report": str(REPORT.relative_to(ROOT)),
        "plot": str(PLOT.relative_to(ROOT)),
    }, indent=2))


if __name__ == "__main__":
    main()
