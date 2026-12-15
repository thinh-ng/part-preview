"""Pocket coin holder: four snap-in cradles, two on each long side, one PETG piece.

Each cradle is a U: a half circle at the back and straight walls out to the edge. A coin slides in between the
walls; a rounded bump at the end of each wall narrows the mouth, so the two walls (freed by slits) spread to let the
coin pass, then the bumps close behind it and press it into the U. Lips above and below keep the stack in.
Every label and motif is cut into the faces; nothing stands proud."""

from __future__ import annotations

import json
import math
import pathlib
import re

import manifold3d as mf
import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box as shp_box
from shapely.ops import unary_union

from coin_countries import COUNTRIES, SIGN_LETTER, label

NAME = "Coin holder"
COUNTRY = list(COUNTRIES)
FRONT = ["None", "Animal", "Landmark", "Currency sign", "Native name, large", "Brush mark"]
BACK = ["None", "Name + native name", "Name", "Animal", "Landmark", "Currency sign", "Native name, large"]
LABELS = ["Under each coin", "Moved out"]
# owner: the only choice in the preview is the country; the other values live here
DEFAULTS = dict(
    country=0,       # Thailand
    preload=0.1,     # owner: lower bump press
    arm=0.84,        # wall thickness, 2 lines
    arm_len=30.0,    # flexing wall length cap, bump to root
    weight=0.2,      # owner: back text widened 0.2 mm per side reads clearly
    rim_overhang=90.0,   # top rim underside from vertical; owner: flat, printed on PLA support from the second nozzle
)
# per country, used unless the values name them
STYLE = {
    # rims: rim width per coin, copied from the printed Thai holder (README.md beside this file); without it each rim is
    # narrowed from rim towards TESTED_PUSH, which prints showed too stiff; lip_bottom, top_skin: the bottom
    # and top rim thickness (owner: as thin as possible); raised_floor: thinner stacks sit on a raised floor so
    # every coin top is level
    # owner: the printed holder was a bit loose at overlap 0.7 (1.0 was hard to pull out); the rims stay as
    # printed, so the overlap alone makes it tighter
    # owner: top and bottom rims 0.8 mm, as on the Taiwan test that felt right
    # owner: the text matters less than a narrow plate, but each cradle keeps its label, moved out to the ends;
    # nothing on the back
    "Thailand": dict(rim=3.0, lip_bottom=0.8, top_skin=0.8, raised_floor=0, overlap=0.8, top_weight=0.0, label_weight=0.15,
                     rims={"10": 2.6, "5": 2.1, "2": 1.8, "1": 1.4},
                     test_values=dict(rims={"10": 2.9, "5": 2.1, "2": 1.8, "1": 1.4}),   # the 2-coin test as printed
                     front=FRONT.index("Animal"), back=BACK.index("None"),
                     labels=LABELS.index("Moved out"), test_coin=0),   # test print: the largest coin's cradle
    # 臺灣 has too many strokes for the bed face, where the 0.2 mm widening merges them; the top face prints them
    # clean. owner: nothing on the back, for simplicity; the middle between facing cradles was too wide, so the
    # labels moved out
    # owner: top and bottom rims 0.8 mm and even, no raised floor. Rim widths copy the printed Thai cradle of the
    # same coin size (NT$50 has none: NT$10's); widths matched by _snap came out far too stiff on the NT$1 test
    # owner: the top text printed uneven, thin strokes closed under the top skin and ironing; labels widened
    "Taiwan": dict(rim=4.0, lip_bottom=0.8, top_skin=0.8, raised_floor=0, overlap=0.8, top_weight=0.0, label_weight=0.2,
                   rims={"50": 2.6, "10": 2.6, "5": 1.8, "1": 1.4},
                   # owner: narrow plate over text: Taipei 101 in the middle (臺灣 too dense that small)
                   front=FRONT.index("Landmark"), back=BACK.index("None"),
                   labels=LABELS.index("Moved out"),
                   test_coin=1,    # owner: test print the smallest coin's cradle, the narrowest rim
                   test_values=dict(rim_overhang=80.0)),   # owner: test printed without support, rim underside sloped
    # as Taiwan. Rim widths from the printed Thai cradle of the nearest size; the dime (17.91 mm) is smaller than
    # any printed coin and takes the narrowest printed rim, 1.4 mm (the bump needs 1.3)
    # the eagle SVG's outline strokes are 0.3-0.6 mm at 14 mm tall: widened 0.15 mm per side
    "USA": dict(rim=4.0, lip_bottom=0.8, top_skin=0.8, raised_floor=0, overlap=0.8, top_weight=0.15, label_weight=0.15,
                rims={"25": 2.1, "5": 1.8, "1": 1.4, "10": 1.4},
                front=FRONT.index("Animal"), back=BACK.index("None"),
                labels=LABELS.index("Moved out"),
                test_coin="1",    # owner: test the 1 cent
                test_values=dict(rim_overhang=80.0)),
    # as Taiwan; rims from the printed Thai cradle of the nearest size. owner: 福 brushed in the middle
    # 角 needs the regular weight at 5 mm to keep the strokes inside it
    "China": dict(rim=4.0, lip_bottom=0.8, top_skin=0.8, raised_floor=0, overlap=0.8, top_weight=0.05, label_weight=0.1,
                  label_h=5.0,
                  rims={"1y": 1.8, "5j": 1.4, "1y2": 1.8, "1j": 1.4},
                  front=FRONT.index("Brush mark"), back=BACK.index("None"),
                  labels=LABELS.index("Moved out"),
                  test_coin=1,    # the 1 jiao, smallest
                  test_values=dict(rim_overhang=80.0)),
}
PARAMS = [dict(key="country", label="Country", min=0, max=len(COUNTRY) - 1, step=1, default=0, options=COUNTRY)]


def _values(p: dict) -> dict:
    p = {**DEFAULTS, **p}
    return {**STYLE[COUNTRY[int(p["country"])]], **p}


# --- fixed values (mm); every value names its source ---
# coins, their sources and their layout: coin_countries.py
LAYER = 0.10                    # owner: 0.1 mm layers for a fine finish
LOOSE_FIT = 0.30                # tolerances.json loose_fit (measured: false): coin free in its cavity
HOLE_SHRINK = 0.15              # tolerances.json hole_shrink (measured: false)
RADIAL_CLEAR = LOOSE_FIT + HOLE_SHRINK / 2
SINGLE_CATCH = 0.4              # design choice: a lone coin tilted as far as its slot allows still meets each bump
                                # by this; a lone 1¢ at 0.11 and a 2฿ at ~0.25 shook out of printed holders
