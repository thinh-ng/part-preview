"""Pocket coin holder: four snap-in cradles, two on each long side, one PETG piece.

Each cradle is a U: a half circle at the back and straight walls out to the edge. A coin slides in between the
walls; a rounded bump at the end of each wall narrows the mouth, so the two walls (freed by slits) spread to let the
coin pass, then the bumps close behind it and press it into the U. Lips above and below keep the stack in.
Every label and motif is cut into the faces; nothing stands proud."""

from __future__ import annotations

import json
import math
import pathlib

import manifold3d as mf
import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box as shp_box
from shapely.ops import unary_union

from coin_countries import COUNTRIES, label

NAME = "Coin holder"
COUNTRY = list(COUNTRIES)
FRONT = ["None", "Animal", "Landmark", "Currency sign"]
BACK = ["None", "Name + native name", "Name", "Animal", "Landmark", "Currency sign", "Native name, large"]
GRIP = ["Whole wall flexes", "Spring finger"]
SHOW = ["Holder with coins", "Holder only", "Holder, back face up", "Test cradle (largest coin)", "Test pieces"]
PARAMS = [
    dict(key="country", label="Country", min=0, max=len(COUNTRY) - 1, step=1, default=0, options=COUNTRY),
    dict(key="overlap", label="Snap overlap per side (mm)", min=0.5, max=3.0, step=0.1, default=1.0),
    dict(key="rim", label="Rim over the coin faces (mm)", min=0.8, max=4.0, step=0.1, default=3.0),
    dict(key="preload", label="Bump press on a seated coin (mm)", min=0, max=0.6, step=0.05, default=0.2),
    dict(key="grip", label="What flexes", min=0, max=len(GRIP) - 1, step=1, default=0, options=GRIP),
    dict(key="arm", label="Wall thickness (mm)", min=0.84, max=2.52, step=0.42, default=0.84),
    dict(key="arm_len", label="Flexing wall length, bump to root (mm)", min=10, max=30, step=0.5, default=30.0),
    dict(key="weight", label="Back text boldness (mm added per side)", min=0, max=0.35, step=0.05, default=0.2),
    dict(key="front", label="Front motif (centre)", min=0, max=len(FRONT) - 1, step=1, default=1, options=FRONT),
    dict(key="back", label="Back motif", min=0, max=len(BACK) - 1, step=1, default=6, options=BACK),
    dict(key="show", label="Show", min=0, max=len(SHOW) - 1, step=1, default=1, options=SHOW),
]

# --- fixed values (mm); every value names its source ---
# coins, their sources and their layout: coin_countries.py
LAYER = 0.10                    # owner: 0.1 mm layers for a fine finish
LINE = 0.42                     # /printer process line_width
LOOSE_FIT = 0.30                # tolerances.json loose_fit (measured: false): coin free in its cavity
HOLE_SHRINK = 0.15              # tolerances.json hole_shrink (measured: false)
RADIAL_CLEAR = LOOSE_FIT + HOLE_SHRINK / 2
STACK_CLEAR = 0.40              # design choice: stack height margin over the owner's stack measurement
LIP_BOTTOM = 12 * LAYER         # design choice: 1.2 mm floor ring under the stack
RIM_OVERHANG = 70.0             # owner's overhang test: clean up to 70° from vertical, no support
RIM_FILLET = 1.0                # owner: the top of the rim's sloped underside looked sharp; blend it in
TOP_SKIN = 14 * LAYER           # owner: rounder rim edge; rounded 1.4 mm down to where the slope starts
SLIT_MIN = 1.0                  # design choice: slit behind each arm, and 0.4 mm wider than the overlap
RIM_CORNER = 1.5                # owner: the rim corners beside the bumps looked sharp in the slicer
TIP_ROUND = 1.0                 # owner: the arm tips at the mouth were sharp; round them
BUMP_R = 2.0                    # design choice: radius of the bump at each wall end (owner's Japanese holder)
FINGER_LEN = 12.0               # design choice: flexing length, bump to root, when the rim no longer rides on it
FINGER_GAP = 3 * LAYER          # design choice: air between the spring finger and the top rim bridged over it
CUT_ROUND = 0.4                 # design choice: rounding where the rim cut meets a face; under half the 0.84 wall
BACK_WEB = 5.0                  # design choice: plastic kept between the two slit ends at the back of a cradle
BUMP_EDGE = 0.4                 # design choice: plastic between the bump and the outside edge
TAB = 5.0                       # design choice: solid edge between neighbouring cradles
END = 6.0                       # design choice: solid end beyond the outer slits
CORNER = 8.0                    # /fdm-design owner preference: outside corners 8 mm
TOP_ROUND = 1.2                 # design choice: rounded top edge, comfortable in a pocket
BED_CHAMFER = 0.6               # /fdm-design: 45° chamfer on bed edges instead of a fillet
RECESS = 7 * LAYER              # /fdm-design text: 0.6 mm or deeper, on layer lines
BACK_MIN_H = 8.5                # owner: the back ประเทศไทย printed clear at 9.1 mm tall, blurry at 4.4
LABEL_H = 4.0                   # /fdm-design text: 4 mm or taller
MOTIF_MARGIN = 1.2              # design choice: plain surface kept around cavities, slits and edges
STRAIN_TARGET = 2.5             # design target (%) for the hand formula; FEA put the real strain at ~0.7x it,
                                # PETG Basic breaks at 9.5 % (strength-check materials.json petg_basic)
