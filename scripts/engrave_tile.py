"""Engrave test tile: each row steps one property of engraved top-face detail from small to large, left to right,
so text and symbols in any script can be sized from what printed clean. See docs/engrave-test.md."""
from __future__ import annotations

import math

import manifold3d as mf
import numpy as np
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from shapely.affinity import rotate, translate
from shapely.geometry import Point, Polygon, box as shp_box
from shapely.ops import unary_union

LAYER = 0.10                    # owner's 0.1 mm layers
RECESS = 7 * LAYER              # the coin holder's engraving depth
THICK = 1.4                     # owner: thin to save filament; deepest groove 0.7 mm (the holders' depth) on a 0.7 mm floor
LINE = 3.0                      # groove length
FRAME = 1.0                     # groove width round ribs and islands, wide enough to print clean
GAP = 1.6                       # plastic between rows
EDGE = 1.5                      # plastic from a feature to the tile edge
# owner: the tile's area is filament and time; each row is a strip only as long as its own features, so the
# outline steps on the right
LABEL_TEXT = 2.2                # owner: the label is not part of the test; small, regular weight, raised
LABEL_RAISE = 0.4
LABEL_STRIP = 0.8               # the label's strip is this thick, so the label's top stays under the test face

FONTS = {"latin": "C:/Windows/Fonts/segoeuib.ttf", "thai": "C:/Windows/Fonts/LeelaUIb.ttf",
         "chinese": "C:/Windows/Fonts/msyhbd.ttc", "japanese": "C:/Windows/Fonts/YuGothB.ttc",
         "label": "C:/Windows/Fonts/segoeui.ttf"}
SAMPLES = [("Ag8", "latin"), ("ไทย", "thai"), ("書鬱", "chinese"), ("あ", "japanese")]   # open, looped, dense

ROWS = [   # key, what, kind, values, pitch (mm)
    ("A", "groove along Y", "groove_y", [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2], 2.8),
    ("B", "groove along X", "groove_x", [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2], 4.6),
    ("C", "groove at 45°", "groove_d", [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2], 3.4),
    ("D", "rib between two 1 mm grooves", "rib", [0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5], 5.1),
    ("E", "comb: 3 grooves and 2 ribs, all this wide", "comb", [0.4, 0.5, 0.6, 0.7, 0.8], 5.6),
    ("F", "island in a 1 mm groove ring (diameter)", "island", [0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0], 5.6),
    ("G", "round hole (diameter)", "hole", [0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0], 3.6),
    ("H", "V groove, tip angle (degrees)", "wedge", [10, 15, 20, 30, 45, 60], 5.1),
    ("I", "0.8 mm groove, depth", "depth", [0.3, 0.4, 0.5, 0.7], 2.4),
    ("J", "sample text, 2.5 mm tall", "text", 2.5, None),
    ("K", "sample text, 3 mm tall", "text", 3.0, None),
    ("L", "sample text, 4 mm tall", "text", 4.0, None),
]


def _feature(kind: str, v: float, x: float):
    """One feature centred on (x, 0)."""
    if kind in ("groove_y", "depth"):
        return shp_box(x - v / 2, -LINE / 2, x + v / 2, LINE / 2)
    if kind == "groove_x":
        return shp_box(x - LINE / 2, -v / 2, x + LINE / 2, v / 2)
    if kind == "groove_d":
        return rotate(shp_box(x - LINE / 2, -v / 2, x + LINE / 2, v / 2), 45, origin=(x, 0))
    if kind == "rib":
        return shp_box(x - v / 2 - FRAME, -LINE / 2, x - v / 2, LINE / 2).union(
            shp_box(x + v / 2, -LINE / 2, x + v / 2 + FRAME, LINE / 2))
    if kind == "comb":
        return unary_union([shp_box(x + (k - 2.5) * v, -LINE / 2, x + (k - 1.5) * v, LINE / 2) for k in (0, 2, 4)])
    if kind == "island":
        return Point(x, 0).buffer(v / 2 + FRAME, quad_segs=32).difference(Point(x, 0).buffer(v / 2, quad_segs=32))
    if kind == "hole":
        return Point(x, 0).buffer(v / 2, quad_segs=32)
    if kind == "wedge":   # tip at the bottom; how far up the tip fills in shows where a sharp corner closes
        half = LINE * math.tan(math.radians(v) / 2)
        return Polygon([(x, -LINE / 2), (x + half, LINE / 2), (x - half, LINE / 2)])
    raise ValueError(kind)