SEP_T = 0.6                     # owner: separator tabs splitting a slot too tall for a lone coin
SEP_REACH = 0.6                 # design choice: over the coin edge; a coin under the tabs tilts ~8°, its edge moves in <0.1 mm
SEP_ROUND = SEP_T / 2           # owner: flat tabs, only the edge over the coin rounded so it isn't sharp
SEP_TAB = 3.0                   # owner: small bumps, not a full ring
SEP_ANGLES = (0, 180, 270)        # bump centres round the wall, degrees: 0 and 180 the side walls, 270 the back
STACK_CLEAR = 0.20              # owner: as thin as possible; margin over the owner's stack measurement
SLIT_MIN = 1.0                  # design choice: slit behind each arm, and 0.4 mm wider than the overlap
RIM_CORNER = 1.5                # owner: the rim corners beside the bumps looked sharp in the slicer
BUMP_R = 1.0                    # owner: smaller bump than the 2 mm of the Japanese holder
TIP_ROUND = BUMP_R / 2          # owner: the arm tips at the mouth were sharp; a round of BUMP_R would erase the bump
TESTED_PUSH = 0.000924          # owner approved this push: _snap of the 10 baht test cradle as printed (rim 2.4,
                                # 2 coins, 1.2 mm floor ring, 1.4 mm top rim, 0.4 mm stack margin, slope 1.1)
RIM_PAST_BUMP = 0.5             # design choice: the rim edge reaches this far past the bump's tip, so the bump
                                # never stands proud of the rim
BACK_WEB = 5.0                  # design choice: plastic kept between the two slit ends at the back of a cradle
BUMP_EDGE = 0.0                 # owner: the bump sat back from the rim end at the mouth; run it out to the edge
BUMP_FUSE = 1.0                 # owner: blend the bump into the wall behind it with this round, no inside corner
TAB = 5.0                       # design choice: solid edge between neighbouring cradles
END = 6.0                       # design choice: solid end beyond the outer slits
CORNER = 8.0                    # /fdm-design owner preference: outside corners 8 mm
TOP_ROUND = 1.2                 # design choice: rounded top edge, comfortable in a pocket
RIM_TOP_ROUND = 0.5             # owner: the round on the printed Thai top rim edge (half its 1.0 mm) felt right
BED_CHAMFER = 0.6               # /fdm-design: 45° chamfer on bed edges instead of a fillet
RECESS = 7 * LAYER              # /fdm-design text: 0.6 mm or deeper, on layer lines
ISLAND_MIN = 0.3                # design choice (mm²): plastic left inside a label's groove smaller than this prints as a speck
SIGN_BAR = 0.5                  # design choice: width of the ฿ or ¢ bar and how far it shows past the letter
FACING_GAP = 6.0                # owner: facing cradles close in, but not too close: a bit more than the TAB between
                                # neighbours, for the motif and the labels
BACK_MIN_H = 8.5                # owner: the back ประเทศไทย printed clear at 9.1 mm tall, blurry at 4.4
PLATE_SIZE = (81.7, 45.1)       # owner: every country's holder one size, the largest (Taiwan); thickness still follows the slots
LABEL_H = 4.0                   # owner: smaller labels narrow the middle; bolder strokes (label_weight) keep 4 mm
                                # readable, which at plain weight was hard to read on granite PETG
FRONT_H = 14.3                  # owner: the elephant at this height is fine
BACK_H = 9.6                    # owner: the back text at this height is fine
MOTIF_MARGIN = 1.2              # design choice: plain surface kept around cavities, slits and edges
STRAIN_TARGET = 2.5             # design target (%) for the hand formula; FEA put the real strain at ~0.7x it,
                                # PETG Basic breaks at 9.5 % (strength-check materials.json petg_basic)
_GLYPHS = json.loads(pathlib.Path(__file__).with_name("coin_glyphs.json").read_text(encoding="utf-8"))
SEG = 64                        # 0.02 mm chord error on the largest coin, well under a 0.42 mm line
GRANITE = (0.58, 0.58, 0.60)


def _checked(solid: mf.Manifold) -> mf.Manifold:
    if solid.status() != mf.Error.NoError or solid.volume() <= 0:
        raise ValueError("geometry failed to build; check the values in DEFAULTS")
    return solid


def _on_layer(z: float) -> float:
    return math.ceil(z / LAYER - 1e-9) * LAYER


# ---------- cradle layout ----------

def country(p: dict) -> dict:
    return COUNTRIES[COUNTRY[int(p["country"])]]


def _tilt_slot(d: float, t: float, overlap: float) -> float:
    """Tallest slot in which a lone coin, tilted until it touches floor and rim, still meets each bump by SINGLE_CATCH."""
    width = d - 2 * overlap + 2 * SINGLE_CATCH          # the coin's width across the mouth at that tilt
    lo, hi = 0.0, math.pi / 2
    for _ in range(60):
        a = (lo + hi) / 2
        lo, hi = (a, hi) if d * math.cos(a) + t * math.sin(a) > width else (lo, a)
    return d * math.sin(lo) + t * math.cos(lo)


def _slot_and_separators(coins: dict, count: dict, overlap: float) -> tuple[float, dict]:
    """The holder's slot height, and for each coin whose slot is too tall for a lone coin, the height above the floor
    of its separator tabs' underside. Tabs split the stack so each part is short enough; every count is kept."""
    sep_room = SEP_T
    seps: dict = {}
    while True:
        need = []
        for k, c in coins.items():
            n, t = count[k], c["t"]
            need.append(n * t + STACK_CLEAR if k not in seps else
                        min(_on_layer(lo * t + STACK_CLEAR) + sep_room + (n - lo) * t + STACK_CLEAR for lo in range(1, n)))
        slot = _on_layer(max(need))
        added = False
        for k, c in coins.items():
            limit = _tilt_slot(c["d"], c["t"], overlap)
            if slot <= limit + 1e-9:
                continue
            n, t = count[k], c["t"]
            fits = []
            for lower in range(1, n):
                tip = _on_layer(lower * t + STACK_CLEAR)
                upper = slot - tip - SEP_T
                if tip <= limit and upper <= limit and upper >= (n - lower) * t + STACK_CLEAR - 1e-9:
                    fits.append((abs(tip - upper), tip))
            if not fits:
                if k in seps:
                    raise ValueError(f"no separator height keeps a lone {k} coin from tilting out; fewer coins")
                seps[k] = None
                added = True
                continue
            seps[k] = min(fits)[1]
        if not added:
            return slot, {k: z for k, z in seps.items() if z is not None}