_GLYPHS = json.loads(pathlib.Path(__file__).with_name("coin_glyphs.json").read_text(encoding="utf-8"))
SEG = 64                        # 0.02 mm chord error on the largest coin, well under a 0.42 mm line
GRANITE = (0.58, 0.58, 0.60)


def _checked(solid: mf.Manifold) -> mf.Manifold:
    if solid.status() != mf.Error.NoError or solid.volume() <= 0:
        raise ValueError("geometry failed to build; change a slider")
    return solid


def _on_layer(z: float) -> float:
    return math.ceil(z / LAYER - 1e-9) * LAYER


# ---------- cradle layout ----------

def country(p: dict) -> dict:
    return COUNTRIES[COUNTRY[int(p["country"])]]


def cradles(p: dict, extra: float = 0.0) -> tuple[list[dict], dict]:
    """Every cradle with its 2D centre, radii, bump position and heights, plus the overall plate size."""
    land = country(p)
    COINS, TOP_SIDE, BOTTOM_SIDE = land["coins"], land["top"], land["bottom"]
    y_ov, pre, t_arm, arm_len = float(p["overlap"]), float(p["preload"]), float(p["arm"]), float(p["arm_len"])
    if pre >= y_ov:
        raise ValueError("the bump press must be smaller than the snap overlap")
    slit = max(SLIT_MIN, y_ov + 0.4)
    grip = int(p.get("grip", 0))
    rim = float(p["rim"])                     # owner: wide rim over the coin faces, like the Japanese holder
    count = {k: int(p.get("test_n", c["n"])) for k, c in COINS.items()}   # test pieces hold fewer coins
    stack = {k: count[k] * c["t"] for k, c in COINS.items()}
    slot = _on_layer(max(stack.values()) + STACK_CLEAR)
    slope_h = _on_layer((RADIAL_CLEAR + rim) / math.tan(math.radians(RIM_OVERHANG)))   # top rim underside
    out = {}
    for k, c in COINS.items():
        r = c["d"] / 2
        rc = r + RADIAL_CLEAR
        ri = rc + t_arm
        ro = ri + slit
        mid = (ri + ro) / 2
        max_sweep = math.pi / 2 - (BACK_WEB + slit) / 2 / mid   # the two slits stop BACK_WEB apart at the back
        raise_floor = math.floor((slot - stack[k] - STACK_CLEAR) / LAYER + 1e-9) * LAYER
        ov = y_ov
        while True:   # smaller coins have less room for the wall; their grip drops until the wall bends safely
            bx = r - ov + BUMP_R                                  # bump centre, across the mouth
            # bump centre towards the edge: presses `pre` into a coin sitting back in the U by its clearance
            by = math.sqrt((r + BUMP_R - pre) ** 2 - bx ** 2) - RADIAL_CLEAR
            e = by + BUMP_R + BUMP_EDGE                           # cradle centre inside the edge
            lever = min(arm_len if grip == 0 else FINGER_LEN, by + mid * max_sweep)
            cradle = dict(key=k, label=label(land, k), colour=c["colour"], r=r, rc=rc, rl=r - rim, e=e, ri=ri,
                          ro=ro, mouth=r - ov, bx=bx, by=by, xs=ro, depth=e + rc, raise_floor=raise_floor,
                          stack=stack[k], n=count[k], t=c["t"], arm_len=lever, t_arm=t_arm, slit=slit,
                          overlap=ov, stack_slot=slot, slope_h=slope_h, grip=grip)
            if _arm_strain(cradle) <= STRAIN_TARGET or ov - 0.1 <= pre:
                break
            ov = round(ov - 0.1, 2)
        out[k] = cradle
    pitch = max(out[a]["xs"] + out[b]["xs"] + TAB for a, b in (TOP_SIDE, BOTTOM_SIDE))
    spine = 2 * LABEL_H + 3 * MOTIF_MARGIN + extra     # two label lines between facing cavities
    width = max(out[a]["depth"] + out[b]["depth"] for a, b in zip(TOP_SIDE, BOTTOM_SIDE)) + spine
    length = pitch + 2 * max(out[k]["xs"] for k in (TOP_SIDE[0], BOTTOM_SIDE[0], TOP_SIDE[1], BOTTOM_SIDE[1])) + 2 * END
    thick = _on_layer(LIP_BOTTOM + slot + slope_h + TOP_SKIN)
    for side, keys, sign in (("top", TOP_SIDE, 1), ("bottom", BOTTOM_SIDE, -1)):
        for i, k in enumerate(keys):
            c = out[k]
            c.update(side=side, sign=sign, x=(i - 0.5) * pitch, y=sign * (width / 2 - c["e"]))
    return [out[k] for k in TOP_SIDE + BOTTOM_SIDE], dict(
        length=length, width=width, thick=thick, slot=slot, pitch=pitch, slope_h=slope_h)