def _text(s: str, font: str, height: float) -> list[np.ndarray]:
    """The string's outline from the font, scaled so its full height is `height`, lower left at the origin."""
    path = TextPath((0, 0), s, size=10.0, prop=FontProperties(fname=FONTS[font]))
    rings = [np.asarray(r) for r in path.to_polygons(closed_only=True) if len(r) > 2]
    pts = np.vstack(rings)
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    return [(r - lo) * height / (hi[1] - lo[1]) for r in rings]


def _to_cs(geom) -> mf.CrossSection:
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    rings = []
    for poly in polys:
        rings.append(np.asarray(poly.exterior.coords)[:-1])
        rings.extend(np.asarray(r.coords)[:-1] for r in poly.interiors)
    return mf.CrossSection(rings, mf.FillRule.EvenOdd)


def _row(kind: str, values, pitch) -> tuple[list, float, float]:
    """A row's cuts with its lower left at the origin, as (cross section, depth) pairs, and its width and height."""
    if kind == "text":
        rings, x = [], 0.0
        for s, font in SAMPLES:
            placed = _text(s, font, values)
            rings += [r + [x, 0] for r in placed]
            x += max(r[:, 0].max() for r in placed) + 1.5
        return [(mf.CrossSection(rings, mf.FillRule.EvenOdd), RECESS)], x - 1.5, values
    shapes = [_feature(kind, v, j * pitch) for j, v in enumerate(values)]
    x0, y0, x1, y1 = unary_union(shapes).bounds
    shapes = [translate(s, -x0, -y0) for s in shapes]
    depths = values if kind == "depth" else [RECESS] * len(shapes)
    return [(_to_cs(s), d) for s, d in zip(shapes, depths)], x1 - x0, y1 - y0


def tile(label: str = "") -> mf.Manifold:
    """The tile: one strip per row, as long as its row, stacked top to bottom with their left edges in line,
    and `label` raised on a thin strip at the bottom."""
    rows = [_row(kind, values, pitch) for _, _, kind, values, pitch in ROWS]
    body, cuts, y = [], [], 0.0
    for i, (row_cuts, w, h) in enumerate(rows):
        y -= h
        top = y + h + (EDGE if i == 0 else GAP / 2)
        body.append(shp_box(0, y - GAP / 2, w + 2 * EDGE, top))
        for cs, d in row_cuts:
            cuts.append(cs.translate([EDGE, y]).extrude(d + 1).translate([0, 0, THICK - d]))
        y -= GAP
    bottom = y + GAP / 2
    solid = _to_cs(unary_union(body)).extrude(THICK)
    if label:
        rings = _text(label, "label", LABEL_TEXT)
        wide = max(r[:, 0].max() for r in rings)
        strip = shp_box(0, bottom - LABEL_TEXT - 2 * 0.8, wide + 2 * EDGE, bottom + 0.01)
        solid = solid + _to_cs(strip).extrude(LABEL_STRIP)
        solid = solid + mf.CrossSection([r + [EDGE, strip.bounds[1] + 0.8] for r in rings], mf.FillRule.EvenOdd) \
            .extrude(LABEL_RAISE + 0.01).translate([0, 0, LABEL_STRIP - 0.01])
    out = solid - mf.Manifold.batch_boolean(cuts, mf.OpType.Add)
    if out.status() != mf.Error.NoError or out.volume() <= 0:
        raise ValueError("the tile did not build")
    return out