def cradles(p: dict, extra: float = 0.0) -> tuple[list[dict], dict]:
    """Every cradle with its 2D centre, radii, bump position and heights, plus the overall plate size."""
    land = country(p)
    COINS, TOP_SIDE, BOTTOM_SIDE = land["coins"], land["top"], land["bottom"]
    y_ov, pre, t_arm, arm_len = float(p["overlap"]), float(p["preload"]), float(p["arm"]), float(p["arm_len"])
    if pre >= y_ov:
        raise ValueError("the bump press must be smaller than the snap overlap")
    slit = max(SLIT_MIN, y_ov + 0.4)
    rim = float(p["rim"])                     # owner: wide rim over the coin faces, like the Japanese holder
    lip, skin = float(p["lip_bottom"]), float(p["top_skin"])
    overhang = math.radians(float(p["rim_overhang"]))
    count = {k: c["n"] for k, c in COINS.items()}
    stack = {k: count[k] * c["t"] for k, c in COINS.items()}
    slot, seps = _slot_and_separators(COINS, count, y_ov)
    slope_h = _on_layer((RADIAL_CLEAR + rim) / math.tan(overhang))   # top rim underside
    out = {}
    for k, c in COINS.items():
        r = c["d"] / 2
        rc = r + RADIAL_CLEAR
        ri = rc + t_arm
        ro = ri + slit
        mid = (ri + ro) / 2
        max_sweep = math.pi / 2 - (BACK_WEB + slit) / 2 / mid   # the two slits stop BACK_WEB apart at the back
        raise_floor = math.floor((slot - stack[k] - STACK_CLEAR) / LAYER + 1e-9) * LAYER if int(p["raised_floor"]) else 0.0
        rim_k = p["rims"][k] if "rims" in p else rim   # the strain check needs the rim the cradle gets
        ov = y_ov
        while True:   # smaller coins have less room for the wall; their grip drops until the wall bends safely
            bx = r - ov + BUMP_R                                  # bump centre, across the mouth
            # bump centre towards the edge: presses `pre` into a coin sitting back in the U by its clearance
            by = math.sqrt((r + BUMP_R - pre) ** 2 - bx ** 2) - RADIAL_CLEAR
            e = by + BUMP_R + BUMP_EDGE                           # cradle centre inside the edge
            lever = min(arm_len, by + mid * max_sweep)
            cradle = dict(key=k, label=label(land, k), colour=c["colour"], r=r, rc=rc, rl=r - rim_k, e=e, ri=ri,
                          ro=ro, mouth=r - ov, bx=bx, by=by, xs=ro, depth=e + rc, raise_floor=raise_floor,
                          stack=stack[k], n=count[k], t=c["t"], arm_len=lever, t_arm=t_arm, slit=slit,
                          overlap=ov, stack_slot=slot, slope_h=slope_h, rim=rim_k,
                          lip_bottom=lip, top_skin=skin, sep_z=seps.get(k))
            if _arm_strain(cradle) <= STRAIN_TARGET or ov - 0.1 <= pre:
                break
            ov = round(ov - 0.1, 2)
        out[k] = dict(cradle, label_h=float(p.get("label_h", LABEL_H)))
    for _ in range(2):   # the slope's height follows the widest matched rim, and the push follows the slope
        if "rims" in p:   # rim widths given, not matched
            for c in out.values():
                c.update(rim=p["rims"][c["key"]], rl=c["r"] - p["rims"][c["key"]])
        else:
            _match_rims(out, rim)
        slope_h = _on_layer((RADIAL_CLEAR + max(c["rim"] for c in out.values())) / math.tan(overhang))
        for c in out.values():
            c["slope_h"] = slope_h
    pitch = max(out[a]["xs"] + out[b]["xs"] + TAB for a, b in (TOP_SIDE, BOTTOM_SIDE))
    label_h = float(p.get("label_h", LABEL_H))
    spine = 2 * label_h + 3 * MOTIF_MARGIN + extra     # two label lines between facing cavities
    depths = max(out[a]["depth"] + out[b]["depth"] for a, b in zip(TOP_SIDE, BOTTOM_SIDE))
    spine = max(spine, PLATE_SIZE[1] - depths)         # spare width goes between facing cradles
    width = depths + spine
    ends = 2 * max(out[k]["xs"] for k in (TOP_SIDE[0], BOTTOM_SIDE[0], TOP_SIDE[1], BOTTOM_SIDE[1])) + 2 * END
    pitch = max(pitch, PLATE_SIZE[0] - ends)           # spare length goes between the left and right cradles
    length = pitch + ends
    thick = _on_layer(lip + slot + slope_h + skin)
    for side, keys, sign in (("top", TOP_SIDE, 1), ("bottom", BOTTOM_SIDE, -1)):
        for i, k in enumerate(keys):
            c = out[k]
            c.update(side=side, sign=sign, x=(i - 0.5) * pitch, y=sign * (width / 2 - c["e"]))
    return [out[k] for k in TOP_SIDE + BOTTOM_SIDE], dict(
        length=length, width=width, thick=thick, slot=slot, pitch=pitch, slope_h=slope_h,
        lip_bottom=lip, top_skin=skin, rim_overhang=float(p["rim_overhang"]))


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


def _rim_hole_2d(c: dict):
    """Opening through the rims: the U at the rim edge, out past the edge, local to the cradle."""
    return _u_2d(c["rl"], c["e"] + 1)


def _wall_section(c: dict) -> tuple[float, float]:
    """Neutral axis and second moment of the flexing wall's section with the rims riding on it, from the centre."""
    hb = c["lip_bottom"] + c["raise_floor"]
    rows = [  # (inner edge, outer edge, height) across the wall, measured from the cradle centre
        (c["rc"], c["ri"], c["stack_slot"] - c["raise_floor"]),
        (c["rl"], c["ri"], hb),
        ((c["rc"] + c["rl"]) / 2, c["ri"], c["slope_h"]),
        (c["rl"], c["ri"], c["top_skin"]),
    ]
    area = sum((b - a) * h for a, b, h in rows)
    na = sum((b - a) * h * (a + b) / 2 for a, b, h in rows) / area
    second = sum(h * (b - a) ** 3 / 12 + (b - a) * h * ((a + b) / 2 - na) ** 2 for a, b, h in rows)
    return na, second


def _arm_strain(c: dict) -> float:
    """Root strain (%) of one wall bent in the layer plane by the bump; the lips ride on the wall and stiffen it."""
    na, _ = _wall_section(c)
    fibre = max(na - c["rl"], c["ri"] - na)
    return 3 * c["overlap"] * fibre / c["arm_len"] ** 2 * 100


def _snap(c: dict) -> float:
    """Push to slide a coin past the bumps, relative: wall stiffness (I / length³) times the overlap."""
    return _wall_section(c)[1] / c["arm_len"] ** 3 * c["overlap"]


def _match_rims(out: dict, rim: float) -> None:
    """Sets each cradle's rim, up to `rim`, so a coin takes the push the owner approved on the test print: a smaller
    cradle has a shorter, stiffer wall and gets a narrower rim. The rim still reaches RIM_PAST_BUMP past the bump.
    FEA of the four Thai cradles put their push within 8% of the 10 baht one."""
    for c in out.values():
        lowest = c["overlap"] + RIM_PAST_BUMP
        options = [round(rim - 0.1 * i, 2) for i in range(int(round((rim - lowest) / 0.1)) + 1)]
        best = min(options, key=lambda w: abs(_snap(dict(c, rl=c["r"] - w)) - TESTED_PUSH))
        c.update(rim=best, rl=c["r"] - best)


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