def _placed(c: dict, geom):
    """A shape drawn with the cradle centre at the origin and the mouth towards +y, moved onto the plate."""
    return affinity.translate(affinity.scale(geom, 1, c["sign"], origin=(0, 0)), c["x"], c["y"])


def _placed_solid(c: dict, solid: mf.Manifold) -> mf.Manifold:
    if c["sign"] < 0:
        solid = solid.mirror([0, 1, 0])
    return solid.translate([c["x"], c["y"], 0])


def _u_2d(half: float, reach: float):
    """U opening: a circle of radius `half` and a straight channel of the same width out past the edge."""
    return Point(0, 0).buffer(half, quad_segs=16).union(shp_box(-half, 0, half, reach))


def _slit_path(c: dict, hand: int) -> LineString:
    """Centre line of the slit behind one wall: straight from the edge, then round the back of the U."""
    mid = (c["ri"] + c["ro"]) / 2
    length = c["arm_len"] + c["e"] - c["by"]           # from the edge; the wall flexes from the bump to the root
    pts = [(hand * mid, c["e"] + 1)]
    if length <= c["e"]:
        pts.append((hand * mid, c["e"] - length))
    else:
        sweep = (length - c["e"]) / mid
        pts += [(hand * mid * math.cos(a), -mid * math.sin(a)) for a in np.linspace(0, sweep, 30)]
    return LineString(pts)


def _slit_2d(c: dict) -> Polygon:
    """Slit behind each wall, ending in a round cap."""
    return _placed(c, unary_union([_slit_path(c, hand).buffer(c["slit"] / 2, cap_style="round", quad_segs=12)
                                   for hand in (1, -1)]))


def _beside_wall(c: dict):
    """Band along each flexing wall, from inside the rim edge out past the slit, local to the cradle."""
    mid = (c["ri"] + c["ro"]) / 2
    return unary_union([_slit_path(c, hand).buffer(mid - c["rl"] + 0.5, cap_style="flat") for hand in (1, -1)])


def _rim_cut(c: dict, size: dict) -> list[mf.Manifold]:
    """Frees the spring finger from the rim: the bottom rim beside it goes, and an air gap separates it from the top
    rim, which bridges the slit."""
    floor, top = LIP_BOTTOM + c["raise_floor"], LIP_BOTTOM + size["slot"]
    hole = _u_2d(c["rl"], c["e"] + 1)
    bumps = unary_union([Point(hand * c["bx"], c["by"]).buffer(BUMP_R, quad_segs=8) for hand in (1, -1)])
    band = _beside_wall(c)
    # remaining rim corners at the root of the wall are rounded by closing the opening
    free = hole.union(band.intersection(_u_2d(c["rc"], c["e"] + 1))).buffer(RIM_CORNER, quad_segs=12).buffer(
        -RIM_CORNER, quad_segs=12).intersection(_u_2d(c["rc"], c["e"] + 1)).difference(bumps)
    free = _to_cs(_placed(c, free))

    def bed_cut(z1: float) -> mf.Manifold:
        """Extrusion up to z1, widened by CUT_ROUND at the bed into a 45° chamfer."""
        cuts = sorted({round(z, 6) for z in [CUT_ROUND * k / 4 for k in range(5)] + [z1] if z <= z1})
        slabs = [free.offset(CUT_ROUND - (a + b) / 2, mf.JoinType.Round, circular_segments=32).extrude(b - a)
                 .translate([0, 0, a]) if (a + b) / 2 < CUT_ROUND else free.extrude(b - a).translate([0, 0, a])
                 for a, b in zip(cuts, cuts[1:])]
        slabs.append(free.offset(CUT_ROUND, mf.JoinType.Round, circular_segments=32).extrude(1).translate([0, 0, -1]))
        return mf.Manifold.batch_boolean(slabs, mf.OpType.Add)

    gap = _placed(c, band.intersection(_u_2d(c["ro"], c["e"] + 1)).union(bumps))
    return [bed_cut(floor),
            _to_cs(gap).extrude(FINGER_GAP).translate([0, 0, top])]


def _arm_strain(c: dict) -> float:
    """Root strain (%) of one wall bent in the layer plane by the bump; the lips ride on the wall and stiffen it."""
    hb = LIP_BOTTOM + c["raise_floor"]
    if c["grip"]:   # the rim is cut free of the wall; the wall alone bends
        return 3 * c["overlap"] * (c["ri"] - c["rc"]) / 2 / c["arm_len"] ** 2 * 100
    rows = [  # (inner edge, outer edge, height) across the wall, measured from the cradle centre
        (c["rc"], c["ri"], c["stack_slot"] - c["raise_floor"]),
        (c["rl"], c["ri"], hb),
        ((c["rc"] + c["rl"]) / 2, c["ri"], c["slope_h"]),
        (c["rl"], c["ri"], TOP_SKIN),
    ]
    area = sum((b - a) * h for a, b, h in rows)
    na = sum((b - a) * h * (a + b) / 2 for a, b, h in rows) / area
    fibre = max(na - c["rl"], c["ri"] - na)
    return 3 * c["overlap"] * fibre / c["arm_len"] ** 2 * 100


# ---------- 2D helpers ----------

