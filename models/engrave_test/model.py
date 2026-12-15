"""Test tile for engraved top-face detail: which groove, rib, island and hole sizes print clean, under ironing
and without it. Each row steps one property from small to large, left to right; the last two rows are real
coin holder labels as a check."""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import manifold3d as mf
import numpy as np
from shapely.geometry import Point, Polygon, box as shp_box
from shapely.ops import unary_union

NAME = "Engrave test"
PARAMS = [dict(key="show", label="Show", min=0, max=1, step=1, default=0, options=["Both tiles", "One tile"])]

LAYER = 0.10                    # coin holder: owner's 0.1 mm layers
RECESS = 7 * LAYER              # coin holder engraving depth
TILE = (62.0, 58.0)             # design choice: 8 columns at PITCH plus the row margin
THICK = 2.4                     # design choice: deepest pocket 1.4 mm plus 1 mm floor
PITCH = 6.0                     # design choice: column spacing, room for the largest feature
ROW = 6.5                       # design choice: row spacing
X0 = -TILE[0] / 2 + 8.0         # first column centre; the left margin holds the row marks
LINE = 4.0                      # groove length in rows A and B
FRAME = 1.0                     # groove width round ribs and islands: wide enough to print clean
CORNER_CUT = 5.0                # chamfered corner: top left, to tell which way up the tile is

GROOVES = [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2]   # around the 0.84 mm two-line-width limit
RIBS = [0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2, 1.5]
ISLANDS = [0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0, 2.5]
HOLES = [0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0]
DEPTHS = [0.3, 0.5, 0.7, 1.0, 1.4]                     # 4 x 4 mm pockets
LABELS = [("10฿", "Thailand"), ("1元", "Taiwan"), ("25¢", "USA"), ("5角", "China")]
BOLDER = 0.15                   # row H: each label's strokes this much wider than the holder's

ROWS = [("A", "groove along Y", GROOVES), ("B", "groove along X", GROOVES), ("C", "rib between 1 mm grooves", RIBS),
        ("D", "island in a 1 mm groove ring", ISLANDS), ("E", "round hole", HOLES), ("F", "pocket depth", DEPTHS),
        ("G", "holder labels as printed", None), ("H", f"holder labels +{BOLDER} mm stroke", None)]


def _coin_model():
    """The coin holder model, for its label outlines and per-country label settings."""
    folder = pathlib.Path(__file__).resolve().parent.parent / "coin_holder"
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
    spec = importlib.util.spec_from_file_location("coin_holder_model_for_engrave_test", folder / "model.py")
    if spec is None or spec.loader is None:
        raise ValueError(f"coin holder model not found in {folder}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _row_y(i: int) -> float:
    return TILE[1] / 2 - 6.5 - i * ROW


def _feature(row: str, value: float, x: float, y: float):
    if row == "A":
        return shp_box(x - value / 2, y - LINE / 2, x + value / 2, y + LINE / 2)
    if row == "B":
        return shp_box(x - LINE / 2, y - value / 2, x + LINE / 2, y + value / 2)
    if row == "C":
        half = value / 2 + FRAME
        return shp_box(x - half, y - LINE / 2, x + half, y + LINE / 2).difference(
            shp_box(x - value / 2, y - LINE / 2 - 1, x + value / 2, y + LINE / 2 + 1))
    if row == "D":
        return Point(x, y).buffer(value / 2 + FRAME, quad_segs=32).difference(Point(x, y).buffer(value / 2, quad_segs=32))
    if row == "E":
        return Point(x, y).buffer(value / 2, quad_segs=32)
    raise ValueError(row)


def _marks(n: int, x: float, y: float):
    """Row number as n small square pits in two columns in the margin, so the row reads without text."""
    pits = []
    for k in range(n):
        cx, cy = x + (k % 2) * 1.4 - 0.7, y + 2.1 - (k // 2) * 1.4
        pits.append(shp_box(cx - 0.5, cy - 0.5, cx + 0.5, cy + 0.5))
    return pits


def _outline():
    w, h = TILE
    return Polygon([(-w / 2 + CORNER_CUT, h / 2), (w / 2, h / 2), (w / 2, -h / 2), (-w / 2, -h / 2),
                    (-w / 2, h / 2 - CORNER_CUT)])


def _to_cs(geom) -> mf.CrossSection:
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    rings = []
    for poly in polys:
        rings.append(np.asarray(poly.exterior.coords)[:-1])
        rings.extend(np.asarray(r.coords)[:-1] for r in poly.interiors)
    return mf.CrossSection(rings, mf.FillRule.EvenOdd)


def tile() -> mf.Manifold:
    coin = _coin_model()
    solid = _to_cs(_outline()).extrude(THICK)
    cuts = []
    flat = []
    for i, (row, _, values) in enumerate(ROWS):
        y = _row_y(i)
        flat += _marks(i + 1, -TILE[0] / 2 + 2.5, y)
        if row in "ABCDE":
            flat += [_feature(row, v, X0 + j * PITCH, y) for j, v in enumerate(values)]
        elif row == "F":
            for j, d in enumerate(values):
                x = X0 + (j * 1.5 + 0.5) * PITCH
                cuts.append(_to_cs(shp_box(x - 2, y - 2, x + 2, y + 2)).extrude(d + 1).translate([0, 0, THICK - d]))
        else:
            extra = BOLDER if row == "H" else 0.0
            for j, (text, land) in enumerate(LABELS):
                style = coin.STYLE[land]
                mark = coin._label_mark(text, float(style["label_weight"]) + extra, float(style.get("label_h", coin.LABEL_H)))
                face = coin._no_specks(mf.CrossSection(mark.placed(1.0, X0 + 3.5 + j * 13.0, y), mf.FillRule.EvenOdd))
                cuts.append(face.extrude(RECESS + 1).translate([0, 0, THICK - RECESS]))
    cuts.append(_to_cs(unary_union(flat)).extrude(RECESS + 1).translate([0, 0, THICK - RECESS]))
    out = solid - mf.Manifold.batch_boolean(cuts, mf.OpType.Add)
    if out.status() != mf.Error.NoError or out.volume() <= 0:
        raise ValueError("the tile did not build")
    return out


def parts(p):
    one = tile()
    return [("ironed", one), ("not ironed", one.translate([TILE[0] + 8, 0, 0]))]


def build(**p):
    pieces = parts(p)[: 1 if int(p.get("show", 0)) else 2]
    verts, tris, cols = [], [], []
    for k, (_, solid) in enumerate(pieces):
        mesh = solid.to_mesh()
        v, t = np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)
        tris.append(t + sum(len(x) for x in verts))
        verts.append(v)
        cols.append(np.tile([0.65, 0.66, 0.67] if k == 0 else [0.55, 0.6, 0.7], (len(t), 1)))
    return np.vstack(verts), np.vstack(tris), np.vstack(cols)


def stats(p):
    out = {"tile": f"{TILE[0]:.0f} x {TILE[1]:.0f} x {THICK} mm, engraved {RECESS:.1f} mm, chamfered corner top left",
           "tiles": "left ironed, right not ironed (set per object in the print file)"}
    for i, (row, what, values) in enumerate(ROWS):
        vals = ", ".join(f"{v:g}" for v in values) if values else ", ".join(t for t, _ in LABELS)
        out[f"row {row} ({i + 1} pits)"] = f"{what}: {vals}" + (" mm" if values else "")
    return out