def _bear() -> Mark:
    """Formosan black bear walking, facing left, with its white V chest mark and eye at surface level."""
    body = affinity.scale(Point(11.0, 7.4).buffer(1, quad_segs=32), 7.0, 4.2)
    hump = Point(9.0, 9.6).buffer(3.2, quad_segs=24)
    head = affinity.scale(Point(3.6, 9.6).buffer(1, quad_segs=24), 2.9, 2.6)
    snout = LineString([(2.0, 9.0), (0.3, 8.6)]).buffer(1.1, cap_style="round", quad_segs=12)
    ears = [Point(x, 12.0).buffer(0.9, quad_segs=12) for x in (3.0, 5.4)]
    legs = [shp_box(x, 0.4, x + 2.6, 6.0).buffer(0.4, quad_segs=6) for x in (5.2, 8.2, 13.4, 16.0)]
    tail = Point(18.2, 8.4).buffer(0.7, quad_segs=8)
    silhouette = unary_union([body, hump, head, snout, *ears, *legs, tail])
    chest_v = LineString([(4.2, 7.4), (5.6, 5.6), (7.0, 7.6)]).buffer(0.45, cap_style="round", join_style="round",
                                                                      quad_segs=8)
    eye = Point(3.2, 10.2).buffer(0.5, quad_segs=12)
    return Mark(shape=silhouette.difference(chest_v).difference(eye))


def _taipei_101() -> Mark:
    """Taipei 101: podium, tapered base, flared sections, crown and spire, 10 x 30 units. At 14 mm tall a unit is
    0.48 mm: five sections keep each groove near 1 mm and the plastic between them near 0.8 mm (eight left 0.4 mm
    ribs that would print merged); the spire is as wide."""
    parts = [shp_box(-5.0, 0.0, 5.0, 1.9),                                   # podium
             Polygon([(-4.0, 1.9), (4.0, 1.9), (3.0, 7.0), (-3.0, 7.0)])]    # tapered base
    pitch = (24.6 - 7.0) / 5
    for i in range(5):                       # each section widens upwards, a gap between them
        y = 7.0 + pitch * i
        parts.append(Polygon([(-3.0, y + 1.6), (3.0, y + 1.6), (3.8, y + pitch), (-3.8, y + pitch)]))
    parts.append(Polygon([(-2.4, 24.6), (2.4, 24.6), (1.4, 26.6), (-1.4, 26.6)]))   # crown
    parts.append(shp_box(-0.9, 26.6, 0.9, 30.0))                                   # spire
    return Mark(shape=unary_union(parts))


def _svg_mark(name: str, colour: str, recolour: dict[int, str] | None = None,
              islands: tuple[tuple, ...] = (),
              fills: tuple[tuple[float, float, float], ...] = ()) -> Mark:
    """The parts of a layered SVG (absolute M, L, C, Z paths, painted in order) left showing in one colour.
    recolour repaints paths by their index first, to drop or merge detail too fine to print; islands (x, y, r in
    SVG units, and an angle for the half below a flat side at that tilt) are left uncut, for detail drawn bigger than the SVG has it; the
    surface inside fills (x, y, r) is cut, to close a sliver pinched between strokes."""
    def outline(d: str) -> Polygon:
        toks, pts, cur, cmd, i = re.findall(r"[MLCZ]|-?\d+\.?\d*", d), [], None, None, 0
        while i < len(toks):
            if toks[i] in "MLCZ":
                cmd = toks[i]
                i += 1
                if cmd == "Z":
                    continue
            if cmd in "ML":
                cur = np.array([float(toks[i]), float(toks[i + 1])])
                pts.append(cur)
                i += 2
            else:
                p1, p2, p3 = (np.array([float(toks[i + 2 * k]), float(toks[i + 2 * k + 1])]) for k in range(3))
                t = np.linspace(0, 1, 32)[1:, None]
                pts += list((1 - t) ** 3 * cur + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3)
                cur = p3
                i += 6
        return Polygon([(x, -y) for x, y in pts]).buffer(0)   # SVG y runs down

    text = pathlib.Path(__file__).with_name(name).read_text(encoding="utf-8")
    paths = [((recolour or {}).get(k, m.group(1).lower()), outline(m.group(2)))
             for k, m in enumerate(re.finditer(r'<path fill="(#[0-9a-fA-F]{6})" d="([^"]+)"', text))]
    shown = [g.difference(unary_union([h for _, h in paths[k + 1:]])) for k, (c, g) in enumerate(paths) if c == colour]
    def island(x, y, r, half_angle=None):
        disc = Point(x, -y).buffer(r, quad_segs=24)
        if half_angle is None:
            return disc
        lower = affinity.rotate(shp_box(x - 2 * r, -y - 2 * r, x + 2 * r, -y), half_angle, origin=(x, -y))
        return disc.intersection(lower)   # flat side tilted half_angle degrees, rising to the right
    shape = unary_union(shown + [Point(x, -y).buffer(r) for x, y, r in fills])
    return Mark(shape=shape.difference(unary_union([island(*i) for i in islands])))


# owner's SVG, its dark layer. owner: the eye (path 7) cut whole around a half-round pupil, flat under the brow
# like an eagle's; the nostril (6) dropped; the highlight on top of the beak (3) cut with the outline around it; the
# small triangle of surface at the corner of the beak filled
EYE_TILT = math.degrees(math.atan2(147 - 110, 354 - 296))   # the eye's upper edge in the SVG, (296, 147) to (354, 110)
DRAWINGS = {"Bald eagle": lambda: _svg_mark("eagle.svg", "#0b1118", {3: "#0b1118", 6: "#ffffff", 7: "#0b1118"},
                                            ((330, 136, 34, EYE_TILT),), ((322, 228, 12),)),
            "Elephant": _elephant, "Temple roof": _temple, "Formosan black bear": _bear, "Taipei 101": _taipei_101}


def _motif(land: dict, choice: str) -> tuple[str, Mark] | None:
    """The country's design behind a generic choice, with the name shown in the stats."""
    if choice == "Animal":
        return land["animal"], DRAWINGS[land["animal"]]()
    if choice == "Landmark":
        return land["landmark"], DRAWINGS[land["landmark"]]()
    if choice == "Brush mark":
        return land["brush"][0], Mark(_text_rings(land["brush"][0], 10))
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

def _rim_fillet(skin: float) -> float:
    """Round on the top rim edge's underside; the rest of the skin rounds the top. owner: the 0.8 mm rim's 0.4 mm top
    round felt sharp, so the top keeps the 1.0 mm Thai rim's RIM_TOP_ROUND and the underside takes less."""
    return max(min(skin / 2, skin - RIM_TOP_ROUND), 0.1)


