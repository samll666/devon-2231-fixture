#!/usr/bin/env python3
"""
DEVON 2231-1-104 1:1 External CAD Model + Robotic Quick-Change Waist Fixture
Parametric OpenCASCADE (OCP 8.0) B-Rep STEP AP214 Generator (SolidWorks 2018 compatible) + 2D Drawings
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import ezdxf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle

from cad.ocp_kit import (
    common,
    cut,
    export_step_assembly,
    export_step_single,
    extrude_wire_z,
    fuse,
    loft_wires,
    make_box,
    make_compound,
    make_cyl,
    polygon_wire_xy,
    rotate,
    rounded_rect_wire_xy,
    rounded_rect_wire_yz,
    rounded_trapezoid_wire_xy,
    shape_bbox,
)

SPECS_PATH = ROOT / "specs" / "measurements.json"
CAD_DIR = ROOT / "cad"
DRAWINGS_DIR = ROOT / "drawings"


def load_specs() -> dict:
    return json.loads(SPECS_PATH.read_text(encoding="utf-8"))


def waist_half_y(x: float) -> float:
    t = max(0.0, min(1.0, (x - (-33.0)) / (28.0 - (-33.0))))
    return 21.5 * (1.0 - t) + 19.75 * t


def build_devon_sander(specs: dict):
    """Build 1:1 external solid model of DEVON 2231-1-104 (no internal components)."""
    s = specs["sander_2231_1_104"]["calibrated_body_dimensions_mm"]

    # 1. Black Soft Pad (104.0 x 70.0 x 5.5 mm, Z=0..5.5)
    sp = s["soft_pad"]
    soft_pad = extrude_wire_z(rounded_rect_wire_xy(-52.0, 52.0, 35.0, 0.0, sp["corner_r"]), 5.5)
    pad_cuts = [make_cyl(4.25, 3.6, (hx, hy, 1.75)) for hx, hy in sp["bottom_screw_holes_xy"]]
    pad_cuts += [make_box(5.0, 3.0, 4.1, (fx, fy, 2.0)) for fx, fy in sp["finger_slots_xy"]]
    soft_pad = cut(soft_pad, pad_cuts)

    # 2. Die-Cast Aluminum Base Plate (104.0 x 70.0, Z=5.5..9.5 + structural rim to Z=14.0)
    alu_flange = extrude_wire_z(rounded_rect_wire_xy(-52.0, 52.0, 35.0, 5.5, 3.0), 4.0)
    alu_rim_outer = extrude_wire_z(rounded_rect_wire_xy(-48.5, 48.5, 31.5, 9.5, 3.0), 4.5)
    alu_rim_inner = extrude_wire_z(rounded_rect_wire_xy(-44.0, 44.0, 27.0, 9.4, 2.5), 4.8)
    alu_plate = fuse([alu_flange, cut(alu_rim_outer, [alu_rim_inner])])

    # 2x Wire paper clamps (front & rear) + 4x vibration support pillars
    extras = []
    for sx in (-47.0, 47.0):
        extras.append(make_box(3.0, 58.0, 3.5, (sx, 0.0, 14.0)))
        extras.append(make_cyl(4.2, 8.0, (sx, -27.5 if sx > 0 else 27.5, 13.0)))
        hy = 28.0 if sx > 0 else -28.0
        extras.append(make_box(3.5, 5.0, 9.0, (sx, hy, 16.5)))
    for px in s["vibration_pillars"]["x_pos"]:
        for py in s["vibration_pillars"]["y_pos"]:
            extras.append(make_cyl(4.5, 10.5, (px, py, 14.2)))

    # 3. Lower Red Housing Skirt (Z=18.5..46.5) + bead (Z=27..30)
    sub_skirt = extrude_wire_z(rounded_rect_wire_xy(-41.0, 41.0, 25.25, 18.5, 7.0), 8.6)
    bead = extrude_wire_z(rounded_rect_wire_xy(-44.5, 46.0, 27.75, 27.0, 8.5), 3.1)
    main_skirt = extrude_wire_z(rounded_rect_wire_xy(-43.5, 45.0, 26.5, 30.0, 8.0), 16.6)

    # 4. Lower Shoulder Transition Slope (Z=46.5..57.0) + Waist (Z=57.0..87.5)
    w_skirt_top = rounded_rect_wire_xy(-43.5, 45.0, 26.5, 46.5, 8.0)
    w_sh_mid = rounded_trapezoid_wire_xy(-38.0, 36.0, 24.0, 22.8, 52.0, 8.0)
    w_waist_bot = rounded_trapezoid_wire_xy(-33.0, 28.0, 21.5, 19.75, 57.0, 7.5)
    w_waist_mid = rounded_trapezoid_wire_xy(-33.0, 28.0, 21.2, 19.5, 72.0, 7.5)
    w_waist_top = rounded_trapezoid_wire_xy(-33.0, 28.0, 21.5, 19.75, 87.5, 7.5)

    lower_shoulder = loft_wires([w_skirt_top, w_sh_mid, w_waist_bot], ruled=False)
    waist_solid = loft_wires([w_waist_bot, w_waist_mid, w_waist_top], ruled=False)

    # 5. Top Palm-Grip Hood (Z=87.5..118.0)
    w_hood_0 = rounded_trapezoid_wire_xy(-34.0, 31.0, 23.0, 22.0, 87.4, 9.0)
    w_hood_1 = rounded_trapezoid_wire_xy(-36.5, 37.5, 28.5, 26.5, 97.5, 12.0)
    w_hood_2 = rounded_trapezoid_wire_xy(-34.5, 35.5, 27.5, 24.5, 108.0, 12.0)
    w_hood_3 = rounded_trapezoid_wire_xy(-28.0, 27.0, 22.5, 19.5, 114.5, 10.0)
    w_hood_4 = rounded_trapezoid_wire_xy(-20.0, 16.0, 15.0, 13.5, 118.0, 8.0)
    top_hood = loft_wires([w_hood_0, w_hood_1, w_hood_2, w_hood_3, w_hood_4], ruled=False)

    # 6. Rear Tail Handle (X=-28..-74) + Rear Pommel Hook
    h_sec0 = rounded_rect_wire_yz(-28.0, 22.0, 87.5, 112.0, 9.0)
    h_sec1 = rounded_rect_wire_yz(-48.0, 18.5, 85.5, 110.0, 8.5)
    h_sec2 = rounded_rect_wire_yz(-66.0, 16.5, 82.5, 108.0, 7.5)
    h_sec3 = rounded_rect_wire_yz(-74.0, 14.5, 83.0, 106.5, 6.5)
    tail_handle = loft_wires([h_sec0, h_sec1, h_sec2, h_sec3], ruled=False)

    pommel = rotate(make_cyl(7.0, 10.0, (-68.5, 0.0, 81.5)), (-68.5, 0.0, 81.5), (0, 1, 0), 12.0)

    # 7. Black Tapered Rubber Cord Guard (X=-74..-111, center Z=94.5)
    cg_0 = rounded_rect_wire_yz(-73.5, 11.5, 83.0, 106.0, 5.5)
    cg_1 = rounded_rect_wire_yz(-95.0, 8.0, 86.5, 102.5, 3.8)
    cg_2 = rounded_rect_wire_yz(-104.0, 9.0, 85.5, 103.5, 4.3)
    cg_3 = rounded_rect_wire_yz(-111.0, 6.5, 88.0, 101.0, 3.1)
    cord_guard = loft_wires([cg_0, cg_1, cg_2, cg_3], ruled=False)

    # 8. Front Rocker Switch (+X nose, X=35..40.5, Z=91..105)
    switch_body = make_box(6.0, 16.0, 13.5, (37.5, 0.0, 98.0))

    # Unite all external body parts
    body = fuse(
        [soft_pad, alu_plate]
        + extras
        + [sub_skirt, bead, main_skirt, lower_shoulder, waist_solid, top_hood, tail_handle, pommel, cord_guard, switch_body]
    )

    # 9. Exterior Surface Details (recesses, cooling louvers, screw counterbores)
    detail_cuts = [
        # Left DEVON badge recess (+Y) & right nameplate recess (-Y)
        make_box(52.0, 2.0, 12.5, (1.0, 26.2, 37.75)),
        make_box(56.0, 1.8, 12.5, (0.0, -26.2, 37.75)),
    ]
    # Front waist 2x3 cooling louvers (+X=28)
    for rz in (73.0, 78.0):
        for ry in (-8.0, 0.0, 8.0):
            detail_cuts.append(make_box(4.0, 5.5, 2.6, (27.5, ry, rz)))
    # Waist side decorative recessed ribs (3 per side)
    for side in (-1.0, 1.0):
        for rz, rl, rx in [(62.0, 16.0, -2.0), (67.0, 14.0, -1.0), (72.0, 11.0, 1.0)]:
            wy = waist_half_y(rx)
            detail_cuts.append(make_box(rl, 2.0, 1.8, (rx, side * (wy - 0.3), rz)))
    # 3 Top recessed Phillips screw pockets
    for sx, sy in s["top_palm_hood"]["top_screws_xy"]:
        detail_cuts.append(make_cyl(4.25, 12.0, (sx, sy, 114.5)))
    # Top front curved vent grille (2 rows x 2 slots)
    for gx in (25.5, 30.0):
        for gy in (-6.5, 6.5):
            detail_cuts.append(make_box(2.4, 9.0, 10.0, (gx, gy, 113.0)))
    # Rear tail handle side vents (5 lower + 3 upper per side)
    for side in (-1.0, 1.0):
        for vx in (-60.0, -54.5, -49.0, -43.5, -38.0):
            detail_cuts.append(make_box(2.6, 5.0, 9.0, (vx, side * 17.5, 90.0)))
        for vx in (-63.0, -58.0, -53.0):
            detail_cuts.append(make_box(2.2, 5.0, 3.0, (vx, side * 15.5, 105.0)))

    body = cut(body, detail_cuts)
    return body


def build_robot_mounting_plate(specs: dict, z_bottom: float, cx: float = -4.0):
    """Exact 1:1 B-Rep reconstruction of 机器侧连接板.SLDPRT."""
    mp = specs["robot_mounting_plate_exact_from_SLDPRT"]
    r_out = mp["outer_radius"]          # 39.0 mm
    flat_half = mp["flat_to_flat_width_Y"] / 2.0  # 31.5 mm
    thick = mp["thickness_Z"]           # 12.0 mm
    zc = z_bottom + thick / 2.0
    z_top = z_bottom + thick

    disc = make_cyl(r_out, thick, (cx, 0.0, zc))
    clip = make_box(2.0 * r_out + 4.0, 2.0 * flat_half, thick + 2.0, (cx, 0.0, zc))
    plate = common(disc, clip)

    holes = []
    # 4x M6 through-holes (Ø5.0 tap drill)
    for dx, dy in mp["fixture_mounting_holes"]["coords_xy"]:
        holes.append(make_cyl(2.5, thick + 2.0, (cx + dx, dy, zc)))
    # Center spigot recess Ø25.0 x 4.0 deep on top robot face
    holes.append(make_cyl(12.5, 4.2, (cx, 0.0, z_top - 2.0)))
    # 3x M4 counterbore holes
    m4 = mp["robot_side_features_for_clearance"]["m4_cbore_holes"]
    for dx in m4["x_list"]:
        holes.append(make_cyl(2.25, thick + 2.0, (cx + dx, m4["y"], zc)))
        holes.append(make_cyl(4.0, 9.0, (cx + dx, m4["y"], z_top - 4.4)))
    # 2x M5 counterbore holes
    m5 = mp["robot_side_features_for_clearance"]["m5_cbore_holes"]
    for dx in m5["x_list"]:
        holes.append(make_cyl(2.75, thick + 2.0, (cx + dx, m5["y"], zc)))
        holes.append(make_cyl(5.0, 5.9, (cx + dx, m5["y"], z_top - 2.85)))

    return cut(plate, holes)


def build_fixture_parts(specs: dict):
    """
    Build the 2-screw sideways quick-change robotic waist fixture:
      - Part 1: fixture_fixed_saddle (6061-T6 top bridge + right -Y waist arm + datum stops)
      - Part 2: fixture_removable_jaw (6061-T6 left +Y waist clamp jaw, 2x M6 + 2x Ø5 dowel pins)
      - Part 3: fixture_liners (2.0 mm Shore 70A silicone/PU anti-vibration pads)
      - Part 4: fixture_fasteners (4x M6 plate bolts, 2x M6x25 QC bolts, 2x Ø5x14 dowel pins)
    """
    cx = -4.0
    z_bridge_bot = 120.0
    z_bridge_top = 134.0
    z_jaw_bot = 57.5
    z_waist_top = 87.5
    y_outer = 34.0        # Total width = 68.0 mm (<= 69.0 mm < 70.0 mm pad!)
    x_rear_out = -42.0    # Total length = 76.0 mm (<= 92.0 mm < 104.0 mm pad!)
    x_front_out = 34.0

    qc_bolt_xs = [-35.5, 27.5]
    qc_pin_xs = [-15.0, 7.0]
    qc_z = 127.0
    jaw_split_y = 26.5
    lug_step_y = 22.0

    # -----------------------------------------------------------------------
    # PART 1: FIXED MAIN SADDLE (Top bridge + Right -Y waist jaw + datum stops)
    # -----------------------------------------------------------------------
    bridge_main = make_box(
        x_front_out - x_rear_out,
        jaw_split_y - (-y_outer),
        z_bridge_top - z_bridge_bot,
        (0.5 * (x_rear_out + x_front_out), 0.5 * (-y_outer + jaw_split_y), 127.0),
    )
    # Local +Y extensions around the two +Y plate M6 holes (X=-26.275 and +18.275)
    pad_m6_rear = make_box(13.0, 4.0, 14.0, (-25.5, 28.5, 127.0))
    pad_m6_front = make_box(13.0, 4.0, 14.0, (17.5, 28.5, 127.0))

    # Right-side (-Y) vertical spine flush at Z=57.5..120.5 (inner face Y = -29.6 mm, 1.1 mm clear of hood belly Y=-28.5!)
    right_spine = make_box(66.0, 4.4, 63.0, (-3.0, -31.8, 89.0))
    # Upper corner stiffening rib strictly at Z = 115.0..120.2 (Y = -34..-26.4, clear of crown Y=-22.5!)
    right_upper_rib = make_box(66.0, 7.6, 5.2, (-3.0, -30.2, 117.6))

    # Right-side (-Y) contoured waist clamping arm (Z = 57.5 .. 87.0) with front & rear corner stops (Y <= -15.5)
    w_pts_right = [
        (-36.0, -34.0),
        (30.5, -34.0),
        (30.5, -15.5),
        (28.1, -15.5),
        (28.1, -21.85),
        (-33.1, -23.60),
        (-33.1, -15.5),
        (-36.0, -15.5),
    ]
    right_waist_jaw = extrude_wire_z(polygon_wire_xy(w_pts_right, z_jaw_bot), z_waist_top - z_jaw_bot - 0.5)

    fixed_saddle = fuse([bridge_main, pad_m6_rear, pad_m6_front, right_spine, right_upper_rib, right_waist_jaw])

    # Cut pockets in bridge for removable jaw's 12mm-thick front/rear M6 bolt lugs (X=-42..-32.5 and +24.5..+34, Y=22..27)
    saddle_cuts = [
        make_box(9.6, 5.2, 15.0, (-37.25, 24.5, 127.0)),
        make_box(9.6, 5.2, 15.0, (29.25, 24.5, 127.0)),
    ]
    # 4x M6 plate mounting clearance holes (Ø6.6) + underside counterbores (Ø11.0, Z=120..127)
    mp = specs["robot_mounting_plate_exact_from_SLDPRT"]
    for dx, dy in mp["fixture_mounting_holes"]["coords_xy"]:
        hx, hy = cx + dx, dy
        saddle_cuts.append(make_cyl(3.3, 16.0, (hx, hy, 127.0)))
        saddle_cuts.append(make_cyl(5.5, 7.2, (hx, hy, 123.5)))
    # 2x M6 tapped pilot holes (Ø5.0, horizontal along -Y from Y=22.0)
    for bx in qc_bolt_xs:
        saddle_cuts.append(make_cyl(2.5, 17.0, (bx, lug_step_y - 8.0, qc_z), axis_dir=(0, 1, 0)))
    # 2x Ø5.0 H7 dowel pin holes (horizontal along -Y from Y=26.5)
    for px in qc_pin_xs:
        saddle_cuts.append(make_cyl(2.5, 10.5, (px, jaw_split_y - 5.0, qc_z), axis_dir=(0, 1, 0)))

    fixed_saddle = cut(fixed_saddle, saddle_cuts)

    # -----------------------------------------------------------------------
    # PART 2: REMOVABLE QUICK-CHANGE CLAMPING JAW (+Y Left Side, 2x M6 Bolts)
    # -----------------------------------------------------------------------
    jaw_outer_wall = make_box(
        x_front_out - x_rear_out,
        y_outer - 30.8,
        14.6,
        (0.5 * (x_rear_out + x_front_out), 0.5 * (30.8 + y_outer), 126.7),
    )
    jaw_lug_rear = make_box(
        9.4, y_outer - (lug_step_y + 0.1), 14.0, (-37.25, 0.5 * (lug_step_y + 0.1 + y_outer), 127.0)
    )
    jaw_lug_front = make_box(
        9.4, y_outer - (lug_step_y + 0.1), 14.0, (29.25, 0.5 * (lug_step_y + 0.1 + y_outer), 127.0)
    )
    jaw_pin_boss = make_box(
        29.0, y_outer - (jaw_split_y + 0.1), 14.0, (-4.0, 0.5 * (jaw_split_y + 0.1 + y_outer), 127.0)
    )
    # Left spine stops at Z=119.8 (0.2 mm clear of pad_m6 underside at Z=120.0), connects cleanly to jaw_outer_wall (Z=119.4..134.0)!
    left_spine = make_box(66.0, 4.4, 62.3, (-3.0, 31.8, 88.65))
    left_upper_rib = make_box(66.0, 7.6, 4.8, (-3.0, 30.2, 117.4))

    w_pts_left = [
        (-36.0, 34.0),
        (30.5, 34.0),
        (30.5, 15.5),
        (28.1, 15.5),
        (28.1, 21.85),
        (-33.1, 23.60),
        (-33.1, 15.5),
        (-36.0, 15.5),
    ]
    left_waist_jaw = extrude_wire_z(polygon_wire_xy(w_pts_left, z_jaw_bot), z_waist_top - z_jaw_bot - 0.5)

    removable_jaw = fuse(
        [jaw_outer_wall, jaw_lug_rear, jaw_lug_front, jaw_pin_boss, left_spine, left_upper_rib, left_waist_jaw]
    )

    jaw_cuts = []
    # 2x M6 through clearance holes (Ø6.6) + full 6.2 mm deep Ø11.0 counterbores (bolt heads flush inside Y=34.0!)
    for bx in qc_bolt_xs:
        jaw_cuts.append(make_cyl(3.3, 16.0, (bx, 28.0, qc_z), axis_dir=(0, 1, 0)))
        jaw_cuts.append(make_cyl(5.5, 6.4, (bx, y_outer - 3.1, qc_z), axis_dir=(0, 1, 0)))
    # 2x Ø5.0 H7 dowel pin holes
    for px in qc_pin_xs:
        jaw_cuts.append(make_cyl(2.5, 7.5, (px, jaw_split_y + 3.5, qc_z), axis_dir=(0, 1, 0)))

    removable_jaw = cut(removable_jaw, jaw_cuts)

    # -----------------------------------------------------------------------
    # PART 3: SHORE 70A SILICONE / PU ANTI-VIBRATION LINERS (1.8-2.0 mm thick)
    # -----------------------------------------------------------------------
    liner_right = extrude_wire_z(
        polygon_wire_xy([(-31.5, -23.45), (26.5, -21.70), (26.5, -19.95), (-31.5, -21.70)], z_jaw_bot + 1.0),
        27.5,
    )
    liner_left = extrude_wire_z(
        polygon_wire_xy([(-31.5, 21.70), (26.5, 19.95), (26.5, 21.70), (-31.5, 23.45)], z_jaw_bot + 1.0),
        27.5,
    )
    liner_top = make_box(30.0, 26.0, 1.8, (-3.0, 0.0, 119.0))
    liners = make_compound([liner_right, liner_left, liner_top])

    # -----------------------------------------------------------------------
    # PART 4: STANDARD FASTENERS
    # -----------------------------------------------------------------------
    fast_list = []
    for dx, dy in mp["fixture_mounting_holes"]["coords_xy"]:
        hx, hy = cx + dx, dy
        fast_list.append(fuse([make_cyl(4.9, 5.8, (hx, hy, 124.0)), make_cyl(2.9, 15.0, (hx, hy, 134.5))]))
    for bx in qc_bolt_xs:
        fast_list.append(
            fuse([
                make_cyl(4.9, 5.8, (bx, 30.9, qc_z), axis_dir=(0, 1, 0)),
                make_cyl(2.9, 20.0, (bx, 18.0, qc_z), axis_dir=(0, 1, 0)),
            ])
        )
    for px in qc_pin_xs:
        fast_list.append(make_cyl(2.45, 13.0, (px, jaw_split_y, qc_z), axis_dir=(0, 1, 0)))

    fasteners = make_compound(fast_list)
    return fixed_saddle, removable_jaw, liners, fasteners


def export_2d_drawings(specs: dict, fixed_saddle, removable_jaw):
    """Export clean 2D engineering drawings (DXF + PDF) with critical CNC dimensions."""
    DRAWINGS_DIR.mkdir(parents=True, exist_ok=True)
    dxf_path = DRAWINGS_DIR / "fixture_2d_drawings.dxf"
    pdf_path = DRAWINGS_DIR / "fixture_2d_overview.pdf"

    bmin, bmax = shape_bbox(make_compound([fixed_saddle, removable_jaw]))
    fw_x = round(bmax[0] - bmin[0], 2)
    fw_y = round(bmax[1] - bmin[1], 2)
    fw_z = round(bmax[2] - bmin[2], 2)

    # 1. DXF Drawing (R2010, directly openable in AutoCAD / SolidWorks 2018)
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    doc.layers.add("OUTLINE", color=7)
    doc.layers.add("HIDDEN", color=8, linetype="DASHED")
    doc.layers.add("CENTER", color=1)
    doc.layers.add("DIM_TEXT", color=3)

    # Top View (X-Y)
    msp.add_lwpolyline([(-42, -34), (34, -34), (34, 34), (-42, 34), (-42, -34)], dxfattribs={"layer": "OUTLINE"})
    msp.add_circle((-4.0, 0.0), 39.0, dxfattribs={"layer": "HIDDEN"})
    for dx in (-22.275, 22.275):
        for dy in (-22.275, 22.275):
            msp.add_circle((-4.0 + dx, dy), 3.3, dxfattribs={"layer": "OUTLINE"})
            msp.add_circle((-4.0 + dx, dy), 5.5, dxfattribs={"layer": "HIDDEN"})
    for bx in (-35.5, 27.5):
        msp.add_line((bx, 12.0), (bx, 34.0), dxfattribs={"layer": "CENTER"})
    for px in (-15.0, 7.0):
        msp.add_line((px, 20.0), (px, 33.5), dxfattribs={"layer": "CENTER"})
    msp.add_text("TOP VIEW (X-Y) - 4x M6 @ 44.55x44.55, Total 76x68mm", dxfattribs={"height": 3.0, "layer": "DIM_TEXT"}).set_placement((-44, 44))

    # Front View (Y-Z)
    ox = 140.0
    msp.add_lwpolyline(
        [(ox - 34, 57.5), (ox - 34, 134), (ox + 34, 134), (ox + 34, 57.5), (ox + 21.85, 57.5), (ox + 21.85, 87.0),
         (ox + 29.6, 87.0), (ox + 29.6, 120.0), (ox - 29.6, 120.0), (ox - 29.6, 87.0), (ox - 21.85, 87.0),
         (ox - 21.85, 57.5), (ox - 34, 57.5)],
        dxfattribs={"layer": "OUTLINE"},
    )
    msp.add_lwpolyline(
        [(ox - 31.5, 134), (ox + 31.5, 134), (ox + 31.5, 146), (ox - 31.5, 146), (ox - 31.5, 134)],
        dxfattribs={"layer": "HIDDEN"},
    )
    msp.add_text("FRONT VIEW (Y-Z) - Width 68.0mm (<70mm Pad), Min Z=57.5mm", dxfattribs={"height": 3.0, "layer": "DIM_TEXT"}).set_placement((ox - 45, 154))

    # Left Side View (X-Z)
    oy = -160.0
    msp.add_lwpolyline([(-42, oy + 120), (34, oy + 120), (34, oy + 134), (-42, oy + 134), (-42, oy + 120)], dxfattribs={"layer": "OUTLINE"})
    msp.add_lwpolyline([(-36, oy + 57.5), (30.5, oy + 57.5), (30.5, oy + 120), (-36, oy + 120), (-36, oy + 57.5)], dxfattribs={"layer": "OUTLINE"})
    for bx in (-35.5, 27.5):
        msp.add_circle((bx, oy + 127.0), 5.5, dxfattribs={"layer": "OUTLINE"})
    for px in (-15.0, 7.0):
        msp.add_circle((px, oy + 127.0), 2.5, dxfattribs={"layer": "OUTLINE"})
    msp.add_text("LEFT VIEW (X-Z) - 2x M6 QC Bolts (X=-35.5,+27.5) & 2x D5 Dowels", dxfattribs={"height": 3.0, "layer": "DIM_TEXT"}).set_placement((-45, oy + 144))

    doc.saveas(str(dxf_path))

    # 2. PDF Engineering Drawing Sheet (A3 landscape)
    fig = plt.figure(figsize=(16.5, 11.7), dpi=150, facecolor="white")
    fig.suptitle(
        "DEVON 2231-1-104 Robotic Quick-Change Waist Fixture - Engineering Drawing (Unit: mm)",
        fontsize=14,
        fontweight="bold",
        y=0.97,
    )

    ax1 = fig.add_subplot(2, 2, 1)
    ax1.set_title("TOP VIEW (X-Y) - Robot Plate Interface", fontsize=10, fontweight="bold")
    ax1.add_patch(Rectangle((-42, -34), 76, 68, fill=True, facecolor="#E8EDF2", edgecolor="#1E293B", lw=1.5))
    ax1.add_patch(Rectangle((-52, -35), 104, 70, fill=False, edgecolor="#DC2626", ls="--", lw=1.0, label="Sander Pad 104x70"))
    ax1.add_patch(Circle((-4.0, 0.0), 39.0, fill=False, edgecolor="#475569", ls="-.", lw=1.2, label="Plate Ø78 (63 flat)"))
    for dx in (-22.275, 22.275):
        for dy in (-22.275, 22.275):
            ax1.add_patch(Circle((-4.0 + dx, dy), 3.3, fill=True, facecolor="white", edgecolor="#0F172A", lw=1.2))
            ax1.add_patch(Circle((-4.0 + dx, dy), 5.5, fill=False, edgecolor="#0F172A", ls=":", lw=0.9))
    for bx in (-35.5, 27.5):
        ax1.plot([bx, bx], [22.0, 34.0], color="#2563EB", lw=2.5, label="2x M6 QC Bolt" if bx < 0 else "")
    for px in (-15.0, 7.0):
        ax1.plot([px, px], [20.0, 33.0], color="#059669", lw=2.0, label="2x Ø5 Dowel" if px < 0 else "")
    ax1.annotate("44.55 mm", xy=(-4, 22.275), xytext=(-4, 27.5), ha="center", fontsize=8, color="#0F172A")
    ax1.annotate(f"Fixture L={fw_x} x W={fw_y} mm (<104x70)", xy=(-4, -44.5), ha="center", fontsize=8, fontweight="bold")
    ax1.set_xlim(-62, 62); ax1.set_ylim(-50, 50); ax1.set_aspect("equal"); ax1.grid(True, alpha=0.3)
    ax1.set_xlabel("X (mm, +Front)"); ax1.set_ylabel("Y (mm, +Left)"); ax1.legend(loc="lower right", fontsize=7)

    ax2 = fig.add_subplot(2, 2, 2)
    ax2.set_title("FRONT VIEW (Y-Z) - Waist Recess & Sideways Extraction (+Y)", fontsize=10, fontweight="bold")
    ax2.add_patch(Rectangle((-35, 0), 70, 9.5, facecolor="#94A3B8", edgecolor="#334155", alpha=0.5, label="Pad 70mm"))
    ax2.add_patch(Rectangle((-26.5, 18.5), 53, 28, facecolor="#FCA5A5", edgecolor="#DC2626", alpha=0.45, label="Sander Body"))
    ax2.add_patch(Rectangle((-21.0, 57.0), 42, 30.5, facecolor="#FCA5A5", edgecolor="#DC2626", alpha=0.55))
    ax2.add_patch(Rectangle((-28.5, 87.5), 57, 30.5, facecolor="#FCA5A5", edgecolor="#DC2626", alpha=0.45))
    ax2.add_patch(Rectangle((-34, 120), 60.5, 14, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.4, label="Part 1: Fixed Saddle"))
    ax2.add_patch(Rectangle((-34, 57.5), 4.4, 62.5, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.4))
    ax2.add_patch(Rectangle((-34, 57.5), 11.2, 29.5, facecolor="#CBD5E1", edgecolor="#0F172A", lw=1.4))
    ax2.add_patch(Rectangle((26.6, 120), 7.4, 14, facecolor="#93C5FD", edgecolor="#1D4ED8", lw=1.4, label="Part 2: Removable Jaw"))
    ax2.add_patch(Rectangle((29.6, 57.5), 4.4, 62.5, facecolor="#93C5FD", edgecolor="#1D4ED8", lw=1.4))
    ax2.add_patch(Rectangle((22.8, 57.5), 11.2, 29.5, facecolor="#93C5FD", edgecolor="#1D4ED8", lw=1.4))
    ax2.add_patch(Rectangle((-22.8, 58.5), 1.8, 27.5, facecolor="#111827", edgecolor="none", label="2mm Silicone Liner"))
    ax2.add_patch(Rectangle((21.0, 58.5), 1.8, 27.5, facecolor="#111827", edgecolor="none"))
    ax2.add_patch(Rectangle((-31.5, 134), 63, 12, facecolor="#64748B", edgecolor="#0F172A", lw=1.3, label="Robot Plate (63x12)"))
    ax2.annotate("Remove 2x M6\nSlide Sander +Y ->", xy=(36, 72), xytext=(22, 36),
                 arrowprops=dict(arrowstyle="->", color="#2563EB", lw=2), fontsize=8, color="#1D4ED8", fontweight="bold")
    ax2.set_xlim(-50, 68); ax2.set_ylim(-8, 160); ax2.set_aspect("equal"); ax2.grid(True, alpha=0.3)
    ax2.set_xlabel("Y (mm)"); ax2.set_ylabel("Z (mm)"); ax2.legend(loc="lower left", fontsize=7)

    ax3 = fig.add_subplot(2, 2, 3)
    ax3.set_title("LEFT SIDE VIEW (X-Z) - 2x M6 Quick-Change & Clearance", fontsize=10, fontweight="bold")
    ax3.add_patch(Rectangle((-52, 0), 104, 9.5, facecolor="#94A3B8", edgecolor="#334155", alpha=0.5))
    ax3.add_patch(Rectangle((-43.5, 18.5), 88.5, 28, facecolor="#FCA5A5", edgecolor="#DC2626", alpha=0.45))
    ax3.add_patch(Rectangle((-33, 57), 61, 30.5, facecolor="#FCA5A5", edgecolor="#DC2626", alpha=0.55))
    ax3.add_patch(Rectangle((-36, 87.5), 74, 30.5, facecolor="#FCA5A5", edgecolor="#DC2626", alpha=0.45))
    ax3.add_patch(Rectangle((-74, 82.5), 41, 27.5, facecolor="#FCA5A5", edgecolor="#DC2626", alpha=0.45))
    ax3.add_patch(Rectangle((-42, 120), 76, 14, facecolor="#93C5FD", edgecolor="#1D4ED8", lw=1.4, alpha=0.75))
    ax3.add_patch(Rectangle((-36, 57.5), 66.5, 62.5, facecolor="#93C5FD", edgecolor="#1D4ED8", lw=1.2, alpha=0.55))
    ax3.add_patch(Rectangle((-43, 134), 78, 12, facecolor="#64748B", edgecolor="#0F172A", lw=1.3))
    for bx in (-35.5, 27.5):
        ax3.add_patch(Circle((bx, 127.0), 5.5, fill=True, facecolor="#1E293B", edgecolor="white", lw=1.0))
        ax3.text(bx, 113.0, f"M6\nX={bx}", ha="center", fontsize=7, color="#1D4ED8", fontweight="bold")
    for px in (-15.0, 7.0):
        ax3.add_patch(Circle((px, 127.0), 2.5, fill=True, facecolor="#059669", edgecolor="white", lw=0.8))
    ax3.set_xlim(-90, 65); ax3.set_ylim(-8, 160); ax3.set_aspect("equal"); ax3.grid(True, alpha=0.3)
    ax3.set_xlabel("X (mm, +Front)"); ax3.set_ylabel("Z (mm)")

    ax4 = fig.add_subplot(2, 2, 4)
    ax4.axis("off")
    notes = (
        "TECHNICAL SPECIFICATIONS & BOM\n"
        "======================================================\n"
        f"1. Overall Fixture Envelope:  {fw_x} (X) x {fw_y} (Y) x {fw_z} (Z) mm\n"
        "   - Strictly inside sander 104 x 70 mm base footprint\n"
        "   - Lowest fixture Z = 57.5 mm (33.5 mm above vibrating pad/clamps)\n\n"
        "2. Robot Mounting Plate Interface (from Robot Plate SLDPRT):\n"
        "   - Plate: Ø78 mm OD, 63.0 mm flat-to-flat, 12.0 mm thick\n"
        "   - 4x M6 SHCS @ 44.55 x 44.55 mm (PCD Ø63.0 mm), center X=-4.0\n"
        "   - Permanent mount (NEVER loosened during sander swap)\n\n"
        "3. Quick-Change Mechanism (2-Screw Side Release +Y):\n"
        "   - 2x ISO 4762 M6x25 (12.9) + Nord-Lock NL6 anti-vibration washers\n"
        "   - 2x ISO 8734 Ø5x14 hardened dowel pins (H7/g6 repeatability)\n"
        "   - Fixed right saddle + front/rear corner stops + top arch pad\n"
        "     provide repeatable 6-DOF locating on tool replacement\n\n"
        "4. Materials & Surface Finish:\n"
        "   - Part 1 & 2: 6061-T6 Aluminum Alloy, CNC milled, hard anodized\n"
        "   - Part 3 Liners: 2.0 mm Shore 70A Polyurethane / Silicone pad\n"
        "   - Thread Inserts: M6 stainless Helicoil in 2x QC tapped holes\n\n"
        "5. Vibration & Pre-Machining Notice:\n"
        "   - Rated for 15,000 rpm (250 Hz, ±0.7 mm orbit). Use Loctite 243\n"
        "     on 4x plate bolts & Nord-Lock washers on 2x quick-change bolts.\n"
        "   - Sander body calibrated from 6 ortho photos (+/-1.0 mm); verify\n"
        "     actual waist width with caliper before final CNC finish pass.\n"
    )
    ax4.text(
        0.02, 0.96, notes, va="top", ha="left", family="monospace", fontsize=8.5,
        bbox=dict(boxstyle="round,pad=0.6", facecolor="#F8FAFC", edgecolor="#CBD5E1"),
    )

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(pdf_path)
    plt.close(fig)
    print(f"Exported 2D drawings: {dxf_path.name}, {pdf_path.name}")


def main():
    CAD_DIR.mkdir(parents=True, exist_ok=True)
    specs = load_specs()

    print("1/5 Building 1:1 DEVON 2231-1-104 external solid model...")
    sander = build_devon_sander(specs)
    export_step_single(sander, CAD_DIR / "devon_2231_body.step", "DEVON_2231_1_104_Body", (0.84, 0.20, 0.16))

    print("2/5 Building exact Robot Mounting Plate reference (机器侧连接板)...")
    plate = build_robot_mounting_plate(specs, z_bottom=134.0, cx=-4.0)
    export_step_single(plate, CAD_DIR / "robot_mounting_plate_ref.step", "Robot_Mounting_Plate_Ref", (0.42, 0.45, 0.50))

    print("3/5 Building Quick-Change Waist Fixture parts...")
    fixed_saddle, removable_jaw, liners, fasteners = build_fixture_parts(specs)
    export_step_single(fixed_saddle, CAD_DIR / "fixture_fixed_saddle.step", "Fixture_01_Fixed_Saddle_6061T6", (0.74, 0.77, 0.82))
    export_step_single(removable_jaw, CAD_DIR / "fixture_removable_jaw.step", "Fixture_02_Removable_Jaw_6061T6", (0.22, 0.52, 0.85))
    export_step_single(liners, CAD_DIR / "fixture_liners.step", "Fixture_03_AntiVibration_Liners_70A", (0.15, 0.15, 0.17))
    export_step_single(fasteners, CAD_DIR / "fixture_fasteners.step", "Fixture_04_Fasteners_M6_Dowel5", (0.10, 0.10, 0.12))

    print("4/5 Exporting named multi-part STEP assemblies (AP214)...")
    export_step_assembly(
        [
            ("DEVON_2231_1_104_Body", sander, (0.84, 0.20, 0.16)),
            ("Robot_Mounting_Plate_Ref", plate, (0.42, 0.45, 0.50)),
            ("Fixture_01_Fixed_Saddle_6061T6", fixed_saddle, (0.74, 0.77, 0.82)),
            ("Fixture_02_Removable_Jaw_6061T6", removable_jaw, (0.22, 0.52, 0.85)),
            ("Fixture_03_AntiVibration_Liners_70A", liners, (0.15, 0.15, 0.17)),
            ("Fixture_04_Fasteners_M6_Dowel5", fasteners, (0.10, 0.10, 0.12)),
        ],
        CAD_DIR / "assembly_complete.step",
    )
    export_step_assembly(
        [
            ("Fixture_01_Fixed_Saddle_6061T6", fixed_saddle, (0.74, 0.77, 0.82)),
            ("Fixture_02_Removable_Jaw_6061T6", removable_jaw, (0.22, 0.52, 0.85)),
            ("Fixture_03_AntiVibration_Liners_70A", liners, (0.15, 0.15, 0.17)),
            ("Fixture_04_Fasteners_M6_Dowel5", fasteners, (0.10, 0.10, 0.12)),
        ],
        CAD_DIR / "assembly_fixture_only.step",
    )

    print("5/5 Exporting 2D engineering drawings (DXF + PDF)...")
    export_2d_drawings(specs, fixed_saddle, removable_jaw)
    print("ALL CAD EXPORTS COMPLETED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