def _to_cs(geom) -> mf.CrossSection:
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    rings = []
    for poly in polys:
        rings.append(np.asarray(poly.exterior.coords)[:-1])
        rings.extend(np.asarray(r.coords)[:-1] for r in poly.interiors)
    return mf.CrossSection(rings, mf.FillRule.EvenOdd)


def _rounded_rect(length: float, width: float, radius: float):
    return shp_box(-length / 2 + radius, -width / 2 + radius, length / 2 - radius, width / 2 - radius).buffer(
        radius, quad_segs=24)


def _text_rings(text: str, size: float) -> list[np.ndarray]:
    if text not in _GLYPHS["glyphs"]:
        raise ValueError(f"no outline for '{text}'; add it to coin_countries.py and run bake_coin_glyphs.py")
    return [np.asarray(r) * size / _GLYPHS["size"] for r in _GLYPHS["glyphs"][text]]


class Mark:
    """A 2D design held as even-odd rings (glyphs) or a shapely shape, with its outline for fitting."""

    def __init__(self, rings=None, shape=None):
        if shape is not None:
            polys = [shape] if shape.geom_type == "Polygon" else list(shape.geoms)
            rings = []
            for poly in polys:
                rings.append(np.asarray(poly.exterior.coords)[:-1])
                rings.extend(np.asarray(r.coords)[:-1] for r in poly.interiors)
        pts = np.vstack(rings)
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        centre = (lo + hi) / 2
        self.rings = [r - centre for r in rings]
        self.size = hi - lo

    def placed(self, scale: float, x: float, y: float, mirror_y: bool = False) -> list[np.ndarray]:
        flip = np.array([1.0, -1.0 if mirror_y else 1.0])
        return [r * scale * flip + [x, y] for r in self.rings]

    def hull(self, scale: float, x: float, y: float):
        return Polygon(np.vstack(self.placed(scale, x, y))).convex_hull


def _stack_text(lines: list[tuple[str, float]], gap: float) -> Mark:
    rings, y = [], 0.0
    blocks = [Mark(_text_rings(s, size)) for s, size in lines]
    total = sum(b.size[1] for b in blocks) + gap * (len(blocks) - 1)
    y = total / 2
    for b in blocks:
        y -= b.size[1] / 2
        rings += [r + [0, y] for r in b.rings]
        y -= b.size[1] / 2 + gap
    return Mark(rings)


def _elephant() -> Mark:
    """Side view facing left with the trunk raised (the Thai lucky pose); ear and eye stay at surface level."""
    body = affinity.scale(Point(11.5, 7.6).buffer(1, quad_segs=32), 6.6, 4.6)
    head = Point(4.8, 9.0).buffer(3.4, quad_segs=32)
    trunk = LineString([(2.2, 7.6), (1.0, 8.6), (0.5, 10.4), (0.9, 12.2), (2.0, 13.0)]).buffer(
        0.85, cap_style="round", quad_segs=12)
    legs = [shp_box(x, 0.4, x + 2.4, 6.0).buffer(0.35, quad_segs=6) for x in (5.4, 8.6, 13.4, 16.0)]
    tail = LineString([(17.9, 8.6), (19.0, 6.2), (19.2, 4.6)]).buffer(0.5, cap_style="round", quad_segs=8)
    silhouette = unary_union([body, head, trunk, *legs, tail])
    arc = np.radians(np.linspace(115, -115, 40))       # back edge of the ear, open towards the head
    ear_line = LineString(np.column_stack([7.0 + 2.0 * np.cos(arc), 8.9 + 2.7 * np.sin(arc)])).buffer(
        0.45, cap_style="round", quad_segs=8)
    tusk = LineString([(3.4, 6.6), (2.2, 5.6)]).buffer(0.45, cap_style="round", quad_segs=8)
    eye = Point(4.0, 10.2).buffer(0.55, quad_segs=12)
    return Mark(shape=silhouette.difference(ear_line).difference(eye).union(tusk))


def _temple() -> Mark:
    """Front of a Thai temple hall: three tiered gables with upswept finials, columns and a base, 20 x 16 units."""
    parts = []
    for half_w, base_y, apex_y, thick in ((9.6, 6.2, 12.0, 1.3), (7.0, 8.4, 14.2, 1.2), (4.4, 10.6, 16.0, 1.1)):
        outer = Polygon([(-half_w, base_y), (0, apex_y), (half_w, base_y)])
        inner = Polygon([(-half_w + 2.6 * thick, base_y), (0, apex_y - 1.9 * thick), (half_w - 2.6 * thick, base_y)])
        parts.append(outer.difference(inner))
        for hand in (1, -1):   # upswept eave tip
            parts.append(LineString([(hand * (half_w - 0.6), base_y + 0.2), (hand * (half_w + 0.5), base_y + 1.2)])
                         .buffer(0.45, cap_style="round", quad_segs=6))
    parts.append(LineString([(0, 15.4), (0.2, 17.0), (1.1, 17.6)]).buffer(0.45, cap_style="round", quad_segs=6))
    parts.append(shp_box(-9.2, 5.2, 9.2, 6.4))                        # eave beam
    parts += [shp_box(x - 0.55, 1.4, x + 0.55, 5.2) for x in (-7.5, -4.5, -1.5, 1.5, 4.5, 7.5)]
    parts.append(shp_box(-10.0, 0.0, 10.0, 1.4))                      # base
    return Mark(shape=unary_union(parts))


