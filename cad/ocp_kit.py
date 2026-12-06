"""Clean, rock-solid OpenCASCADE (OCP 8.0) B-Rep modeling and STEP AP214 XCAF helper toolkit."""
import math
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeSolid,
    BRepBuilderAPI_MakeWire,
    BRepBuilderAPI_Sewing,
    BRepBuilderAPI_Transform,
)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepLib import BRepLib
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.GC import GC_MakeArcOfCircle
from OCP.Geom import Geom_BSplineSurface
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.TCollection import TCollection_ExtendedString
from OCP.TColgp import TColgp_Array2OfPnt
from OCP.TColStd import TColStd_Array1OfInteger, TColStd_Array1OfReal
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Shape, TopoDS_Wire
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_DocumentTool
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec


def make_box(lx: float, ly: float, lz: float, center: Tuple[float, float, float] = (0, 0, 0)) -> TopoDS_Shape:
    cx, cy, cz = center
    p = gp_Pnt(cx - lx / 2.0, cy - ly / 2.0, cz - lz / 2.0)
    return BRepPrimAPI_MakeBox(p, lx, ly, lz).Shape()


def make_cyl(
    radius: float,
    height: float,
    center: Tuple[float, float, float] = (0, 0, 0),
    axis_dir: Tuple[float, float, float] = (0, 0, 1),
) -> TopoDS_Shape:
    dx, dy, dz = axis_dir
    norm = math.sqrt(dx * dx + dy * dy + dz * dz)
    dx, dy, dz = dx / norm, dy / norm, dz / norm
    cx, cy, cz = center
    base = gp_Pnt(cx - dx * height / 2.0, cy - dy * height / 2.0, cz - dz * height / 2.0)
    ax2 = gp_Ax2(base, gp_Dir(dx, dy, dz))
    return BRepPrimAPI_MakeCylinder(ax2, radius, height).Shape()


def translate(shape: TopoDS_Shape, dx: float, dy: float, dz: float) -> TopoDS_Shape:
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(dx, dy, dz))
    return BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def rotate(
    shape: TopoDS_Shape,
    origin: Tuple[float, float, float],
    axis_dir: Tuple[float, float, float],
    angle_deg: float,
) -> TopoDS_Shape:
    trsf = gp_Trsf()
    ax = gp_Ax1(gp_Pnt(*origin), gp_Dir(*axis_dir))
    trsf.SetRotation(ax, math.radians(angle_deg))
    return BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def fuse(shapes: Sequence[TopoDS_Shape]) -> TopoDS_Shape:
    res = shapes[0]
    for s in shapes[1:]:
        op = BRepAlgoAPI_Fuse(res, s)
        op.Build()
        res = op.Shape()
    return res


def cut(base: TopoDS_Shape, tools: Sequence[TopoDS_Shape]) -> TopoDS_Shape:
    res = base
    for t in tools:
        op = BRepAlgoAPI_Cut(res, t)
        op.Build()
        res = op.Shape()
    return res


def common(a: TopoDS_Shape, b: TopoDS_Shape) -> TopoDS_Shape:
    op = BRepAlgoAPI_Common(a, b)
    op.Build()
    return op.Shape()


def make_compound(shapes: Sequence[TopoDS_Shape]) -> TopoDS_Compound:
    comp = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(comp)
    for s in shapes:
        builder.Add(comp, s)
    return comp


