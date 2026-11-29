"""Drawer organizer on an 8 x 8 grid of the 350 x 360 mm drawer floor: boxes and a baseplate that holds them.

Each box stands on one foot per grid cell. The feet drop into the pockets of the baseplate, and into the rim of a
box of the same footprint, so boxes neither slide in the drawer nor off each other."""

from __future__ import annotations

import manifold3d as mf
import numpy as np

NAME = "Drawer box (8 x 8 grid)"
SHOW = ["One box", "Two stacked", "Box on baseplate", "Old box on baseplate", "Baseplate tile"]
PARAMS = [
    dict(key="cols", label="Box cells side to side", min=1, max=5, step=1, default=2),
    dict(key="rows", label="Box cells back to front", min=1, max=5, step=1, default=2),
    dict(key="height", label="Box height (mm)", min=20, max=175, step=1, default=40.0),
    dict(key="tile_cols", label="Tile cells side to side", min=1, max=5, step=1, default=4),
    dict(key="tile_rows", label="Tile cells back to front", min=1, max=5, step=1, default=4),
    dict(key="old_pockets", label="2 x 2 pockets for the old boxes", min=0, max=2, step=1, default=0,
         options=["None", "One", "Two"]),
    dict(key="show", label="Show", min=0, max=len(SHOW) - 1, step=1, default=2, options=SHOW),
]

# --- fixed values (mm); every value names its source ---
DRAWER_W = 350.0          # owner: drawer floor side to side ("35 cm", tape)
DRAWER_D = 360.0          # owner: drawer floor back to front ("36 cm", tape)
GRID = 8                  # owner: 8 x 8 grid
CELL_W = DRAWER_W / GRID  # 43.75
CELL_D = CELL_W           # owner: square cells, so a box fits either way round; leaves 10 mm at the front
GAP = 1.0                 # owner: 1 mm between neighbouring boxes (0.5 per side)
DRAWER_HEIGHTS = [50, 55, 60, 80, 85, 88, 115, 175, 180]   # owner: usable height of each drawer
WALL = 1.6                # design choice: 4 lines of 0.4 mm, stiff enough for a 175 mm tall box
FLOOR = 1.2               # design choice: 6 layers of 0.2 mm
CORNER = 4.0              # design choice: outer corner radius
STACK_CLEARANCE = 0.3     # tolerances.json loose_fit (measured: false): foot inside a rim or pocket, per side
RIM_CHAMFER = 0.6         # design choice: 45° seat inside the rim and on the pocket edges
FLARE = WALL + STACK_CLEARANCE      # feet are inset this much; the body flares out at 45° above them
FOOT = 4.0                # design choice: foot depth; Gridfinity's stacking lip is about 4.4
STACK_PITCH_LOSS = FOOT + RIM_CHAMFER + STACK_CLEARANCE   # a stacked box sinks this far into the one below
RIB_H = FOOT - STACK_CLEARANCE      # baseplate ribs clear the underside between feet
RIB_INSET = GAP / 2 + FLARE - STACK_CLEARANCE   # pocket edge from the cell line: 2.1, so 4.2 mm ribs
OLD_FLARE = FLARE         # flat-bottom boxes (the first two printed): a 1.9 mm 45° flare straight off the bed
FLAT_STACK_PITCH_LOSS = RIM_CHAMFER + STACK_CLEARANCE   # a flat-bottom box sinks this far into the one below
BED_USABLE = 256.0 - 2 * 10.0       # /printer bed 256 x 256, 10 mm from each edge
SEGMENTS = 48
SKIN = (0.87, 0.72, 0.60)
SKIN_DARK = (0.75, 0.60, 0.50)
PLATE_GREY = (0.55, 0.55, 0.58)


def _checked(solid: mf.Manifold) -> mf.Manifold:
    if solid.status() != mf.Error.NoError or solid.volume() <= 0:
        raise ValueError("geometry failed to build; change a slider")
    return solid


def _slab(width: float, depth: float, offset: float, z: float, x: float = 0, y: float = 0) -> mf.Manifold:
    """Thin rounded-rectangle slab at height z: the outline grown (or shrunk) by `offset` on each side."""
    radius = max(CORNER + offset, 0.2)
    w, d = width + 2 * offset, depth + 2 * offset
    core = mf.CrossSection.square([w - 2 * radius, d - 2 * radius], center=True)
    outline = core.offset(radius, mf.JoinType.Round, circular_segments=SEGMENTS)
    return outline.extrude(0.001).translate([x, y, z])


def _frustum(width, depth, offset0, z0, offset1, z1, x: float = 0.0, y: float = 0.0) -> mf.Manifold:
    return mf.Manifold.batch_hull([_slab(width, depth, offset0, z0, x, y),
                                   _slab(width, depth, offset1, z1 - 0.001, x, y)])