def _mouth_round(c: dict, size: dict, z: float) -> tuple[float, float]:
    """Corner rounds at the mouth at height z: (towards the coin, towards the slit). RIM_CORNER at the bed and on
    the top rim, TIP_ROUND at coin height, where the bump must survive it; beside the slit, under half the 0.84 mm
    wall. A step between them would leave the wall standing proud of the rim's rounded corner, so the round changes
    gradually through the bottom rim and along the top rim's sloped underside."""
    lip, skin = size["lip_bottom"], size["top_skin"]
    fillet = _rim_fillet(skin)
    floor, top = lip + c["raise_floor"], lip + size["slot"]
    sh = size["slope_h"] or fillet   # a flat rim blends over its rounded underside edge instead
    if z < floor:
        f, inner = 1 - z / floor, c["rl"]
    elif z <= top:
        f, inner = 0.0, c["rc"]
    elif z < top + sh:
        f = (z - top) / sh
        inner = c["rc"] - (c["rc"] - c["rl"]) * f   # the slope's edge, as _cavity cuts it
    else:
        f, inner = 1.0, c["rl"]
    # the rim edge's own rounding (bed chamfer, the round into the floor, the top edge) narrows the plastic further
    t = size["thick"]
    inset = lip / 2 if z < floor else (z - (t - skin) if z > t - skin else 0.0)
    wall = (c["ri"] - c["rc"]) / 2 - 0.02
    r = TIP_ROUND + (RIM_CORNER - TIP_ROUND) * f
    r_slit = min(wall + (RIM_CORNER - wall) * f, 0.4 * (c["ri"] - inner - inset))   # 0.5 erased thin layers
    return r, r_slit


def _round_mouths(solid: mf.Manifold, cs: list[dict], size: dict) -> mf.Manifold:
    """Rebuilds the last few mm at each mouth one layer at a time with every corner rounded in plan: rim ends, wall
    tips, bump fronts and the sloped underside, which the cavity cut otherwise leaves square at the edge."""
    t = size["thick"]
    slits = _to_cs(unary_union([_slit_2d(c) for c in cs]))
    windows, bigs = [], []
    for c in cs:
        windows.append(_to_cs(_placed(c, shp_box(-c["ro"] - 2, c["e"] - 4, c["ro"] + 2, c["e"] + 0.01))))
        bigs.append(_to_cs(_placed(c, shp_box(-c["ro"] - 5, c["e"] - 8, c["ro"] + 5, c["e"] + 5))))
    near = solid ^ mf.Manifold.batch_boolean([b.extrude(t + 2).translate([0, 0, -1]) for b in bigs], mf.OpType.Add)
    zs = size["cuts"]
    slabs = []
    for a, b in zip(zs, zs[1:]):
        section = near.slice((a + b) / 2)
        for c, w, big in zip(cs, windows, bigs):
            r, r_slit = _mouth_round(c, size, (a + b) / 2)
            # not-plastic in the window, slits left out so closing it cannot eat the wall between U and slit
            air = big - section - slits
            air = air.offset(r, mf.JoinType.Round, circular_segments=24).offset(-r, mf.JoinType.Round, circular_segments=24)
            plastic = (big - air - slits) ^ section.offset(0.01, mf.JoinType.Miter)
            plastic = plastic.offset(-r_slit, mf.JoinType.Round, circular_segments=24).offset(
                r_slit, mf.JoinType.Round, circular_segments=24) ^ w
            if not plastic.is_empty():
                slabs.append(plastic.extrude(b - a).translate([0, 0, a]))
    cut = mf.Manifold.batch_boolean([w.extrude(t + 2).translate([0, 0, -1]) for w in windows], mf.OpType.Add)
    return _checked((solid - cut) + mf.Manifold.batch_boolean(slabs, mf.OpType.Add))


def _body(cs: list[dict], size: dict) -> mf.Manifold:
    """Plate with a 45° bed chamfer and its outer top edge rounded TOP_ROUND. Round the U openings, the bottom
    rim edge is chamfered then rounded across its lip and the top rim's edge is rounded across its skin."""
    lip, skin = size["lip_bottom"], size["top_skin"]
    fillet = _rim_fillet(skin)
    t = size["thick"]
    face = _to_cs(_rounded_rect(size["length"], size["width"], CORNER))
    holes = [(c, _to_cs(_placed(c, _rim_hole_2d(c)))) for c in cs]
    all_holes = mf.CrossSection.batch_boolean([h for _, h in holes], mf.OpType.Add)

    def plan(d_face: float, z: float) -> mf.CrossSection:
        f = face.offset(-d_face, mf.JoinType.Round, circular_segments=32) if d_face > 1e-6 else face
        ds = [d_hole(z, lip + c["raise_floor"]) for c, _ in holes]
        if max(ds) - min(ds) < 1e-9:   # most heights: one offset of all the openings together
            return f - (all_holes.offset(ds[0], mf.JoinType.Round, circular_segments=32) if ds[0] > 1e-6 else all_holes)
        out = [h.offset(d, mf.JoinType.Round, circular_segments=32) if d > 1e-6 else h for (_, h), d in zip(holes, ds)]
        return f - mf.CrossSection.batch_boolean(out, mf.OpType.Add)

    def nose(z: float, floor: float) -> float:
        """Bottom rim edge: 45° from the bed (a round there prints ragged), then a quarter round into the floor the
        coins sit on, which is higher in the cradles of thinner stacks."""
        r = lip / 2
        if z < r:
            return r - z
        dz = z - (floor - r)
        return r - math.sqrt(max(r * r - dz * dz, 0.0)) if 0 < dz < r else 0.0

    def d_face(z: float) -> float:
        if z < BED_CHAMFER:
            return BED_CHAMFER - z
        dz = z - (t - TOP_ROUND)
        return TOP_ROUND - math.sqrt(max(TOP_ROUND ** 2 - dz * dz, 0.0)) if dz > 0 else 0.0

    # Top rim edge: a fillet tangent to the sloped underside and to the vertical edge, then a round to the top face.
    tilt = math.radians(90 - size["rim_overhang"])             # slope angle from horizontal
    z_slope = t - skin                                     # where the underside meets the rim edge
    z_tan = z_slope + fillet * (1 / math.cos(tilt) - math.tan(tilt))   # fillet meets the vertical edge
    z_low = z_tan - fillet * math.cos(tilt)                # fillet meets the slope
    r_top = t - z_tan

    def d_hole(z: float, floor: float) -> float:
        if z_low < z <= z_tan:
            top = fillet - math.sqrt(max(fillet ** 2 - (z_tan - z) ** 2, 0.0))
        elif z > z_tan:
            top = r_top - math.sqrt(max(r_top ** 2 - (z - z_tan) ** 2, 0.0))
        else:
            top = 0.0
        return nose(z, floor) + top

    steps = 8
    cuts = {0.0, t, BED_CHAMFER}
    cuts |= {BED_CHAMFER * k / 6 for k in range(6)}
    cuts |= {t - TOP_ROUND + TOP_ROUND * math.sin(math.pi / 2 * k / steps) for k in range(steps)}
    cuts |= {lip / 2 - lip / 2 * math.cos(math.pi * k / steps) for k in range(steps + 1)}
    cuts |= {z_tan + r_top * math.sin(math.pi / 2 * k / steps) for k in range(steps + 1)}
    cuts |= {z_low + (z_tan - z_low) * k / steps for k in range(steps + 1)}
    top = lip + size["slot"]
    cuts |= {top + k * LAYER for k in range(round(size["slope_h"] / LAYER) + 1)}   # the slope's layers
    for c in cs:
        floor = lip + c["raise_floor"]
        cuts |= {floor - lip / 2 * (1 - math.sin(math.pi / 2 * k / steps)) for k in range(steps + 1)}
    cuts = sorted({round(z, 6) for z in cuts if 0 <= z <= t})   # near-equal cuts would leave hairline gaps
    # every stepped surface shares these heights, so pieces built separately meet with no ledge between them
    size["cuts"] = cuts
    slabs = [plan(d_face((a + b) / 2), (a + b) / 2).extrude(b - a).translate([0, 0, a])
             for a, b in zip(cuts, cuts[1:]) if b - a > 1e-4]
    return _checked(mf.Manifold.batch_boolean(slabs, mf.OpType.Add))