def rounded_polygon_wire_xy(pts_2d: Sequence[Tuple[float, float]], z: float, r: float) -> TopoDS_Wire:
    """Build a closed planar wire on Z=z from 2D CCW polygon vertices with circular fillet arcs of radius r."""
    n = len(pts_2d)
    pts = [np.array(p, dtype=float) for p in pts_2d]
    # Ensure CCW orientation
    area = 0.0
    for i in range(n):
        p0, p1 = pts[i], pts[(i + 1) % n]
        area += p0[0] * p1[1] - p1[0] * p0[1]
    if area < 0:
        pts = list(reversed(pts))

    wb = BRepBuilderAPI_MakeWire()
    corners = []
    for i in range(n):
        p_prev = pts[(i - 1) % n]
        p_curr = pts[i]
        p_next = pts[(i + 1) % n]
        v1 = p_prev - p_curr
        v2 = p_next - p_curr
        l1 = float(np.linalg.norm(v1))
        l2 = float(np.linalg.norm(v2))
        u1 = v1 / l1
        u2 = v2 / l2
        dot = max(-0.9999, min(0.9999, float(np.dot(u1, u2))))
        ang = math.acos(dot)
        if r <= 1e-4 or abs(math.pi - ang) < 1e-3:
            corners.append((p_curr, p_curr, None))
            continue
        tan_half = math.tan(ang / 2.0)
        dist = r / tan_half
        max_dist = min(l1, l2) * 0.45
        if dist > max_dist:
            dist = max_dist
            rr = dist * tan_half
        else:
            rr = r
        t1 = p_curr + u1 * dist
        t2 = p_curr + u2 * dist
        # Bisector direction for arc midpoint
        bis = u1 + u2
        bis = bis / float(np.linalg.norm(bis))
        center_dist = rr / math.sin(ang / 2.0)
        c_pt = p_curr + bis * center_dist
        mid = c_pt - bis * rr
        corners.append((t1, t2, mid))

    for i in range(n):
        t1, t2, mid = corners[i]
        if mid is not None and np.linalg.norm(t1 - t2) > 1e-5:
            arc = GC_MakeArcOfCircle(
                gp_Pnt(float(t1[0]), float(t1[1]), z),
                gp_Pnt(float(mid[0]), float(mid[1]), z),
                gp_Pnt(float(t2[0]), float(t2[1]), z),
            ).Value()
            wb.Add(BRepBuilderAPI_MakeEdge(arc).Edge())
        nxt_t1 = corners[(i + 1) % n][0]
        if np.linalg.norm(nxt_t1 - t2) > 1e-5:
            wb.Add(
                BRepBuilderAPI_MakeEdge(
                    gp_Pnt(float(t2[0]), float(t2[1]), z),
                    gp_Pnt(float(nxt_t1[0]), float(nxt_t1[1]), z),
                ).Edge()
            )
    return wb.Wire()


def polygon_wire_xy(pts_2d: Sequence[Tuple[float, float]], z: float) -> TopoDS_Wire:
    return rounded_polygon_wire_xy(pts_2d, z, 0.0)


def rounded_rect_wire_xy(x_rear: float, x_front: float, half_y: float, z: float, r: float) -> TopoDS_Wire:
    return rounded_polygon_wire_xy(
        [(x_rear, -half_y), (x_front, -half_y), (x_front, half_y), (x_rear, half_y)], z, r
    )


def rounded_trapezoid_wire_xy(
    x_rear: float, x_front: float, half_y_rear: float, half_y_front: float, z: float, r: float
) -> TopoDS_Wire:
    return rounded_polygon_wire_xy(
        [(x_rear, -half_y_rear), (x_front, -half_y_front), (x_front, half_y_front), (x_rear, half_y_rear)], z, r
    )


def rounded_rect_wire_yz(x: float, half_y: float, z_bot: float, z_top: float, r: float) -> TopoDS_Wire:
    """Rounded rectangle wire on plane X=x (YZ plane)."""
    w_xy = rounded_polygon_wire_xy(
        [(-half_y, z_bot), (half_y, z_bot), (half_y, z_top), (-half_y, z_top)], 0.0, r
    )
    # Map (u, v, 0) -> (x, u, v): rotate +90 around X then +90 around Z, then translate +x
    # Actually simpler: build directly in YZ!
    pts = [
        np.array([-half_y, z_bot], dtype=float),
        np.array([half_y, z_bot], dtype=float),
        np.array([half_y, z_top], dtype=float),
        np.array([-half_y, z_top], dtype=float),
    ]
    n = 4
    wb = BRepBuilderAPI_MakeWire()
    corners = []
    for i in range(n):
        p_prev, p_curr, p_next = pts[(i - 1) % n], pts[i], pts[(i + 1) % n]
        v1, v2 = p_prev - p_curr, p_next - p_curr
        l1, l2 = float(np.linalg.norm(v1)), float(np.linalg.norm(v2))
        u1, u2 = v1 / l1, v2 / l2
        ang = math.pi / 2.0
        rr = min(r, l1 * 0.48, l2 * 0.48)
        if rr <= 1e-4:
            corners.append((p_curr, p_curr, None))
            continue
        t1 = p_curr + u1 * rr
        t2 = p_curr + u2 * rr
        bis = (u1 + u2) / math.sqrt(2.0)
        c_pt = p_curr + bis * (rr * math.sqrt(2.0))
        mid = c_pt - bis * rr
        corners.append((t1, t2, mid))

    for i in range(n):
        t1, t2, mid = corners[i]
        if mid is not None and np.linalg.norm(t1 - t2) > 1e-5:
            arc = GC_MakeArcOfCircle(
                gp_Pnt(x, float(t1[0]), float(t1[1])),
                gp_Pnt(x, float(mid[0]), float(mid[1])),
                gp_Pnt(x, float(t2[0]), float(t2[1])),
            ).Value()
            wb.Add(BRepBuilderAPI_MakeEdge(arc).Edge())
        nxt_t1 = corners[(i + 1) % n][0]
        if np.linalg.norm(nxt_t1 - t2) > 1e-5:
            wb.Add(
                BRepBuilderAPI_MakeEdge(
                    gp_Pnt(x, float(t2[0]), float(t2[1])),
                    gp_Pnt(x, float(nxt_t1[0]), float(nxt_t1[1])),
                ).Edge()
            )
    return wb.Wire()