def _cells(cols: int, rows: int):
    """Centre of each grid cell of a cols x rows block centred on the origin."""
    for i in range(cols):
        for j in range(rows):
            yield (i - (cols - 1) / 2) * CELL_W, (j - (rows - 1) / 2) * CELL_D


def _union(solids: list[mf.Manifold]) -> mf.Manifold:
    return mf.Manifold.batch_boolean(solids, mf.OpType.Add)


def box(cols: int, rows: int, height: float) -> mf.Manifold:
    width, depth = cols * CELL_W - GAP, rows * CELL_D - GAP
    cw, cd = CELL_W - GAP, CELL_D - GAP
    feet = [_frustum(cw, cd, -FLARE, 0, -FLARE, FOOT, x, y) for x, y in _cells(cols, rows)]
    outer = _union(feet + [_frustum(width, depth, -FLARE, FOOT, 0, FOOT + FLARE),
                           _frustum(width, depth, 0, FOOT + FLARE, 0, height)])
    inside, base = -WALL, FOOT + FLOOR
    wells = [_frustum(cw, cd, -FLARE - WALL, FLOOR, -FLARE - WALL, base + 0.01, x, y) for x, y in _cells(cols, rows)]
    cavity = _union(wells + [
        _frustum(width, depth, inside - FLARE, base, inside, base + FLARE),
        _frustum(width, depth, inside, base + FLARE, inside, height - RIM_CHAMFER),
        _frustum(width, depth, inside, height - RIM_CHAMFER, inside + RIM_CHAMFER, height),
        _frustum(width, depth, inside + RIM_CHAMFER, height, inside + RIM_CHAMFER, height + 1)])
    return _checked(outer - cavity)


FIRST_CELL_D = DRAWER_D / GRID   # 45.0: the first two boxes were printed before the cells went square


def flat_box(cols: int, rows: int, height: float, cell_d: float = CELL_D) -> mf.Manifold:
    """Box with no feet, for drawers with no baseplate: flat bottom, 45° flare from the bed."""
    width, depth = cols * CELL_W - GAP, rows * cell_d - GAP
    outer = _frustum(width, depth, -OLD_FLARE, 0, 0, OLD_FLARE) + _frustum(width, depth, 0, OLD_FLARE, 0, height)
    inside = -WALL
    cavity = (_frustum(width, depth, inside - OLD_FLARE, FLOOR, inside, FLOOR + OLD_FLARE)
              + _frustum(width, depth, inside, FLOOR + OLD_FLARE, inside, height - RIM_CHAMFER)
              + _frustum(width, depth, inside, height - RIM_CHAMFER, inside + RIM_CHAMFER, height)
              + _frustum(width, depth, inside + RIM_CHAMFER, height, inside + RIM_CHAMFER, height + 1))
    return _checked(outer - cavity)


# An old box rests with its flare on the pocket chamfer: where the flare (inset OLD_FLARE + GAP/2 at its foot,
# 45°) meets the chamfer (inset RIB_INSET - RIM_CHAMFER at RIB_H, 45°).
OLD_BOX_SEAT = RIB_H - (OLD_FLARE + GAP / 2 - RIB_INSET + RIM_CHAMFER)


def _pocket(width: float, depth: float, x: float, y: float) -> mf.Manifold:
    """Pocket for a block of cells width x depth (cell lines), with the 45° seat chamfer at the top."""
    w, d = width - GAP, depth - GAP
    edge = GAP / 2 - RIB_INSET       # offset of the pocket wall from the box outline
    return (_frustum(w, d, edge, -1, edge, RIB_H - RIM_CHAMFER, x, y)
            + _frustum(w, d, edge, RIB_H - RIM_CHAMFER, edge + RIM_CHAMFER, RIB_H, x, y)
            + _frustum(w, d, edge + RIM_CHAMFER, RIB_H, edge + RIM_CHAMFER, RIB_H + 1, x, y))


def old_pocket_cells(tile_cols: int, tile_rows: int, count: int) -> list[tuple[int, int]]:
    """Lower-left cell of each 2 x 2 pocket for an old box: along the back of the tile, from the left."""
    spots = [(i, tile_rows - 2) for i in range(0, tile_cols - 1, 2)] if tile_rows >= 2 else []
    if count > len(spots):
        raise ValueError(f"a {tile_cols} x {tile_rows} tile has room for {len(spots)} old-box pockets")
    return spots[:count]


