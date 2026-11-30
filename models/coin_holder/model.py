"""Pocket coin holder: four snap-in cradles, two on each long side, one PETG piece.

A coin is pushed sideways through the mouth of its cradle; the mouth is narrower than the coin, so the two arms
beside it spread and close behind the coin. Thin slits free each arm. Lips above and below keep the stack in.
Every label and motif is cut into the faces; nothing stands proud."""

from __future__ import annotations

import functools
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
GRIP = ["None", "Grip ribs"]
SEPARATE = ["None", "Shelf between coins"]
SHOW = ["Holder with coins", "Holder only", "Holder, back face up", "Test cradle (largest coin)", "Test pieces"]
PARAMS = [
    dict(key="country", label="Country", min=0, max=len(COUNTRY) - 1, step=1, default=0, options=COUNTRY),
    dict(key="overlap", label="Snap overlap per side (mm)", min=0.2, max=1.6, step=0.05, default=1.5),
    dict(key="arm", label="Arm thickness (mm)", min=0.84, max=2.52, step=0.42, default=1.68),
    dict(key="arm_len", label="Arm length (mm)", min=8, max=20, step=0.5, default=20.0),
    dict(key="grip", label="Grip inside the cradle", min=0, max=len(GRIP) - 1, step=1, default=0, options=GRIP),
    dict(key="rib", label="Grip rib squeeze (mm)", min=0.05, max=0.5, step=0.05, default=0.2),
    dict(key="separate", label="Coin separators", min=0, max=len(SEPARATE) - 1, step=1, default=0, options=SEPARATE),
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
LIP_OVER = 0.80                 # design choice: lip overlaps the coin rim; keeps the face of the coin visible
LIP_BOTTOM = 12 * LAYER         # design choice: 1.2 mm floor ring under the stack
TOP_SKIN = 7 * LAYER            # design choice: 0.7 mm flat ring above the 45° lip underside
SLIT_MIN = 1.0                  # design choice: slit behind each arm, and 0.4 mm wider than the overlap
SEP_OVER = 0.5                  # design choice: separator shelf reaches 0.5 mm over the coin's rim
SEP_FLAT = 4 * LAYER            # design choice: 0.4 mm flat shelf above its 45° underside
POCKET_CLEAR = 0.30             # design choice: height play per coin pocket over the coin thickness
TIP_ROUND = 1.0                 # owner: the arm tips at the mouth were sharp; round them
RIB_R = 0.8                     # design choice: grip rib radius; two ribs per cradle, one on each arm
TAB = 5.0                       # design choice: solid edge between neighbouring cradles
END = 6.0                       # design choice: solid end beyond the outer slits
CORNER = 8.0                    # /fdm-design owner preference: outside corners 8 mm
TOP_ROUND = 1.2                 # design choice: rounded top edge, comfortable in a pocket
BED_CHAMFER = 0.6               # /fdm-design: 45° chamfer on bed edges instead of a fillet
RECESS = 7 * LAYER              # /fdm-design text: 0.6 mm or deeper, on layer lines
LABEL_H = 4.0                   # /fdm-design text: 4 mm or taller
MOTIF_MARGIN = 1.2              # design choice: plain surface kept around cavities, slits and edges
STRAIN_TARGET = 2.5             # design target (%) for the hand formula; FEA put the real strain at ~0.7x it,
                                # PETG Basic breaks at 9.5 % (strength-check materials.json petg_basic)
_GLYPHS = json.loads(pathlib.Path(__file__).with_name("coin_glyphs.json").read_text(encoding="utf-8"))
SEG = 96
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
    """Every cradle with its 2D centre, radii and heights, plus the overall plate size."""
    land = country(p)
    COINS, TOP_SIDE, BOTTOM_SIDE = land["coins"], land["top"], land["bottom"]
    y_ov, t_arm, arm_len = float(p["overlap"]), float(p["arm"]), float(p["arm_len"])
    slit = max(SLIT_MIN, y_ov + 0.4)
    separate = SEPARATE[int(p.get("separate", 0))] != "None"
    sep_cham = _on_layer(RADIAL_CLEAR + SEP_OVER)
    sep_h = sep_cham + SEP_FLAT if separate else 0.0
    pocket = {k: _on_layer(c["t"] + POCKET_CLEAR) if separate else c["t"] for k, c in COINS.items()}
    stack = {k: c["n"] * pocket[k] + (c["n"] - 1) * sep_h for k, c in COINS.items()}
    margin = 0.0 if separate else STACK_CLEAR   # pockets carry their own play
    slot = _on_layer(max(stack.values()) + margin)
    out = {}
    for k, c in COINS.items():
        r = c["d"] / 2
        rc = r + RADIAL_CLEAR
        mouth = r - y_ov                       # half-width the coin must squeeze through
        e = _centre_depth(r, rc, y_ov)         # cavity centre inside the edge
        ri = rc + t_arm
        ro = ri + slit
        raise_floor = math.floor((slot - stack[k] - margin) / LAYER + 1e-9) * LAYER
        out[k] = dict(key=k, label=label(land, k), colour=c["colour"], r=r, rc=rc, rl=r - LIP_OVER, e=e, ri=ri, ro=ro, mouth=mouth,
                      xs=math.sqrt(ro ** 2 - e ** 2), depth=e + rc, raise_floor=raise_floor,
                      stack=stack[k], n=c["n"], t=c["t"], arm_len=arm_len, t_arm=t_arm, slit=slit,
                      pocket=pocket[k], sep_h=sep_h, sep_cham=sep_cham, rs=r - SEP_OVER)
    pitch = max(out[a]["xs"] + out[b]["xs"] + TAB for a, b in (TOP_SIDE, BOTTOM_SIDE))
    spine = 2 * LABEL_H + 3 * MOTIF_MARGIN + extra     # two label lines between facing cavities
    width = max(out[a]["depth"] + out[b]["depth"] for a, b in zip(TOP_SIDE, BOTTOM_SIDE)) + spine
    length = pitch + 2 * max(out[k]["xs"] for k in (TOP_SIDE[0], BOTTOM_SIDE[0], TOP_SIDE[1], BOTTOM_SIDE[1])) + 2 * END
    chamfer_h = RADIAL_CLEAR + LIP_OVER
    thick = _on_layer(LIP_BOTTOM + slot + chamfer_h + TOP_SKIN)
    for side, keys, sign in (("top", TOP_SIDE, 1), ("bottom", BOTTOM_SIDE, -1)):
        for i, k in enumerate(keys):
            c = out[k]
            c.update(side=side, sign=sign, x=(i - 0.5) * pitch, y=sign * (width / 2 - c["e"]))
    return [out[k] for k in TOP_SIDE + BOTTOM_SIDE], dict(
        length=length, width=width, thick=thick, slot=slot, chamfer_h=chamfer_h, pitch=pitch)


def _push_out(r: float, rc: float, e: float) -> float:
    """How far each arm must spread for the coin to leave, with the arm tips rounded."""
    plan = _round_tips(shp_box(-3 * rc, -3 * rc, 3 * rc, 0).difference(Point(0, -e).buffer(rc, quad_segs=96)))
    return max(r - plan.distance(Point(0, y)) for y in np.linspace(-e, r, 160))


@functools.lru_cache(maxsize=256)   # layout() retries cradles() up to 25 times; this search is the slow part
def _centre_depth(r: float, rc: float, overlap: float) -> float:
    """Cavity centre depth at which the rounded tips hold the coin by `overlap` per side."""
    lo, hi = overlap, rc - 0.3        # geometric overlap: the rounding only ever loses grip
    for _ in range(25):
        mid = (lo + hi) / 2
        e = math.sqrt(rc ** 2 - (r - mid) ** 2)
        if _push_out(r, rc, e) < overlap:
            lo = mid
        else:
            hi = mid
    return math.sqrt(rc ** 2 - (r - hi) ** 2)


def _slit_2d(c: dict) -> Polygon:
    """Curved slit behind both arms of a cradle, open at the edge, with a round end at the root."""
    sign, rm = c["sign"], (c["rc"] + c["ri"]) / 2
    sweep = c["arm_len"] / rm
    shapes = []
    for hand in (1, -1):
        a_edge = math.asin(c["e"] / c["ri"])            # where the arm meets the edge, from the edge-parallel axis
        a_root = a_edge - sweep
        angles = np.linspace(a_root, a_edge + 0.6, 40)
        mid = (c["ri"] + c["ro"]) / 2
        pts = [(hand * mid * math.cos(a), sign * mid * math.sin(a)) for a in angles]
        line = LineString(pts)
        shapes.append(line.buffer(c["slit"] / 2, cap_style="round", quad_segs=12))
    return affinity.translate(unary_union(shapes), c["x"], c["y"])


def _arm_strain(c: dict) -> float:
    """Root strain (%) of one arm, bent in the layer plane; the lips ride on the arm and stiffen it."""
    hb = LIP_BOTTOM + c["raise_floor"]
    seps = c["n"] - 1 if c["sep_h"] else 0
    rows = [  # (inner radius, outer radius, height)
        (c["rc"], c["ri"], c["stack_slot"] - c["raise_floor"] - seps * c["sep_h"]),
        ((c["rc"] + c["rs"]) / 2, c["ri"], seps * c["sep_cham"]),
        (c["rs"], c["ri"], seps * SEP_FLAT),
        (c["rl"], c["ri"], hb),
        ((c["rc"] + c["rl"]) / 2, c["ri"], c["chamfer_h"]),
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

def _outline(cs: list[dict], size: dict):
    face = _rounded_rect(size["length"], size["width"], CORNER)
    lips = [Point(c["x"], c["y"]).buffer(c["rl"], quad_segs=48) for c in cs]
    return _round_tips(face.difference(unary_union(lips)))


def _round_tips(plan):
    return plan.buffer(-TIP_ROUND, quad_segs=12).buffer(TIP_ROUND, quad_segs=12)


def _tip_relief(c: dict, size: dict) -> mf.Manifold:
    """Rounds the arm tips at the coin's own height, where the cavity is wider than the lips."""
    face = _rounded_rect(size["length"], size["width"], CORNER)
    plan = face.difference(Point(c["x"], c["y"]).buffer(c["rc"], quad_segs=48))
    relief = plan.difference(_round_tips(plan)).intersection(Point(c["x"], c["y"]).buffer(c["ro"] + 2))
    floor = LIP_BOTTOM + c["raise_floor"]
    return _to_cs(relief).extrude(LIP_BOTTOM + size["slot"] - floor).translate([0, 0, floor])


def _body(cs: list[dict], size: dict) -> mf.Manifold:
    outline, t = _outline(cs, size), size["thick"]
    slabs, steps = [], 6
    for i in range(steps):                                 # 45° bed chamfer
        z0, z1 = BED_CHAMFER * i / steps, BED_CHAMFER * (i + 1) / steps
        inset = BED_CHAMFER - z1
        slabs.append(_to_cs(outline.buffer(-inset, quad_segs=8)).extrude(z1 - z0).translate([0, 0, z0]))
    slabs.append(_to_cs(outline).extrude(t - BED_CHAMFER - TOP_ROUND).translate([0, 0, BED_CHAMFER]))
    for i in range(steps):                                 # rounded top edge
        a0, a1 = math.pi / 2 * i / steps, math.pi / 2 * (i + 1) / steps
        z0 = t - TOP_ROUND + TOP_ROUND * math.sin(a0)
        z1 = t - TOP_ROUND + TOP_ROUND * math.sin(a1)
        inset = TOP_ROUND * (1 - math.cos(a1))
        slabs.append(_to_cs(outline.buffer(-inset, quad_segs=8)).extrude(z1 - z0).translate([0, 0, z0]))
    return _checked(mf.Manifold.batch_boolean(slabs, mf.OpType.Add))


def _cavity(c: dict, size: dict) -> mf.Manifold:
    floor = LIP_BOTTOM + c["raise_floor"]
    top = LIP_BOTTOM + size["slot"]
    cyl = mf.Manifold.cylinder(top - floor, c["rc"], c["rc"], SEG).translate([0, 0, floor])
    cone = mf.Manifold.cylinder(size["chamfer_h"], c["rc"], c["rl"], SEG).translate([0, 0, top])
    lip = mf.Manifold.cylinder(size["thick"] + 2, c["rl"], c["rl"], SEG).translate([0, 0, -1])
    return (cyl + cone + lip).translate([c["x"], c["y"], 0])


def _separators(c: dict) -> mf.Manifold | None:
    """Shelves between coin pockets, each with a 45° underside so it prints without support."""
    if not c["sep_h"]:
        return None
    floor, outer = LIP_BOTTOM + c["raise_floor"], c["rc"] + 0.5
    shelves = []
    for i in range(1, c["n"]):
        z = floor + i * c["pocket"] + (i - 1) * c["sep_h"]
        ring = (mf.Manifold.cylinder(c["sep_h"], outer, outer, SEG)
                - mf.Manifold.cylinder(c["sep_cham"], c["rc"], c["rs"], SEG)
                - mf.Manifold.cylinder(c["sep_h"] + 1, c["rs"], c["rs"], SEG))
        shelves.append(ring.translate([0, 0, z]))
    return mf.Manifold.batch_boolean(shelves, mf.OpType.Add).translate([c["x"], c["y"], 0])


def _ribs(c: dict, size: dict, squeeze: float) -> mf.Manifold:
    """Two vertical ribs on the arms, halfway along each, reaching `squeeze` mm into the coin's edge."""
    floor = LIP_BOTTOM + c["raise_floor"]
    height = LIP_BOTTOM + size["slot"] - floor
    angle = math.asin(c["e"] / c["rc"]) - c["arm_len"] / ((c["rc"] + c["ri"]) / 2) / 2
    centre = c["r"] - squeeze + RIB_R
    ribs = [mf.Manifold.cylinder(height, RIB_R, RIB_R, 24).translate(
        [c["x"] + hand * centre * math.cos(angle), c["y"] + c["sign"] * centre * math.sin(angle), floor])
        for hand in (1, -1)]
    return ribs[0] + ribs[1]


def _keep_out(cs: list[dict], size: dict):
    """Face area a recess must stay clear of: cavities, slits and edges, with a margin."""
    face = _rounded_rect(size["length"], size["width"], CORNER).buffer(-(TOP_ROUND + MOTIF_MARGIN))
    blocked = unary_union([Point(c["x"], c["y"]).buffer(c["rc"] + MOTIF_MARGIN, quad_segs=48) for c in cs]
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


def recesses(cs: list[dict], size: dict, land: dict, front: str, back: str) -> tuple[list, list, dict]:
    """Rings cut into the front and back faces, and the size each motif ended up."""
    region = _keep_out(cs, size)
    labels = _labels(cs)
    spine_y = _spine_y(cs)
    info, front_rings = {}, [r for rings, _ in labels for r in rings]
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
    """Narrowest plate whose labels clear every cavity and arm slit."""
    for step in range(25):
        cs, size = cradles(p, extra=0.5 * step)
        if _labels_fit(cs, size):
            return cs, size
    raise ValueError("the arm slits leave no room for the labels; shorten the arms")


_HOLDERS: dict[tuple, tuple] = {}


def holder(p: dict) -> tuple[mf.Manifold, list[dict], dict, dict]:
    """Cached: build() and stats() ask for the same holder, and one build takes ~8 s on the Pi."""
    key = tuple(sorted((k, float(v)) for k, v in p.items()))
    if key not in _HOLDERS:
        if len(_HOLDERS) >= 8:
            _HOLDERS.pop(next(iter(_HOLDERS)))
        _HOLDERS[key] = _build_holder(p)
    return _HOLDERS[key]


def _build_holder(p: dict) -> tuple[mf.Manifold, list[dict], dict, dict]:
    cs, size = layout(p)
    for c in cs:
        c.update(stack_slot=size["slot"], chamfer_h=size["chamfer_h"], overlap=float(p["overlap"]))
    _check_layout(cs, size)
    solid = _body(cs, size)
    cut = [_cavity(c, size) for c in cs] + [_tip_relief(c, size) for c in cs]
    slits = unary_union([_slit_2d(c) for c in cs])
    cut.append(_to_cs(slits).extrude(size["thick"] + 2).translate([0, 0, -1]))
    front, back, info = recesses(cs, size, country(p), FRONT[int(p["front"])], BACK[int(p["back"])])
    t, weight = size["thick"], float(p["weight"])
    if front:   # printed on top, where thin strokes come out clean; boldness is for the bed side only
        cut.append(mf.CrossSection(front, mf.FillRule.EvenOdd).extrude(RECESS + 1).translate([0, 0, t - RECESS]))
    if back:
        face = mf.CrossSection(back, mf.FillRule.EvenOdd).offset(weight, mf.JoinType.Round, circular_segments=16)
        cut.append(face.extrude(RECESS + 1).translate([0, 0, -1]))
    solid = _checked(solid - mf.Manifold.batch_boolean(cut, mf.OpType.Add))
    shelves = [m for m in (_separators(c) for c in cs) if m is not None]
    if shelves:   # clipped to the plate outline so no shelf sticks out of a mouth
        plate = _to_cs(_outline(cs, size)).extrude(size["thick"])
        solid = _checked(solid + (mf.Manifold.batch_boolean(shelves, mf.OpType.Add) ^ plate))
    if GRIP[int(p["grip"])] == "Grip ribs":
        solid = _checked(solid + mf.Manifold.batch_boolean([_ribs(c, size, float(p["rib"])) for c in cs],
                                                           mf.OpType.Add))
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
            step = c["pocket"] + c["sep_h"]
            disc = mf.Manifold.cylinder(c["t"] - 0.05, c["r"], c["r"], SEG).translate([c["x"], c["y"], z + i * step])
            out.append((f"coin {c['key']}", disc, c["colour"]))
    return out


def _test_cradle(solid: mf.Manifold, cs: list[dict], size: dict) -> mf.Manifold:
    c = max(cs, key=lambda c: c["r"])
    half = c["ro"] + 4
    block = mf.Manifold.cube([2 * half, half + c["e"] + 2, size["thick"] + 2]).translate(
        [c["x"] - half, c["y"] - half, -1])
    return _checked(solid ^ block)


def test_overlaps(p: dict) -> list[float]:
    return [round(float(p["overlap"]), 2)]   # owner: one test cradle per round, not a spread


def test_pieces(p: dict) -> list[tuple[str, mf.Manifold]]:
    """The largest-coin cradle, marked with its overlap on the bed side, and the back-face text as a thin strip,
    in print orientation and laid out side by side."""
    pieces = []
    for o in test_overlaps(p):
        q = dict(p, overlap=o, front=0, back=0)
        solid, cs, size, _ = holder(q)
        cradle = _test_cradle(solid, cs, size)
        c = max(cs, key=lambda k: k["r"])
        mark = Mark(_text_rings(f"{o:.1f}", LABEL_H))
        scale = LABEL_H / mark.size[1]
        x, y = c["x"], c["y"] - c["rc"] - (c["ro"] + 4 - c["rc"]) / 2
        rings = mark.placed(scale, x, y, mirror_y=True)
        cut = mf.CrossSection(rings, mf.FillRule.EvenOdd).offset(0.2, mf.JoinType.Round).extrude(RECESS + 1)
        pieces.append((f"test cradle {o:.1f}", _checked(cradle - cut.translate([0, 0, -1]))))
    solid, cs, size, info = holder(p)
    if "back size" in info:
        w, h = info["back size"]
        y = _spine_y(cs)
        strip = mf.Manifold.cube([w + 6, h + 6, 3]).translate([-(w + 6) / 2, y - (h + 6) / 2, -1])   # 2 mm: the text side only
        pieces.append(("text test", _checked(solid ^ strip)))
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
    solid, cs, size, info = holder(p)
    out = {"outside": f"{size['length']:.1f} x {size['width']:.1f} x {size['thick']:.2f} mm",
           "bed": "fits (256 x 256)" if size["length"] < 236 else "too long"}
    for c in cs:
        strain = _arm_strain(c)
        flag = "ok" if strain <= STRAIN_TARGET else f"over {STRAIN_TARGET}% target"
        out[f"{c['key']} {country(p)['unit']} x{c['n']}"] = (f"stack {c['stack']:.1f} mm, floor +{c['raise_floor']:.2f}, "
                                             f"mouth {2 * c['mouth']:.2f} mm, arm strain {strain:.2f}% ({flag})")
    out.update({k: v for k, v in info.items() if isinstance(v, str)})
    if GRIP[int(p["grip"])] == "Grip ribs":
        out["grip ribs"] = f"2 per cradle, squeezing each coin {float(p['rib']):.2f} mm"
    if SEPARATE[int(p.get("separate", 0))] != "None":
        c = cs[0]
        out["separators"] = (f"{c['sep_h']:.1f} mm shelf between coins, {SEP_OVER} mm over the rim, "
                             f"{POCKET_CLEAR} mm play per pocket")
    out["test cradle"] = f"{test_overlaps(p)[0]:.2f} mm overlap"
    out["starting values"] = "loose_fit 0.30, hole_shrink 0.15 (not measured)"
    return out
