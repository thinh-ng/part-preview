"""Engrave test tile: each row steps one property of engraved top-face detail from small to large, left to right,
so text and symbols in any script can be sized from what printed clean. See docs/engrave-test.md."""
from __future__ import annotations

import math

import manifold3d as mf
import numpy as np
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from shapely.affinity import rotate
from shapely.geometry import Point, Polygon, box as shp_box
from shapely.ops import unary_union

LAYER = 0.10                    # owner's 0.1 mm layers
RECESS = 7 * LAYER              # the coin holder's engraving depth
THICK = 1.4                     # owner: thin to save filament; deepest groove 0.7 mm (the holders' depth) on a 0.7 mm floor
PITCH = 6.0                     # column spacing, room for the largest feature
ROW = 6.5
LINE = 4.0                      # groove length
FRAME = 1.0                     # groove width round ribs and islands, wide enough to print clean
CORNER_CUT = 5.0                # chamfered corner top left: which way up the tile is
# owner: the label is not part of the test; small and raised, on a thin strip below the rows. Its top stays under
# the test face, so topmost-only ironing still irons the test face.
LABEL_TEXT = 2.2
LABEL_LINES = 1
LABEL_BOLD = 0.08               # per side: the font's ~0.3 mm strokes at this size grow to one line width
LABEL_BAND = LABEL_LINES * LABEL_TEXT * 1.6 + 2.0
STRIP = 0.8                     # strip thickness, 8 layers
RAISE = 0.4                     # text height on the strip
MARGIN = 9.0                    # left margin, holds the row marks

FONTS = {"latin": "C:/Windows/Fonts/segoeuib.ttf", "thai": "C:/Windows/Fonts/LeelaUIb.ttf",
         "chinese": "C:/Windows/Fonts/msyhbd.ttc", "japanese": "C:/Windows/Fonts/YuGothB.ttc"}
SAMPLES = [("Ag8@", "latin"), ("ไทย", "thai"), ("書鬱", "chinese"), ("あ€", "japanese")]   # open, looped, dense

ROWS = [
    ("A", "groove along Y", "groove_y", [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2]),
    ("B", "groove along X", "groove_x", [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2]),
    ("C", "groove at 45°", "groove_d", [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2]),
    ("D", "rib between two 1 mm grooves", "rib", [0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5]),
    ("E", "comb: 3 grooves and 2 ribs, all this wide", "comb", [0.4, 0.5, 0.6, 0.7, 0.8, 1.0]),
    ("F", "island in a 1 mm groove ring (diameter)", "island", [0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0, 2.5]),
    ("G", "round hole (diameter)", "hole", [0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0]),
    ("H", "V groove, tip angle (degrees)", "wedge", [10, 15, 20, 30, 45, 60]),
    ("I", "0.8 mm groove, depth", "depth", [0.3, 0.4, 0.5, 0.7]),
    ("J", "sample text, 2.5 mm tall", "text", 2.5),
    ("K", "sample text, 3 mm tall", "text", 3.0),
    ("L", "sample text, 4 mm tall", "text", 4.0),
]
SIZE = (62.0, 2 * 5.0 + len(ROWS) * ROW + LABEL_BAND)


def _row_y(i: int) -> float:
    return SIZE[1] / 2 - 5.0 - ROW / 2 - i * ROW


def _feature(kind: str, v: float, x: float, y: float):
    if kind == "groove_y":
        return shp_box(x - v / 2, y - LINE / 2, x + v / 2, y + LINE / 2)
    if kind == "groove_x":
        return shp_box(x - LINE / 2, y - v / 2, x + LINE / 2, y + v / 2)
    if kind == "groove_d":
        return rotate(shp_box(x - LINE / 2, y - v / 2, x + LINE / 2, y + v / 2), 45, origin=(x, y))
    if kind == "rib":
        return shp_box(x - v / 2 - FRAME, y - LINE / 2, x - v / 2, y + LINE / 2).union(
            shp_box(x + v / 2, y - LINE / 2, x + v / 2 + FRAME, y + LINE / 2))
    if kind == "comb":
        return unary_union([shp_box(x + (k - 2.5) * v, y - LINE / 2, x + (k - 1.5) * v, y + LINE / 2) for k in (0, 2, 4)])
    if kind == "island":
        return Point(x, y).buffer(v / 2 + FRAME, quad_segs=32).difference(Point(x, y).buffer(v / 2, quad_segs=32))
    if kind == "hole":
        return Point(x, y).buffer(v / 2, quad_segs=32)
    if kind == "wedge":   # tip at the bottom; how far up the tip fills in shows where a sharp corner closes
        half = LINE * math.tan(math.radians(v) / 2)
        return Polygon([(x, y - LINE / 2), (x + half, y + LINE / 2), (x - half, y + LINE / 2)])
    raise ValueError(kind)