def extrude_wire_z(wire: TopoDS_Wire, dz: float) -> TopoDS_Shape:
    face = BRepBuilderAPI_MakeFace(wire, True).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(0.0, 0.0, dz)).Shape()


def loft_wires(wires: Sequence[TopoDS_Wire], ruled: bool = False) -> TopoDS_Shape:
    mk = BRepOffsetAPI_ThruSections(True, ruled, 1e-5)
    for w in wires:
        mk.AddWire(w)
    mk.Build()
    return mk.Shape()


def loft_closed_spline_sections(levels: np.ndarray, sections: np.ndarray) -> TopoDS_Shape:
    """Interpolate registered planar loops into a capped, periodic B-spline solid.

    Sections are an (N, M, 3) array with matching perimeter parameters and no
    repeated end point. Levels give the position of each section on its axis.
    """
    from scipy.interpolate import make_interp_spline

    count = sections.shape[1]
    closed = np.concatenate((sections, sections[:, :1]), axis=1)
    across = make_interp_spline(np.linspace(0.0, 1.0, count + 1), closed, axis=1, bc_type="periodic")
    along = make_interp_spline(levels, across.c, axis=1, k=min(3, len(levels) - 1))

    def knot_arrays(knots):
        values, mults = np.unique(knots, return_counts=True)
        knot_values = TColStd_Array1OfReal(1, len(values))
        multiplicities = TColStd_Array1OfInteger(1, len(values))
        for i, (value, mult) in enumerate(zip(values, mults), 1):
            knot_values.SetValue(i, float(value))
            multiplicities.SetValue(i, int(mult))
        return knot_values, multiplicities

    # SciPy represents periodic splines with a repeated run of control points
    # and exterior knots. OCCT can trim that representation to its true period.
    poles = TColgp_Array2OfPnt(1, along.c.shape[1], 1, along.c.shape[0])
    for v, row in enumerate(along.c, 1):
        for u, point in enumerate(row, 1):
            poles.SetValue(u, v, gp_Pnt(*point))
    u_knots, u_mults = knot_arrays(across.t)
    v_knots, v_mults = knot_arrays(along.t)
    surface = Geom_BSplineSurface(poles, u_knots, v_knots, u_mults, v_mults, across.k, along.k)
    surface.SetUPeriodic()

    # Split at the quarter parameters. The exact same surface and cap curves
    # underlie all faces, and intersection algorithms get smaller face bounds.
    ref = BRepBuilderAPI_Sewing(1.0e-6)
    for start in (0.0, 0.25, 0.5, 0.75):
        ref.Add(BRepBuilderAPI_MakeFace(surface, start, start + 0.25, levels[0], levels[-1], 1.0e-8).Face())
    for level in (levels[0], levels[-1]):
        edge = BRepBuilderAPI_MakeEdge(surface.VIso(level), 0.0, 1.0).Edge()
        # Matching segmentation keeps the side and planar cap edge topology exact.
        wire = BRepBuilderAPI_MakeWire()
        curve = surface.VIso(level)
        for start in (0.0, 0.25, 0.5, 0.75):
            wire.Add(BRepBuilderAPI_MakeEdge(curve, start, start + 0.25).Edge())
        ref.Add(BRepBuilderAPI_MakeFace(wire.Wire(), True).Face())
    ref.Perform()
    shell = TopoDS.Shell_s(ref.SewedShape())
    solid = BRepBuilderAPI_MakeSolid(shell).Solid()
    if not BRepLib.OrientClosedSolid_s(solid) or not shape_is_valid(solid):
        raise ValueError("The periodic section loft did not produce a valid closed solid")
    return solid