def _cavity(c: dict, size: dict) -> mf.Manifold:
    lip = size["lip_bottom"]
    floor = lip + c["raise_floor"]
    top = lip + size["slot"]
    rc, rl, reach = c["rc"], c["rl"], c["e"] + 1
    coin = (mf.Manifold.cylinder(top - floor, rc, rc, SEG)
            + mf.Manifold.cube([2 * rc, reach, top - floor]).translate([-rc, 0, 0])).translate([0, 0, floor])
    sh = size["slope_h"]
    rim_hole = _rim_hole_2d(c)
    channel = _u_2d(rc, reach)
    slope = []
    for a, b in zip(size["cuts"], size["cuts"][1:]):
        if a >= top - 1e-6 and b <= top + sh + 1e-6:   # cuts are rounded to 6 decimals
            d = (rc - rl) * (1 - ((a + b) / 2 - top) / sh)
            plan = rim_hole.buffer(d, quad_segs=16).intersection(channel) if d > 1e-6 else rim_hole
            slope.append(_to_cs(plan).extrude(b - a).translate([0, 0, a]))
    lip = _to_cs(rim_hole).extrude(size["thick"] + 2).translate([0, 0, -1])
    out = coin + lip + mf.Manifold.batch_boolean(slope, mf.OpType.Add)
    return _placed_solid(c, out)


def _separator(c: dict, size: dict) -> mf.Manifold | None:
    """A small flat bump on each side wall at c["sep_z"], where a rolling coin's edge rises: a coin under or over it can
    barely tilt. The edge over the coin is rounded, layer by layer, and so are its corners in plan."""
    if c.get("sep_z") is None:
        return None
    r, rc, tip = c["r"], c["rc"], c["r"] - SEP_REACH
    y_end = c["by"] - BUMP_R - 0.3   # stop short of the bumps
    ring = Point(0, 0).buffer(rc + 0.05, quad_segs=32).difference(Point(0, 0).buffer(tip, quad_segs=32))
    ring = ring.intersection(shp_box(-rc - 1, -rc - 1, rc + 1, y_end))
    half = SEP_TAB / r / 2
    sides = [Polygon([(0, 0)] + [((rc + 2) * math.cos(a + d), (rc + 2) * math.sin(a + d))
                                 for d in np.linspace(-half, half, 6)]) for a in map(math.radians, SEP_ANGLES)]
    bumps = ring.intersection(unary_union(sides))
    tabs = bumps.buffer(-SEP_ROUND, quad_segs=8).buffer(SEP_ROUND, quad_segs=8)
    tabs = tabs.union(bumps.difference(Point(0, 0).buffer(rc - 0.1, quad_segs=32)))   # keep the root on the wall
    z0 = size["lip_bottom"] + c["raise_floor"] + c["sep_z"]
    n = int(round(SEP_T / LAYER))
    parts = []
    for i in range(n):   # the tip edge rounded across the tab's thickness
        h = (i + 0.5) * LAYER - SEP_T / 2
        inset = SEP_ROUND - math.sqrt(max(SEP_ROUND ** 2 - h * h, 0.0))
        layer = tabs.difference(Point(0, 0).buffer(tip + inset, quad_segs=32))
        parts.append(_to_cs(layer).extrude(LAYER).translate([0, 0, z0 + i * LAYER]))
    return _placed_solid(c, mf.Manifold.batch_boolean(parts, mf.OpType.Add))


def _bumps_2d(c: dict):
    """Both bumps in plan: the round bumps, blended into the wall face behind them by BUMP_FUSE, inside the edge."""
    channel = _u_2d(c["rc"], c["e"] + 1)
    discs = unary_union([Point(hand * c["bx"], c["by"]).buffer(BUMP_R, quad_segs=8) for hand in (1, -1)])  # 32 sides
    opening = channel.difference(discs).buffer(-BUMP_FUSE, quad_segs=12).buffer(BUMP_FUSE, quad_segs=12)
    inside = shp_box(-c["ro"] - 1, -c["rc"] - 1, c["ro"] + 1, c["e"])
    return _placed(c, channel.difference(opening).intersection(inside))


def _bumps(c: dict, size: dict) -> mf.Manifold:
    """The two bumps from the coin floor up into the top rim's sloped underside, so the bump runs into the rim with
    no ledge on top. The rim reaches RIM_PAST_BUMP past the bump, so the floor ring always carries it."""
    lip = size["lip_bottom"]
    floor, top = lip + c["raise_floor"], lip + size["slot"] + size["slope_h"]
    return _to_cs(_bumps_2d(c)).extrude(top - floor).translate([0, 0, floor])


def _keep_out(cs: list[dict], size: dict):
    """Face area a recess must stay clear of: cavities, slits and edges, with a margin."""
    face = _rounded_rect(size["length"], size["width"], CORNER).buffer(-(TOP_ROUND + MOTIF_MARGIN))
    blocked = unary_union([_placed(c, _u_2d(c["rc"] + MOTIF_MARGIN, c["e"] + 1)) for c in cs]
                          + [_slit_2d(c).buffer(MOTIF_MARGIN) for c in cs])
    return face.difference(blocked)


def _spine_y(cs: list[dict]) -> float:
    return (min(c["y"] - c["rc"] for c in cs if c["side"] == "top") +
            max(c["y"] + c["rc"] for c in cs if c["side"] == "bottom")) / 2


def _bolder(face: mf.CrossSection, weight: float) -> mf.CrossSection:
    return face.offset(weight, mf.JoinType.Round, circular_segments=16) if weight else face