DRAWINGS = {"Elephant": _elephant, "Temple roof": _temple}


def _motif(land: dict, choice: str) -> tuple[str, Mark] | None:
    """The country's design behind a generic choice, with the name shown in the stats."""
    if choice == "Animal":
        return land["animal"], DRAWINGS[land["animal"]]()
    if choice == "Landmark":
        return land["landmark"], DRAWINGS[land["landmark"]]()
    if choice == "Currency sign":
        return land["sign"], Mark(_text_rings(land["sign"], 10))
    if choice == "Name":
        return land["name"], _stack_text([(land["name"], 5.2)], 0)
    if choice == "Native name, large":
        return land["native"], _stack_text([(land["native"], 9.0)], 0)
    if choice == "Name + native name":
        return f"{land['name']} + {land['native']}", _stack_text([(land["name"], 4.4), (land["native"], 4.4)], 1.2)
    return None


# ---------- solids ----------

def _round_tips(plan, radius: float):
    return plan.buffer(-radius, quad_segs=12).buffer(radius, quad_segs=12)


def _tip_relief(c: dict, size: dict, bumps) -> mf.Manifold:
    """Rounds the wall ends, bumps and slit openings at the mouth over the coin height; _body rounds the rims."""
    face = _rounded_rect(size["length"], size["width"], CORNER).difference(_slit_2d(c))
    floor, top = LIP_BOTTOM + c["raise_floor"], LIP_BOTTOM + size["slot"]
    plan = face.difference(_placed(c, _u_2d(c["rc"], c["e"] + 1))).union(bumps)
    # only the last 2 mm at the edge, where the bump makes the wall thick; deeper in, the opening would erase it
    near_edge = _placed(c, shp_box(-c["ro"] - 3, c["e"] - 2.0, c["ro"] + 3, c["e"] + 1))
    relief = plan.difference(_round_tips(plan, TIP_ROUND)).intersection(near_edge)
    return _to_cs(relief).extrude(top - floor).translate([0, 0, floor])


def _body(cs: list[dict], size: dict) -> mf.Manifold:
    """Plate with a 45° bed chamfer and its outer top edge rounded TOP_ROUND. Round the U openings, the bottom
    rim edge is chamfered then rounded across its LIP_BOTTOM and the top rim's edge is rounded across its TOP_SKIN."""
    t = size["thick"]
    face = _to_cs(_rounded_rect(size["length"], size["width"], CORNER))
    holes = _to_cs(unary_union([_placed(c, _u_2d(c["rl"], c["e"] + 1)) for c in cs]))
    slit_top = {c["key"]: LIP_BOTTOM + size["slot"] + FINGER_GAP if c["grip"] else t for c in cs}
    slits = {z: _to_cs(unary_union([_slit_2d(c) for c in cs if slit_top[c["key"]] >= z])) for z in set(slit_top.values())}

    def mouths(margin: float) -> mf.CrossSection:
        return _to_cs(unary_union([_placed(c, shp_box(-c["ro"] - 4 - margin, c["e"] - 6 - margin, c["ro"] + 4 + margin,
                                                      c["e"] + 1)) for c in cs]))
    near, around = mouths(0.0), mouths(3 * RIM_CORNER)   # opening only near the mouths; 10x faster than plate-wide
    slits = {z: cut ^ around for z, cut in slits.items()}   # the full slits are cut later; here only their mouths

    def plan(d_face: float, d_hole: float, z: float) -> mf.CrossSection:
        """The rim corners at the mouth, beside the bumps and slits, are rounded RIM_CORNER in plan at every
        height, so they follow the top round and the bed chamfer instead of ending in a cut edge."""
        f = face.offset(-d_face, mf.JoinType.Round, circular_segments=32) if d_face > 1e-6 else face
        h = holes.offset(d_hole, mf.JoinType.Round, circular_segments=32) if d_hole > 1e-6 else holes
        out = f - h
        for top, cut in slits.items():
            if z < top:
                out -= cut
        opened = (out ^ around).offset(-RIM_CORNER, mf.JoinType.Round, circular_segments=32).offset(
            RIM_CORNER, mf.JoinType.Round, circular_segments=32)
        return (out - near) + (opened ^ near)

    def nose(z: float) -> float:
        """Bottom rim edge: 45° from the bed (a round there prints ragged), then a quarter round to LIP_BOTTOM."""
        r = LIP_BOTTOM / 2
        if z < r:
            return r - z
        dz = z - r
        return r - math.sqrt(max(r * r - dz * dz, 0.0)) if dz < r else 0.0

    def d_face(z: float) -> float:
        if z < BED_CHAMFER:
            return BED_CHAMFER - z
        dz = z - (t - TOP_ROUND)
        return TOP_ROUND - math.sqrt(max(TOP_ROUND ** 2 - dz * dz, 0.0)) if dz > 0 else 0.0

    # Top rim edge: a fillet tangent to the sloped underside and to the vertical edge, then a round to the top face.
    tilt = math.radians(90 - RIM_OVERHANG)                     # slope angle from horizontal
    z_slope = t - TOP_SKIN                                     # where the underside meets the rim edge
    z_tan = z_slope + RIM_FILLET * (1 / math.cos(tilt) - math.tan(tilt))   # fillet meets the vertical edge
    z_low = z_tan - RIM_FILLET * math.cos(tilt)                # fillet meets the slope
    r_top = t - z_tan

    def d_hole(z: float) -> float:
        if z_low < z <= z_tan:
            top = RIM_FILLET - math.sqrt(max(RIM_FILLET ** 2 - (z_tan - z) ** 2, 0.0))
        elif z > z_tan:
            top = r_top - math.sqrt(max(r_top ** 2 - (z - z_tan) ** 2, 0.0))
        else:
            top = 0.0
        return nose(z) + top

    steps = 8
    cuts = {0.0, t, BED_CHAMFER}
    cuts |= {BED_CHAMFER * k / 6 for k in range(6)}
    cuts |= {t - TOP_ROUND + TOP_ROUND * math.sin(math.pi / 2 * k / steps) for k in range(steps)}
    cuts |= {LIP_BOTTOM / 2 - LIP_BOTTOM / 2 * math.cos(math.pi * k / steps) for k in range(steps + 1)}
    cuts |= {z_tan + r_top * math.sin(math.pi / 2 * k / steps) for k in range(steps + 1)}
    cuts |= {z_low + (z_tan - z_low) * k / steps for k in range(steps + 1)}
    cuts = sorted({round(z, 6) for z in cuts if 0 <= z <= t})   # near-equal cuts would leave hairline gaps
    cuts = sorted(set(cuts) | {round(z, 6) for z in slit_top.values() if 0 < z < t})
    slabs = [plan(d_face((a + b) / 2), d_hole((a + b) / 2), (a + b) / 2).extrude(b - a).translate([0, 0, a])
             for a, b in zip(cuts, cuts[1:]) if b - a > 1e-4]
    return _checked(mf.Manifold.batch_boolean(slabs, mf.OpType.Add))