def shape_volume(shape: TopoDS_Shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return float(props.Mass())


def shape_solid_count(shape: TopoDS_Shape) -> int:
    exp = TopExp_Explorer(shape, TopAbs_SOLID)
    cnt = 0
    while exp.More():
        cnt += 1
        exp.Next()
    return cnt


def shape_bbox(shape: TopoDS_Shape) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box)
    xmin, ymin, zmin, xmax, ymax, zmax = box.Get()
    return (xmin, ymin, zmin), (xmax, ymax, zmax)


def shape_is_valid(shape: TopoDS_Shape) -> bool:
    return bool(BRepCheck_Analyzer(shape).IsValid())


def shape_metrics(shape: TopoDS_Shape) -> dict:
    bmin, bmax = shape_bbox(shape)
    return {
        "valid": shape_is_valid(shape),
        "solid_count": shape_solid_count(shape),
        "volume_mm3": round(shape_volume(shape), 2),
        "bbox_min": [round(v, 3) for v in bmin],
        "bbox_max": [round(v, 3) for v in bmax],
        "size_xyz": [round(bmax[i] - bmin[i], 3) for i in range(3)],
    }


def interference_volume(a: TopoDS_Shape, b: TopoDS_Shape) -> float:
    try:
        c = common(a, b)
        v = shape_volume(c)
        return round(max(0.0, v), 4)
    except Exception:
        return 0.0


def export_step_single(shape: TopoDS_Shape, path: Path, name: str = "", rgb: Tuple[float, float, float] = None):
    """Export a single named/colored STEP AP214 solid (SolidWorks 2018 compatible)."""
    if name or rgb is not None:
        export_step_assembly([(name or path.stem, shape, rgb or (0.7, 0.7, 0.7))], path)
        return
    Interface_Static.SetCVal_s("write.step.schema", "AP214")
    Interface_Static.SetCVal_s("write.step.unit", "MM")
    writer = STEPControl_Writer()
    writer.Transfer(shape, STEPControl_AsIs)
    status = writer.Write(str(path))
    if status != IFSelect_RetDone:
        raise RuntimeError(f"STEP export failed for {path}")


def export_step_assembly(items: Sequence[Tuple[str, TopoDS_Shape, Tuple[float, float, float]]], path: Path):
    """Export named & colored multi-part STEP AP214 assembly via XCAF (SolidWorks 2018 compatible)."""
    Interface_Static.SetCVal_s("write.step.schema", "AP214")
    Interface_Static.SetCVal_s("write.step.unit", "MM")
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    shape_tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    color_tool = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())

    for label_name, shp, rgb in items:
        lbl = shape_tool.AddShape(shp, False)
        TDataStd_Name.Set_s(lbl, TCollection_ExtendedString(label_name))
        if rgb is not None:
            col = Quantity_Color(rgb[0], rgb[1], rgb[2], Quantity_TOC_RGB)
            color_tool.SetColor(lbl, col, XCAFDoc_ColorGen)

    writer = STEPCAFControl_Writer()
    writer.SetColorMode(True)
    writer.SetNameMode(True)
    writer.Transfer(doc, STEPControl_AsIs)
    status = writer.Write(str(path))
    if status != IFSelect_RetDone:
        raise RuntimeError(f"STEPCAF export failed for {path}")


def import_step(path: Path) -> TopoDS_Shape:
    reader = STEPControl_Reader()
    status = reader.ReadFile(str(path))
    if status != IFSelect_RetDone:
        raise RuntimeError(f"Failed to read STEP file: {path}")
    reader.TransferRoots()
    return reader.OneShape()


def tessellate_triangles(shape: TopoDS_Shape, lin_defl: float = 0.6) -> np.ndarray:
    BRepMesh_IncrementalMesh(shape, lin_defl, False, 0.5, True)
    all_tris = []
    exp = TopExp_Explorer(shape, TopAbs_FACE)
    while exp.More():
        face = TopoDS.Face_s(exp.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, loc)
        if tri is not None:
            trsf = loc.Transformation()
            n_nodes = tri.NbNodes()
            pts = np.empty((n_nodes, 3), dtype=float)
            for i in range(1, n_nodes + 1):
                p = tri.Node(i).Transformed(trsf)
                pts[i - 1] = (p.X(), p.Y(), p.Z())
            n_tris = tri.NbTriangles()
            idx = np.empty((n_tris, 3), dtype=int)
            for i in range(1, n_tris + 1):
                t = tri.Triangle(i)
                n1, n2, n3 = t.Get()
                idx[i - 1] = (n1 - 1, n2 - 1, n3 - 1)
            all_tris.append(pts[idx])
        exp.Next()
    if not all_tris:
        return np.zeros((0, 3, 3))
    return np.vstack(all_tris)
