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
THICK = 1.0                     # owner: thin to save filament; 0.7 mm grooves (the holders' depth) on a 0.3 mm floor
LINE = 3.0                      # groove length
SHORT = 2.5                     # length of the grooves along X
STROKE = 0.8                    # groove width round ribs and islands: two line widths
GAP = 1.6                       # plastic between rows
FEATURE_GAP = 1.2               # plastic between neighbouring features: no rib under test is wider
SIDE_GAP = 2.0                  # between two rows sharing a line, wider than FEATURE_GAP so the two read apart
LINES = ["A", "BF", "CJ", "DEL", "GM", "HN", "IK", "OPQR", "STU"]   # rows side by side where two fit the width
EDGE = 1.5                      # plastic from a feature to the tile edge
# owner: the tile's area is filament and time; each row is a strip only as long as its own features, so the
# outline steps on the right
LABEL_TEXT = 1.8                # owner: the label is not part of the test; small, raised
LABEL_RAISE = 0.4
LABEL_STRIP = 0.4               # the label's strip is this thick, so the label's top stays under the test face

FONTS = {"latin": "C:/Windows/Fonts/segoeuib.ttf", "thai": "C:/Windows/Fonts/LeelaUIb.ttf",
         "chinese": "C:/Windows/Fonts/msyhbd.ttc", "japanese": "C:/Windows/Fonts/YuGothB.ttc",
         "label": "C:/Windows/Fonts/seguisb.ttf"}
SAMPLES = [("ệ8ü", "latin"), ("ไทย", "thai"), ("書鬱", "chinese"), ("あ", "japanese")]   # open, looped, dense

ROWS = [   # key, what, kind, values; keys in reading order, left to right and top to bottom
    ("A", "sample text, 5 mm tall", "text", 5.0),
    ("B", "sample text, 4 mm tall (the coin holders' labels)", "text", 4.0),
    ("C", "sample text, 3 mm tall", "text", 3.0),
    ("D", "groove along Y", "groove_y", [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2]),
    ("E", "0.8 mm grooves, the rib between them widening", "ribs", [0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2, 1.5]),
    ("F", "0.8 mm groove, depth", "depth", [0.3, 0.4, 0.5, 0.7]),
    ("G", "groove along X", "groove_x", [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2]),
    ("H", "groove at 45°", "groove_d", [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2]),
    ("I", "0.8 mm ring groove round an island (curve and counter)", "island", [0.4, 0.6, 0.8, 1.0, 1.5, 2.0]),
    ("J", "V groove, tip angle (degrees)", "wedge", [10, 15, 20, 30, 45]),
    ("K", "round hole (diameter)", "hole", [0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0]),
    ("L", "0.8 mm strokes meeting: T and X junctions", "junction", ["T", "X"]),
    ("M", "pair of 0.8 mm dots, gap between them (diacritics)", "dots", [0.3, 0.5, 0.8]),
    ("N", "thin ring groove round a 0.8 mm island, stroke width", "thin_ring", [0.4, 0.5, 0.6]),
    ("O", "curved stroke tapering to a point (brush sweep, 人 丿), start width", "sweep", [0.6, 0.8, 1.0]),
    ("P", "open 0.8 mm curve (C), inner radius", "arc", [0.3, 0.6, 1.0]),
    ("Q", "two 0.8 mm strokes meeting at an angle (Λ, V, 人 top): plastic wedge between", "acute", [15, 30, 45]),
    ("R", "accent mark over a 0.8 mm stroke (é, ü, Vietnamese ệ ữ), gap between", "accent", [0.3, 0.5, 0.8]),
    ("S", "square counter: 0.8 mm square groove round a square island (口 日), island side", "square", [0.4, 0.6, 0.8, 1.0, 1.5]),
    ("T", "short 0.8 mm stroke (丶, dash, comma), length", "short", [0.4, 0.6, 0.8, 1.2]),
    ("U", "0.8 mm groove beside an edge (a through slot), plastic between", "edge", [0.4, 0.6, 0.8, 1.2]),
]