def _cavity(c: dict, size: dict) -> mf.Manifold:
    floor = LIP_BOTTOM + c["raise_floor"]
    top = LIP_BOTTOM + size["slot"]
    rc, rl, reach = c["rc"], c["rl"], c["e"] + 1
    coin = (mf.Manifold.cylinder(top - floor, rc, rc, SEG)
            + mf.Manifold.cube([2 * rc, reach, top - floor]).translate([-rc, 0, 0])).translate([0, 0, floor])
    sh = size["slope_h"]
    slope = mf.Manifold.cylinder(sh, rc, rl, SEG) + mf.Manifold.hull_points(np.array(
        [(x, y, 0.0) for x in (-rc, rc) for y in (0, reach)] + [(x, y, sh) for x in (-rl, rl) for y in (0, reach)]))
    lip = (mf.Manifold.cylinder(size["thick"] + 2, rl, rl, SEG)
           + mf.Manifold.cube([2 * rl, reach, size["thick"] + 2]).translate([-rl, 0, 0])).translate([0, 0, -1])
    return _placed_solid(c, coin + slope.translate([0, 0, top]) + lip)


def _bumps_2d(c: dict):
    return _placed(c, unary_union([Point(hand * c["bx"], c["by"]).buffer(BUMP_R, quad_segs=8)   # 32 sides, as the 3D bump
                                   for hand in (1, -1)]))


def _bumps(c: dict, size: dict) -> mf.Manifold:
    """The two bumps at the wall ends, over the coin height; the underside is a 45° cone where it overhangs the
    lip opening below."""
    floor, top = LIP_BOTTOM + c["raise_floor"], LIP_BOTTOM + size["slot"]
    over = max(0.0, c["rl"] - (c["bx"] - BUMP_R))      # how far the bump reaches past the lip edge below
    cone_h = min(_on_layer(over), BUMP_R - LAYER)       # a taller cone would need a negative bottom radius
    out = []
    for hand in (1, -1):
        b = mf.Manifold.cylinder(top - floor - cone_h, BUMP_R, BUMP_R, 32).translate([0, 0, floor + cone_h])
        if cone_h:
            b += mf.Manifold.cylinder(cone_h, BUMP_R - cone_h, BUMP_R, 32).translate([0, 0, floor])
        out.append(b.translate([hand * c["bx"], c["by"], 0]))
    return _placed_solid(c, out[0] + out[1])


def _keep_out(cs: list[dict], size: dict):
    """Face area a recess must stay clear of: cavities, slits and edges, with a margin."""
    face = _rounded_rect(size["length"], size["width"], CORNER).buffer(-(TOP_ROUND + MOTIF_MARGIN))
    blocked = unary_union([_placed(c, _u_2d(c["rc"] + MOTIF_MARGIN, c["e"] + 1)) for c in cs]
                          + [_slit_2d(c).buffer(MOTIF_MARGIN) for c in cs])
    return face.difference(blocked)


def _spine_y(cs: list[dict]) -> float:
    return (min(c["y"] - c["rc"] for c in cs if c["side"] == "top") +
            max(c["y"] + c["rc"] for c in cs if c["side"] == "bottom")) / 2