def _marks(n: int, x: float, y: float):
    """Row number as n square pits, three to a line, in the left margin: the row reads without text."""
    pits = []
    for k in range(n):
        cx, cy = x + (k % 3 - 1) * 1.4, y + 2.1 - (k // 3) * 1.4
        pits.append(shp_box(cx - 0.5, cy - 0.5, cx + 0.5, cy + 0.5))
    return pits


def _text(s: str, font: str, height: float) -> list[np.ndarray]:
    """The string's outline from the font, scaled so its capital-and-ascender height is `height`."""
    path = TextPath((0, 0), s, size=10.0, prop=FontProperties(fname=FONTS[font]))
    rings = [np.asarray(r) for r in path.to_polygons(closed_only=True) if len(r) > 2]
    pts = np.vstack(rings)
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    scale = height / (hi[1] - lo[1])
    return [(r - lo) * scale for r in rings]


def _to_cs(geom) -> mf.CrossSection:
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    rings = []
    for poly in polys:
        rings.append(np.asarray(poly.exterior.coords)[:-1])
        rings.extend(np.asarray(r.coords)[:-1] for r in poly.interiors)
    return mf.CrossSection(rings, mf.FillRule.EvenOdd)


def tile(label: str = "") -> mf.Manifold:
    """The tile, with `label` (up to LABEL_LINES lines) raised on a thin strip below the rows."""
    w, h = SIZE
    outline = Polygon([(-w / 2 + CORNER_CUT, h / 2), (w / 2, h / 2), (w / 2, -h / 2), (-w / 2, -h / 2),
                       (-w / 2, h / 2 - CORNER_CUT)])
    x0 = -w / 2 + MARGIN + PITCH / 2
    flat, cuts = [], []
    for i, (_, _, kind, values) in enumerate(ROWS):
        y = _row_y(i)
        flat += _marks(i + 1, -w / 2 + 4.0, y)
        if kind == "depth":
            for j, d in enumerate(values):
                x = x0 + (j * 1.5 + 0.5) * PITCH
                cuts.append(_to_cs(shp_box(x - 0.4, y - LINE / 2, x + 0.4, y + LINE / 2)).extrude(d + 1)
                            .translate([0, 0, THICK - d]))
        elif kind == "text":
            x, gap = x0 - PITCH / 2, 2.0
            rings = []
            for s, font in SAMPLES:
                placed = _text(s, font, values)
                rings += [r + [x, y - values / 2] for r in placed]
                x += max(r[:, 0].max() for r in placed) + gap
            if x - gap > w / 2 - 1.5:
                raise ValueError(f"sample text {values} mm runs off the tile")
            cuts.append(mf.CrossSection(rings, mf.FillRule.EvenOdd).extrude(RECESS + 1).translate([0, 0, THICK - RECESS]))
        else:
            flat += [_feature(kind, v, x0 + j * PITCH, y) for j, v in enumerate(values)]
    cuts.append(_to_cs(unary_union(flat)).extrude(RECESS + 1).translate([0, 0, THICK - RECESS]))
    lines = label.split("\n") if label else []
    if len(lines) > LABEL_LINES:
        raise ValueError(f"the label has more than {LABEL_LINES} lines")
    raised = []
    for k, line in enumerate(lines):
        rings = _text(line, "latin", LABEL_TEXT)
        wide = max(r[:, 0].max() for r in rings)
        if wide > w - 6:
            raise ValueError(f"label line '{line}' is wider than the tile")
        y = -h / 2 + 1.0 + (LABEL_LINES - 1 - k) * LABEL_TEXT * 1.6
        raised.append(mf.CrossSection([r + [-wide / 2, y] for r in rings], mf.FillRule.EvenOdd)
                      .offset(LABEL_BOLD, mf.JoinType.Round, circular_segments=12).extrude(RAISE + 0.01).translate([0, 0, STRIP - 0.01]))
    split = -h / 2 + LABEL_BAND
    rows = _to_cs(outline.intersection(shp_box(-w, split, w, h))).extrude(THICK)
    strip = _to_cs(outline.intersection(shp_box(-w, -h, w, split + 0.01))).extrude(STRIP)
    out = mf.Manifold.batch_boolean([rows, strip, *raised], mf.OpType.Add) - mf.Manifold.batch_boolean(cuts, mf.OpType.Add)
    if out.status() != mf.Error.NoError or out.volume() <= 0:
        raise ValueError("the tile did not build")
    return out