def _feature(kind: str, v: float, x: float):
    """One feature centred on (x, 0)."""
    if kind in ("groove_y", "depth"):
        return shp_box(x - v / 2, -LINE / 2, x + v / 2, LINE / 2)
    if kind == "groove_x":   # shorter, so the row of side-by-side grooves stays short
        return shp_box(x - SHORT / 2, -v / 2, x + SHORT / 2, v / 2)
    if kind == "groove_d":
        return rotate(shp_box(x - LINE / 2, -v / 2, x + LINE / 2, v / 2), 45, origin=(x, 0))
    if kind == "island":
        return Point(x, 0).buffer(v / 2 + STROKE, quad_segs=32).difference(Point(x, 0).buffer(v / 2, quad_segs=32))
    if kind == "hole":
        return Point(x, 0).buffer(v / 2, quad_segs=32)
    if kind == "junction":
        arm = 2.4
        bar = shp_box(x - arm / 2, LINE / 2 - STROKE, x + arm / 2, LINE / 2) if v == "T" else \
            shp_box(x - arm / 2, -STROKE / 2, x + arm / 2, STROKE / 2)
        return bar.union(shp_box(x - STROKE / 2, -LINE / 2, x + STROKE / 2, LINE / 2 if v == "X" else LINE / 2 - STROKE))
    if kind == "dots":
        offset = (STROKE + v) / 2
        return unary_union([Point(x + s * offset, 0).buffer(STROKE / 2, quad_segs=24) for s in (-1, 1)])
    if kind == "sweep":   # a 丿-like stroke: curving down to the right, full width at the top, a point at the end
        t = np.linspace(0, 1, 40)[:, None]
        p0, p1, p2 = np.array([0.0, LINE / 2]), np.array([0.2, -0.6]), np.array([2.0, -LINE / 2])
        c = (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2
        d = np.gradient(c, axis=0)
        n = np.column_stack([-d[:, 1], d[:, 0]]) / np.linalg.norm(d, axis=1)[:, None]
        half = (v / 2) * (1 - t)
        return translate(Polygon(np.vstack([c + n * half, (c - n * half)[::-1]])), x, 0)
    if kind == "arc":   # a C: ring with its right quarter open
        outer = v + STROKE
        ring = Point(x, 0).buffer(outer, quad_segs=32).difference(Point(x, 0).buffer(v, quad_segs=32))
        return ring.difference(Polygon([(x, 0), (x + 2 * outer, outer * 1.2), (x + 2 * outer, -outer * 1.2)]))
    if kind == "acute":   # two strokes from one top point, `v` degrees apart
        legs = [rotate(shp_box(x - STROKE / 2, LINE / 2 - LINE, x + STROKE / 2, LINE / 2), side * v / 2,
                       origin=(x, LINE / 2 - STROKE / 2)) for side in (-1, 1)]
        return unary_union(legs)
    if kind == "accent":   # a letter's 0.8 mm stem with a short 0.6 mm slanted mark `v` above it
        stem = shp_box(x - STROKE / 2, -LINE / 2, x + STROKE / 2, LINE / 2 - 1.2 - v)
        mark = rotate(shp_box(x - 0.6, -0.3, x + 0.6, 0.3), 30, origin=(x, 0))
        mark = translate(mark, 0, (LINE / 2 - 1.2) - mark.bounds[1])
        return stem.union(mark)
    if kind == "square":
        half = v / 2 + STROKE
        return shp_box(x - half, -half, x + half, half).difference(shp_box(x - v / 2, -v / 2, x + v / 2, v / 2))
    if kind == "short":
        return shp_box(x - STROKE / 2, -v / 2, x + STROKE / 2, v / 2)
    if kind == "thin_ring":
        return Point(x, 0).buffer(0.4 + v, quad_segs=32).difference(Point(x, 0).buffer(0.4, quad_segs=32))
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


def _row(kind: str, values) -> tuple[list, float, float]:
    """A row's cuts with its lower left at the origin, as (cross section, depth) pairs, and its width and height."""
    if kind == "text":
        rings, x = [], 0.0
        for s, font in SAMPLES:
            placed = _text(s, font, values)
            rings += [r + [x, 0] for r in placed]
            x += max(r[:, 0].max() for r in placed) + 1.5
        return [(mf.CrossSection(rings, mf.FillRule.EvenOdd), RECESS)], x - 1.5, values
    if kind == "edge":   # each groove with a through slot `v` to its right: an edge, as a cradle wall beside a label
        cuts, x = [], 0.0
        for v in values:
            cuts += [(shp_box(x, -LINE / 2, x + STROKE, LINE / 2), RECESS),
                     (shp_box(x + STROKE + v, -LINE / 2, x + STROKE + v + 1.0, LINE / 2), THICK + 1)]
            x += STROKE + v + 1.0 + FEATURE_GAP
        x0, y0, x1, y1 = unary_union([c for c, _ in cuts]).bounds
        return [(_to_cs(translate(c, -x0, -y0)), d) for c, d in cuts], x1 - x0, y1 - y0
    if kind == "ribs":   # one groove more than ribs, each rib the next value wide
        xs = np.concatenate([[0.0], np.cumsum([STROKE + v for v in values])])
        shapes = [shp_box(x, -LINE / 2, x + STROKE, LINE / 2) for x in xs]
    else:   # each feature FEATURE_GAP clear of the one before it
        shapes, right = [], None
        for v in values:
            f = _feature(kind, v, 0.0)
            shift = 0.0 if right is None else right + FEATURE_GAP - f.bounds[0]
            f = translate(f, shift, 0)
            shapes.append(f)
            right = f.bounds[2]
    x0, y0, x1, y1 = unary_union(shapes).bounds
    shapes = [translate(s, -x0, -y0) for s in shapes]
    depths = values if kind == "depth" else [RECESS] * len(shapes)
    return [(_to_cs(s), d) for s, d in zip(shapes, depths)], x1 - x0, y1 - y0


def tile(label: str = "") -> mf.Manifold:
    """A rectangular tile: the rows in LINES, top to bottom, and `label` raised on a thin strip at the bottom."""
    built = {key: _row(kind, values) for key, _, kind, values in ROWS}
    lines = [[built[k] for k in line] for line in LINES]
    widths = [sum(w for _, w, _ in line) + SIDE_GAP * (len(line) - 1) for line in lines]
    width = max(widths) + 2 * EDGE
    label_lines = label.split("\n") if label else []
    label_h = len(label_lines) * LABEL_TEXT * 1.4 + 1.0 if label else 0.0
    height = sum(max(h for _, _, h in line) for line in lines) + GAP * (len(lines) - 1) + 2 * EDGE + label_h
    cuts, y = [], height - EDGE
    for line in lines:
        tall = max(h for _, _, h in line)
        y -= tall
        x = EDGE
        for row_cuts, w, h in line:
            for cs, d in row_cuts:
                cuts.append(cs.translate([x, y + (tall - h) / 2]).extrude(d + 1).translate([0, 0, THICK - d]))
            x += w + SIDE_GAP
        y -= GAP
    body = shp_box(0, label_h, width, height)
    solid = _to_cs(body).extrude(THICK)
    if label:
        solid = solid + _to_cs(shp_box(0, 0, width, label_h + 0.01)).extrude(LABEL_STRIP)
    for k, line in enumerate(label_lines):
        rings = _text(line, "label", LABEL_TEXT)
        wide = max(r[:, 0].max() for r in rings)
        if wide > width - 2 * EDGE:
            raise ValueError(f"label line '{line}' is wider than the tile")
        y0 = 0.5 + (len(label_lines) - 1 - k) * LABEL_TEXT * 1.4
        solid = solid + mf.CrossSection([r + [(width - wide) / 2, y0] for r in rings], mf.FillRule.EvenOdd) \
            .extrude(LABEL_RAISE + 0.01).translate([0, 0, LABEL_STRIP - 0.01])
    out = solid - mf.Manifold.batch_boolean(cuts, mf.OpType.Add)
    if out.status() != mf.Error.NoError or out.volume() <= 0:
        raise ValueError("the tile did not build")
    return out