def _label_mark(text: str, weight: float, label_h: float = 4.0) -> Mark:
    """A label's outline, its strokes widened by weight. The font's ฿ and ¢ bars cross the letter's counters, which
    at label size close up into specks; the sign is drawn as the font's letter with the bar above and below it only,
    and the letter is not widened, which would close its counters too."""
    sign = next((s for s in SIGN_LETTER if s in text), None)
    if sign is None:
        return Mark([np.asarray(r) for r in _bolder(mf.CrossSection(_text_rings(text, label_h), mf.FillRule.EvenOdd),
                                                     weight).to_polygons()])
    rings = _text_rings(text.replace(sign, SIGN_LETTER[sign]), label_h)
    digits = _text_rings(text.replace(sign, ""), label_h)
    num_end = max(r[:, 0].max() for r in digits)
    b_rings = [r for r in rings if r[:, 0].min() > num_end]
    b = np.vstack(b_rings)
    (x0, y0), (x1, y1) = b.min(axis=0), b.max(axis=0)
    bar_x = x0 + {"฿": 0.45, "¢": 0.6}[sign] * (x1 - x0)   # where the font's bar sits on its letter
    w, h = SIGN_BAR, SIGN_BAR
    stubs = mf.CrossSection(
        [np.array([[bar_x - w / 2, y1 - 0.1], [bar_x + w / 2, y1 - 0.1], [bar_x + w / 2, y1 + h], [bar_x - w / 2, y1 + h]]),
         np.array([[bar_x - w / 2, y0 - h], [bar_x + w / 2, y0 - h], [bar_x + w / 2, y0 + 0.1], [bar_x - w / 2, y0 + 0.1]])])
    face = mf.CrossSection.batch_boolean(
        [_bolder(mf.CrossSection([r for r in rings if r[:, 0].max() <= num_end + 1e-6], mf.FillRule.EvenOdd), weight),
         mf.CrossSection(b_rings, mf.FillRule.EvenOdd), stubs], mf.OpType.Add)
    return Mark([np.asarray(r) for r in face.to_polygons()])


def _no_specks(face: mf.CrossSection) -> mf.CrossSection:
    """Plastic left inside a groove (a counter, such as the B's) that is too small to print is cut away."""
    def area(r):
        return 0.5 * float(np.dot(r[:, 0], np.roll(r[:, 1], -1)) - np.dot(r[:, 1], np.roll(r[:, 0], -1)))
    rings = [np.asarray(r) for r in face.to_polygons()]
    return mf.CrossSection([r for r in rings if area(r) > 0 or -area(r) > ISLAND_MIN], mf.FillRule.EvenOdd)


def _labels(cs: list[dict], shift: float = 0.0, weight: float = 0.0) -> list[tuple[list[np.ndarray], object]]:
    """Each coin's label in the middle, its top cradle's above its bottom cradle's, `shift` mm along the length
    from below the coin: positive towards the ends, negative towards the middle."""
    out, mid = [], _spine_y(cs)
    for c in cs:
        # owner: facing cradles holding the same coin share one label, centred between them
        twin = next((o for o in cs if o is not c and o["label"] == c["label"] and (o["x"] > 0) == (c["x"] > 0)), None)
        if twin is not None and c["sign"] < 0:
            continue
        label_h = c["label_h"]
        mark = _label_mark(c["label"], weight, label_h)
        scale = label_h / mark.size[1]
        x = c["x"] + shift * math.copysign(1.0, c["x"])
        y = mid if twin is not None else mid + c["sign"] * (label_h + MOTIF_MARGIN) / 2
        out.append((mark.placed(scale, x, y), mark.hull(scale, x, y)))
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
    labels = _labels(cs, size["label_shift"])
    spine_y = _spine_y(cs)
    info, front_rings = {}, ([] if bare else [r for rings, _ in labels for r in rings])
    front_region = region.difference(unary_union([h.buffer(MOTIF_MARGIN) for _, h in labels]))
    chosen = _motif(land, front)
    if chosen is not None:
        name, m = chosen
        s = _fit(m, front_region, 0, spine_y, FRONT_H)
        if s * m.size[1] < 6:
            raise ValueError("no room for the front motif; set the country's STYLE front to None (0)")
        front_rings += m.placed(s, 0, spine_y)
        info["front motif"] = f"{name}, {s * m.size[0]:.1f} x {s * m.size[1]:.1f} mm"
    back_rings = []
    chosen = _motif(land, back)
    if chosen is not None:
        name, m = chosen
        s = _fit(m, region, 0, spine_y, BACK_H)
        if s * m.size[1] < 4:
            raise ValueError("no room for the back motif; set another STYLE back")
        back_rings = m.placed(s, 0, spine_y, mirror_y=True)
        info["back motif"] = f"{name}, {s * m.size[0]:.1f} x {s * m.size[1]:.1f} mm"
        info["back size"] = (s * m.size[0], s * m.size[1])
    return front_rings, back_rings, info


def _label_shift(cs: list[dict], size: dict, placement: int) -> float | None:
    """Smallest shift towards the ends at which every label clears the cavities and slits; moved in, the labels
    leave no room for the front motif."""
    region = _keep_out(cs, size)
    shifts = [0.0] if placement == 0 else [0.5 * i for i in range(41)]
    for shift in shifts:
        if all(region.contains(hull) for _, hull in _labels(cs, shift)):
            return shift
    return None


def _facing_gap(cs: list[dict]) -> float:
    """Plastic between facing cradles: each cradle's cavity and slits against the other's."""
    def cut(c):
        return unary_union([_slit_2d(c), Point(c["x"], c["y"]).buffer(c["rc"])])
    top, bottom = [c for c in cs if c["sign"] > 0], [c for c in cs if c["sign"] < 0]
    return min(cut(a).distance(cut(b)) for a in top for b in bottom)


def layout(p: dict) -> tuple[list[dict], dict]:
    """Narrowest plate whose labels clear every cavity and slit, with room for the back motif at BACK_MIN_H."""
    chosen = _motif(country(p), BACK[int(p["back"])])
    labels_fit = False
    # a shifted label no longer sits where the facing cavities come closest, so the middle can go below 2 labels
    for step in range(-40 if int(p["labels"]) else 0, 40):
        cs, size = cradles(p, extra=0.5 * step)
        if _facing_gap(cs) < FACING_GAP:
            continue
        shift = _label_shift(cs, size, int(p["labels"]))
        labels_fit = shift is not None
        if not labels_fit:
            continue
        size["label_shift"] = shift
        if chosen is None or _fit(chosen[1], _keep_out(cs, size), 0, _spine_y(cs), BACK_H) * chosen[1].size[1] >= BACK_MIN_H:
            return cs, size
    if labels_fit:
        raise ValueError(f"no room for the back motif at {BACK_MIN_H} mm tall; set another STYLE back")
    raise ValueError("the slits leave no room for the labels; lower DEFAULTS arm_len")