def tile(tile_cols: int, tile_rows: int, old_pockets: int = 0) -> mf.Manifold:
    """Open grid of ribs, one pocket per cell; the drawer floor is the pocket floor."""
    w, d = tile_cols * CELL_W, tile_rows * CELL_D
    body = mf.Manifold.cube([w, d, RIB_H], center=True).translate([0, 0, RIB_H / 2])
    merged = old_pocket_cells(tile_cols, tile_rows, old_pockets)
    covered = {(i + a, j + b) for i, j in merged for a in (0, 1) for b in (0, 1)}
    pockets = []
    for i, j in merged:
        pockets.append(_pocket(2 * CELL_W, 2 * CELL_D, (i + 1) * CELL_W - w / 2, (j + 1) * CELL_D - d / 2))
    for i in range(tile_cols):
        for j in range(tile_rows):
            if (i, j) not in covered:
                pockets.append(_pocket(CELL_W, CELL_D, (i + 0.5) * CELL_W - w / 2, (j + 0.5) * CELL_D - d / 2))
    return _checked(body - _union(pockets))


def check(cols: int, rows: int, height: float) -> None:
    width, depth = cols * CELL_W - GAP, rows * CELL_D - GAP
    if width > BED_USABLE or depth > BED_USABLE:
        raise ValueError(f"{width:.0f} x {depth:.0f} mm does not fit the bed; use 5 cells or fewer per side")
    if height < FOOT + FLOOR + FLARE + RIM_CHAMFER + FOOT + 3:
        raise ValueError("box too low for its feet, floor, flare and rim; raise the height")


def check_tile(tile_cols: int, tile_rows: int) -> None:
    if tile_cols * CELL_W > BED_USABLE or tile_rows * CELL_D > BED_USABLE:
        raise ValueError("tile does not fit the bed; use 5 cells or fewer per side")


def parts(p: dict) -> list[tuple[str, mf.Manifold]]:
    cols, rows, height = int(p["cols"]), int(p["rows"]), float(p["height"])
    tc, tr, old = int(p["tile_cols"]), int(p["tile_rows"]), int(p["old_pockets"])
    show = SHOW[int(p["show"])]
    check(cols, rows, height)
    check_tile(tc, tr)
    if show == "One box":
        return [("box", box(cols, rows, height))]
    if show == "Two stacked":
        one = box(cols, rows, height)
        return [("box", one), ("box stacked", one.translate([0, 0, height - STACK_PITCH_LOSS]))]
    plate = tile(tc, tr, old)
    w, d = tc * CELL_W, tr * CELL_D
    if show == "Baseplate tile":
        return [("baseplate tile", plate)]
    if show == "Box on baseplate":
        if cols > tc or rows > tr:
            raise ValueError("box is larger than the tile; enlarge the tile to show it")
        x, y = cols * CELL_W / 2 - w / 2, rows * CELL_D / 2 - d / 2
        return [("baseplate tile", plate), ("box", box(cols, rows, height).translate([x, y, 0]))]
    spots = old_pocket_cells(tc, tr, max(old, 1))
    plate = tile(tc, tr, max(old, 1))
    i, j = spots[0]
    x, y = (i + 1) * CELL_W - w / 2, (j + 1) * CELL_D - d / 2
    return [("baseplate tile", plate), ("old box", flat_box(2, 2, height).translate([x, y, OLD_BOX_SEAT]))]


def build(**p):
    verts, tris, cols_out, offset = [], [], [], 0
    for name, solid in parts(p):
        mesh = solid.to_mesh()
        v, t = np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)
        verts.append(v)
        tris.append(t + offset)
        colour = PLATE_GREY if name == "baseplate tile" else SKIN_DARK if name == "box stacked" else SKIN
        cols_out.append(np.tile(colour, (len(t), 1)))
        offset += len(v)
    return np.vstack(verts), np.vstack(tris), np.vstack(cols_out)


def stats(p):
    cols, rows, height = int(p["cols"]), int(p["rows"]), float(p["height"])
    tc, tr = int(p["tile_cols"]), int(p["tile_rows"])
    width, depth = cols * CELL_W - GAP, rows * CELL_D - GAP
    stacked = 2 * height - STACK_PITCH_LOSS
    return {
        "box outside": f"{width:.1f} x {depth:.1f} x {height:.0f} mm",
        "box inside above the feet": f"{width - 2 * WALL:.1f} x {depth - 2 * WALL:.1f} x {height - FOOT - FLOOR:.1f} mm",
        "fits drawers (one box)": ", ".join(str(h) for h in DRAWER_HEIGHTS if h >= height + 2) or "none",
        "two stacked": f"{stacked:.1f} mm; fits " + (", ".join(str(h) for h in DRAWER_HEIGHTS if h >= stacked + 2) or "none"),
        "baseplate tile": f"{tc * CELL_W:.1f} x {tr * CELL_D:.1f} x {RIB_H:.1f} mm",
        "old box sits": f"{OLD_BOX_SEAT:.1f} mm above the drawer floor, on the pocket chamfer",
    }