def _labels(cs: list[dict]) -> list[tuple[list[np.ndarray], object]]:
    out, mid = [], _spine_y(cs)
    for c in cs:
        mark = Mark(_text_rings(c["label"], LABEL_H))
        scale = LABEL_H / mark.size[1]
        y = mid + c["sign"] * (LABEL_H + MOTIF_MARGIN) / 2
        out.append((mark.placed(scale, c["x"], y), mark.hull(scale, c["x"], y)))
    return out


def _fit(mark: Mark, region, x: float, y: float, max_h: float) -> float:
    """Largest scale (up to max_h tall) at which the mark's outline stays inside the region."""
    hi = max_h / mark.size[1]
    lo = 0.0
    for _ in range(30):
        mid = (lo + hi) / 2
        if region.contains(mark.hull(mid, x, y)):
            lo = mid
        else:
            hi = mid
    return lo


def recesses(cs: list[dict], size: dict, land: dict, front: str, back: str,
             bare: bool = False) -> tuple[list, list, dict]:
    """Rings cut into the front and back faces, and the size each motif ended up."""
    region = _keep_out(cs, size)
    labels = _labels(cs)
    spine_y = _spine_y(cs)
    info, front_rings = {}, ([] if bare else [r for rings, _ in labels for r in rings])
    front_region = region.difference(unary_union([h.buffer(MOTIF_MARGIN) for _, h in labels]))
    chosen = _motif(land, front)
    if chosen is not None:
        name, m = chosen
        s = _fit(m, front_region, 0, spine_y, 16)
        if s * m.size[1] < 6:
            raise ValueError("no room for the front motif; pick None or lower the arm thickness")
        front_rings += m.placed(s, 0, spine_y)
        info["front motif"] = f"{name}, {s * m.size[0]:.1f} x {s * m.size[1]:.1f} mm"
    back_rings = []
    chosen = _motif(land, back)
    if chosen is not None:
        name, m = chosen
        s = _fit(m, region, 0, spine_y, 20)
        if s * m.size[1] < 4:
            raise ValueError("no room for the back motif; pick another")
        back_rings = m.placed(s, 0, spine_y, mirror_y=True)
        info["back motif"] = f"{name}, {s * m.size[0]:.1f} x {s * m.size[1]:.1f} mm"
        info["back size"] = (s * m.size[0], s * m.size[1])
    return front_rings, back_rings, info


def _labels_fit(cs: list[dict], size: dict) -> bool:
    region = _keep_out(cs, size)
    return all(region.contains(hull) for _, hull in _labels(cs))


def layout(p: dict) -> tuple[list[dict], dict]:
    """Narrowest plate whose labels clear every cavity and slit, with room for the back motif at BACK_MIN_H."""
    chosen = _motif(country(p), BACK[int(p["back"])])
    labels_fit = False
    for step in range(40):
        cs, size = cradles(p, extra=0.5 * step)
        labels_fit = _labels_fit(cs, size)
        if not labels_fit:
            continue
        if chosen is None or _fit(chosen[1], _keep_out(cs, size), 0, _spine_y(cs), 20) * chosen[1].size[1] >= BACK_MIN_H:
            return cs, size
    if labels_fit:
        raise ValueError(f"no room for the back motif at {BACK_MIN_H} mm tall; pick another")
    raise ValueError("the slits leave no room for the labels; shorten the flexing walls")


def _plan(p: dict) -> tuple[list[dict], dict, list, list, dict]:
    """Everything but the solid: cradles, plate size and the recess outlines. stats() needs only this."""
    cs, size = layout(p)
    _check_layout(cs, size)
    front, back, info = recesses(cs, size, country(p), FRONT[int(p["front"])], BACK[int(p["back"])],
                                 bare=bool(p.get("bare", 0)))
    return cs, size, front, back, info


def holder(p: dict) -> tuple[mf.Manifold, list[dict], dict, dict]:
    cs, size, front, back, info = _plan(p)
    solid = _body(cs, size)
    solid = _checked(solid - mf.Manifold.batch_boolean([_cavity(c, size) for c in cs], mf.OpType.Add))
    solid = _checked(solid + mf.Manifold.batch_boolean([_bumps(c, size) for c in cs], mf.OpType.Add))
    cut = [_tip_relief(c, size, _bumps_2d(c)) for c in cs]
    for c in cs:
        cut += _rim_cut(c, size) if c["grip"] else []
        slit_top = LIP_BOTTOM + size["slot"] + FINGER_GAP if c["grip"] == 1 else size["thick"] + 1
        cut.append(_to_cs(_slit_2d(c)).extrude(slit_top + 1).translate([0, 0, -1]))
    t, weight = size["thick"], float(p["weight"])
    if front:   # printed on top, where thin strokes come out clean; boldness is for the bed side only
        cut.append(mf.CrossSection(front, mf.FillRule.EvenOdd).extrude(RECESS + 1).translate([0, 0, t - RECESS]))
    if back:
        face = mf.CrossSection(back, mf.FillRule.EvenOdd).offset(weight, mf.JoinType.Round, circular_segments=16)
        cut.append(face.extrude(RECESS + 1).translate([0, 0, -1]))
    solid = _checked(solid - mf.Manifold.batch_boolean(cut, mf.OpType.Add))
    pieces = [s for s in solid.decompose() if s.volume() > 1.0]   # drops zero-volume slivers left by the rounding
    if len(pieces) != 1:
        raise ValueError("the holder came out in more than one piece; shorten the walls")
    solid = pieces[0]
    return solid, cs, size, info