def _plan(p: dict) -> tuple[list[dict], dict, list, list, dict]:
    """Everything but the solid: cradles, plate size and the recess outlines. stats() needs only this."""
    cs, size = layout(p)
    _check_layout(cs, size)
    front, back, info = recesses(cs, size, country(p), FRONT[int(p["front"])], BACK[int(p["back"])],
                                 bare=bool(p.get("bare", 0)))
    return cs, size, front, back, info


def holder(p: dict) -> tuple[mf.Manifold, list[dict], dict, dict]:
    p = _values(p)
    cs, size, front, back, info = _plan(p)
    solid = _body(cs, size)
    solid = _checked(solid - mf.Manifold.batch_boolean([_cavity(c, size) for c in cs], mf.OpType.Add))
    solid = _checked(solid + mf.Manifold.batch_boolean([_bumps(c, size) for c in cs], mf.OpType.Add))
    seps = [m for m in (_separator(c, size) for c in cs) if m is not None]
    if seps:
        solid = _checked(solid + mf.Manifold.batch_boolean(seps, mf.OpType.Add))
    slits = unary_union([_slit_2d(c) for c in cs])
    solid = _checked(solid - _to_cs(slits).extrude(size["thick"] + 2).translate([0, 0, -1]))
    solid = _round_mouths(solid, cs, size)
    cut = []
    t, weight = size["thick"], float(p["weight"])
    if front:   # labels and motif widened apart: the labels are smaller and need more
        def label_face(w):
            return mf.CrossSection([r for rings, _ in _labels(cs, size["label_shift"], w) for r in rings],
                                   mf.FillRule.EvenOdd)
        face = mf.CrossSection.batch_boolean(
            [_bolder(mf.CrossSection(front, mf.FillRule.EvenOdd) - label_face(0.0), float(p["top_weight"])),
             _no_specks(label_face(float(p["label_weight"])))], mf.OpType.Add)
        cut.append(face.extrude(RECESS + 1).translate([0, 0, t - RECESS]))
    if back:
        face = mf.CrossSection(back, mf.FillRule.EvenOdd).offset(weight, mf.JoinType.Round, circular_segments=16)
        cut.append(face.extrude(RECESS + 1).translate([0, 0, -1]))
    solid = _checked(solid - mf.Manifold.batch_boolean(cut, mf.OpType.Add))
    pieces = [s for s in solid.decompose() if s.volume() > 1.0]   # drops zero-volume slivers left by the rounding
    if len(pieces) != 1:
        raise ValueError("the holder came out in more than one piece; lower DEFAULTS arm_len")
    solid = pieces[0]
    return solid, cs, size, info


def _check_layout(cs: list[dict], size: dict) -> None:
    for c in cs:
        slit = _slit_2d(c)
        for o in cs:
            if o is not c and slit.intersects(Point(o["x"], o["y"]).buffer(o["rc"] + 1.0)):
                raise ValueError("an arm slit runs into the next cradle; lower DEFAULTS arm_len")
        if c["raise_floor"] < 0:
            raise ValueError("stack taller than the slot")


def _tested_key(coins: dict, choice) -> str:
    """test_coin: a coin's key, or 0 for the largest coin and 1 for the smallest."""
    if isinstance(choice, str):
        return choice
    return (min if int(choice) else max)(coins, key=lambda k: coins[k]["d"])


def _tested(cs: list[dict], p: dict) -> dict:
    key = _tested_key({c["key"]: dict(d=2 * c["r"]) for c in cs}, p["test_coin"])
    return next(c for c in cs if c["key"] == key)


def _test_cradle(solid: mf.Manifold, c: dict, size: dict) -> mf.Manifold:
    half = c["ro"] + 4
    y0 = c["y"] - half if c["sign"] > 0 else c["y"] - c["e"] - 2   # from behind the U out past the mouth
    block = mf.Manifold.cube([2 * half, half + c["e"] + 2, size["thick"] + 2]).translate([c["x"] - half, y0, -1])
    return _checked(solid ^ block)


# owner: the test cradle is cut from the full-height holder; 2 coins hid a lone coin tilting out of a tall slot


def test_overlaps(p: dict) -> list[float]:
    return [round(float(p["overlap"]), 2)]   # owner: one test cradle per round, not a spread


def test_pieces(p: dict) -> list[tuple[str, mf.Manifold]]:
    """The tested coin's cradle (STYLE test_coin) with no engraving, in print orientation."""
    p = _values(p)
    pieces = []
    for o in test_overlaps(p):
        q = dict(p, overlap=o, front=0, back=0, bare=1)
        if "test_rims_from" in p:
            q["rims"] = {c["key"]: c["rim"] for c in cradles(dict(q, **p["test_rims_from"]))[0]}
        q.update(p.get("test_values", {}))
        solid, cs, size, _ = holder(q)
        c = _tested(cs, p)
        cradle = _test_cradle(solid, c, size)
        pieces.append((f"test cradle {c['label']} {c['overlap']:.1f}", cradle))   # owner: no engraving on the test piece
    laid, x = [], 0.0
    for name, piece in pieces:
        lo, hi = piece.bounding_box()[:3], piece.bounding_box()[3:]
        laid.append((name, piece.translate([x - lo[0], -(lo[1] + hi[1]) / 2, 0])))
        x += hi[0] - lo[0] + 5
    return laid


def parts(p: dict) -> list[tuple[str, mf.Manifold]]:
    return [("holder", holder(p)[0])]


def build(**p):
    mesh = parts(p)[0][1].to_mesh()
    v, t = np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)
    return v, t, np.tile(GRANITE, (len(t), 1))


def stats(p):
    p = _values(p)
    cs, size, _, _, info = _plan(p)
    out = {"outside": f"{size['length']:.1f} x {size['width']:.1f} x {size['thick']:.2f} mm",
           "bed": "fits (256 x 256)" if size["length"] < 236 else "too long"}
    for c in cs:
        strain = _arm_strain(c)
        flag = "ok" if strain <= STRAIN_TARGET else f"over {STRAIN_TARGET}% target"
        out[f"{c['key']} {country(p)['unit']} x{c['n']}"] = (f"stack {c['stack']:.1f} mm, floor +{c['raise_floor']:.2f}, "
                                             f"overlap {c['overlap']:.1f} mm, gap between bumps {2 * c['mouth']:.2f} mm, "
                                             f"rim {c['rim']:.1f} mm, wall strain {strain:.2f}% ({flag})")
    out.update({k: v for k, v in info.items() if isinstance(v, str)})
    out["bump press"] = f"{float(p['preload']):.2f} mm on a seated coin, pushing it into the U"
    test = _tested(cradles(p)[0], p)
    out["test cradle"] = f"{test['overlap']:.2f} mm overlap"
    out["starting values"] = "loose_fit 0.30, hole_shrink 0.15 (not measured)"
    return out