def _check_layout(cs: list[dict], size: dict) -> None:
    for c in cs:
        slit = _slit_2d(c)
        for o in cs:
            if o is not c and slit.intersects(Point(o["x"], o["y"]).buffer(o["rc"] + 1.0)):
                raise ValueError("an arm slit runs into the next cradle; shorten the arms")
        if c["raise_floor"] < 0:
            raise ValueError("stack taller than the slot")


def coins(cs: list[dict]) -> list[tuple[str, mf.Manifold]]:
    out = []
    for c in cs:
        z = LIP_BOTTOM + c["raise_floor"]
        for i in range(c["n"]):
            disc = mf.Manifold.cylinder(c["t"] - 0.05, c["r"], c["r"], SEG).translate([c["x"], c["y"], z + i * c["t"]])
            out.append((f"coin {c['key']}", disc, c["colour"]))
    return out


def _test_cradle(solid: mf.Manifold, cs: list[dict], size: dict) -> mf.Manifold:
    c = max(cs, key=lambda c: c["r"])
    half = c["ro"] + 4
    block = mf.Manifold.cube([2 * half, half + c["e"] + 2, size["thick"] + 2]).translate(
        [c["x"] - half, c["y"] - half, -1])
    return _checked(solid ^ block)


TEST_COINS = 2   # owner: 2 coins are enough in the test cradle; keeps it thin


def test_overlaps(p: dict) -> list[float]:
    return [round(float(p["overlap"]), 2)]   # owner: one test cradle per round, not a spread


def test_pieces(p: dict) -> list[tuple[str, mf.Manifold]]:
    """The largest-coin cradle with no engraving, in print orientation."""
    pieces = []
    for o in test_overlaps(p):
        q = dict(p, overlap=o, front=0, back=0, test_n=TEST_COINS, bare=1)
        solid, cs, size, _ = holder(q)
        cradle = _test_cradle(solid, cs, size)
        c = max(cs, key=lambda k: k["r"])
        pieces.append((f"test cradle {c['overlap']:.1f}", cradle))   # owner: no engraving on the test piece
    laid, x = [], 0.0
    for name, piece in pieces:
        lo, hi = piece.bounding_box()[:3], piece.bounding_box()[3:]
        laid.append((name, piece.translate([x - lo[0], -(lo[1] + hi[1]) / 2, 0])))
        x += hi[0] - lo[0] + 5
    return laid


def parts(p: dict) -> list[tuple[str, mf.Manifold]]:
    if SHOW[int(p["show"])] == "Test pieces":
        return test_pieces(p)
    solid, cs, size, _ = holder(p)
    show = SHOW[int(p["show"])]
    if show == "Holder only":
        return [("holder", solid)]
    if show == "Holder, back face up":
        return [("holder", solid.rotate([180, 0, 0]).translate([0, 0, size["thick"]]))]
    if show == "Test cradle (largest coin)":
        return [("test cradle", _test_cradle(solid, cs, size))]
    return [("holder", solid)] + [(name, disc) for name, disc, _ in coins(cs)]


def build(**p):
    verts, tris, cols, offset = [], [], [], 0
    colours = {name: colour for name, _, colour in coins(cradles(p)[0])}
    for name, solid in parts(p):
        mesh = solid.to_mesh()
        v, t = np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)
        verts.append(v)
        tris.append(t + offset)
        colour = colours.get(name, GRANITE)
        cols.append(np.tile(colour, (len(t), 1)))
        offset += len(v)
    return np.vstack(verts), np.vstack(tris), np.vstack(cols)


def stats(p):
    cs, size, _, _, info = _plan(p)
    out = {"outside": f"{size['length']:.1f} x {size['width']:.1f} x {size['thick']:.2f} mm",
           "bed": "fits (256 x 256)" if size["length"] < 236 else "too long"}
    for c in cs:
        strain = _arm_strain(c)
        flag = "ok" if strain <= STRAIN_TARGET else f"over {STRAIN_TARGET}% target"
        out[f"{c['key']} {country(p)['unit']} x{c['n']}"] = (f"stack {c['stack']:.1f} mm, floor +{c['raise_floor']:.2f}, "
                                             f"overlap {c['overlap']:.1f} mm, gap between bumps {2 * c['mouth']:.2f} mm, "
                                             f"wall strain {strain:.2f}% ({flag})")
    out.update({k: v for k, v in info.items() if isinstance(v, str)})
    out["bump press"] = f"{float(p['preload']):.2f} mm on a seated coin, pushing it into the U"
    test = max(cradles(dict(p, test_n=TEST_COINS))[0], key=lambda k: k["r"])
    out["test cradle"] = f"{test['overlap']:.2f} mm overlap"
    out["starting values"] = "loose_fit 0.30, hole_shrink 0.15 (not measured)"
    return out
