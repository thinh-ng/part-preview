"""Drawer organizer box on an 8 x 8 grid of the 350 x 360 mm drawer floor. Boxes of the same footprint stack:
a 45° flare at the bottom of each box seats on a 45° chamfer inside the rim of the box below."""

from __future__ import annotations

import manifold3d as mf
import numpy as np

NAME = "Drawer box (8 x 8 grid)"
PARAMS = [
    dict(key="cols", label="Cells side to side", min=1, max=5, step=1, default=2),
    dict(key="rows", label="Cells back to front", min=1, max=5, step=1, default=2),
    dict(key="height", label="Height (mm)", min=15, max=175, step=1, default=40.0),
    dict(key="stack", label="Show", min=0, max=1, step=1, default=1, options=["One box", "Two stacked"]),
]

# --- fixed values (mm); every value names its source ---
DRAWER_W = 350.0          # owner: drawer floor side to side ("35 cm", tape)
DRAWER_D = 360.0          # owner: drawer floor back to front ("36 cm", tape)
GRID = 8                  # owner: 8 x 8 grid
CELL_W = DRAWER_W / GRID  # 43.75
CELL_D = DRAWER_D / GRID  # 45.0
GAP = 1.0                 # owner: 1 mm between neighbouring boxes (0.5 per side)
DRAWER_HEIGHTS = [50, 55, 60, 80, 85, 88, 115, 175, 180]   # owner: usable height of each drawer
WALL = 1.6                # design choice: 4 lines of 0.4 mm, stiff enough for a 175 mm tall box
FLOOR = 1.2               # design choice: 6 layers of 0.2 mm
CORNER = 4.0              # design choice: outer corner radius
STACK_CLEARANCE = 0.3     # tolerances.json loose_fit (measured: false): flare inside the rim below, per side
RIM_CHAMFER = 0.6         # design choice: 45° seat inside the rim that the flare of the box above rests on
FLARE = WALL + STACK_CLEARANCE      # bottom is inset this much and flares out at 45° over the same height
STACK_PITCH_LOSS = RIM_CHAMFER + STACK_CLEARANCE   # a stacked box sinks this far into the one below
BED_USABLE = 256.0 - 2 * 10.0       # /printer bed 256 x 256, 10 mm from each edge
SEGMENTS = 48
SKIN = (0.87, 0.72, 0.60)
SKIN_DARK = (0.75, 0.60, 0.50)


def _checked(solid: mf.Manifold) -> mf.Manifold:
    if solid.status() != mf.Error.NoError or solid.volume() <= 0:
        raise ValueError("geometry failed to build; change a slider")
    return solid


def _slab(width: float, depth: float, offset: float, z: float) -> mf.Manifold:
    """Thin rounded-rectangle slab at height z: the box outline grown (or shrunk) by `offset` on each side."""
    radius = max(CORNER + offset, 0.2)
    w, d = width + 2 * offset, depth + 2 * offset
    core = mf.CrossSection.square([w - 2 * radius, d - 2 * radius], center=True)
    outline = core.offset(radius, mf.JoinType.Round, circular_segments=SEGMENTS)
    return outline.extrude(0.001).translate([0, 0, z])


def _frustum(width, depth, offset0, z0, offset1, z1) -> mf.Manifold:
    return mf.Manifold.batch_hull([_slab(width, depth, offset0, z0), _slab(width, depth, offset1, z1 - 0.001)])


def box(cols: int, rows: int, height: float) -> mf.Manifold:
    width, depth = cols * CELL_W - GAP, rows * CELL_D - GAP
    outer = _frustum(width, depth, -FLARE, 0, 0, FLARE) + _frustum(width, depth, 0, FLARE, 0, height)
    inside = -WALL
    cavity = (_frustum(width, depth, inside - FLARE, FLOOR, inside, FLOOR + FLARE)
              + _frustum(width, depth, inside, FLOOR + FLARE, inside, height - RIM_CHAMFER)
              + _frustum(width, depth, inside, height - RIM_CHAMFER, inside + RIM_CHAMFER, height)
              + _frustum(width, depth, inside + RIM_CHAMFER, height, inside + RIM_CHAMFER, height + 1))
    return _checked(outer - cavity)


def check(cols: int, rows: int, height: float) -> None:
    width, depth = cols * CELL_W - GAP, rows * CELL_D - GAP
    if width > BED_USABLE or depth > BED_USABLE:
        raise ValueError(f"{width:.0f} x {depth:.0f} mm does not fit the bed; use 5 cells or fewer per side")
    if height < FLOOR + FLARE + RIM_CHAMFER + 5:
        raise ValueError("box too low for its floor, flare and rim; raise the height")


def parts(p: dict) -> list[tuple[str, mf.Manifold]]:
    cols, rows, height = int(p["cols"]), int(p["rows"]), float(p["height"])
    check(cols, rows, height)
    one = box(cols, rows, height)
    result = [("box", one)]
    if int(p.get("stack", 0)) == 1:
        result.append(("box stacked", one.translate([0, 0, height - STACK_PITCH_LOSS])))
    return result


def build(cols, rows, height, stack):
    verts, tris, cols_out, offset = [], [], [], 0
    for i, (_, solid) in enumerate(parts(dict(cols=cols, rows=rows, height=height, stack=stack))):
        mesh = solid.to_mesh()
        v, t = np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)
        verts.append(v)
        tris.append(t + offset)
        cols_out.append(np.tile(SKIN if i == 0 else SKIN_DARK, (len(t), 1)))
        offset += len(v)
    return np.vstack(verts), np.vstack(tris), np.vstack(cols_out)


def stats(p):
    cols, rows, height = int(p["cols"]), int(p["rows"]), float(p["height"])
    width, depth = cols * CELL_W - GAP, rows * CELL_D - GAP
    stacked = 2 * height - STACK_PITCH_LOSS
    return {
        "outside": f"{width:.1f} x {depth:.1f} x {height:.0f} mm",
        "inside at the rim": f"{width - 2 * WALL:.1f} x {depth - 2 * WALL:.1f} x {height - FLOOR:.1f} mm",
        "fits drawers (one box)": ", ".join(str(h) for h in DRAWER_HEIGHTS if h >= height + 2) or "none",
        "two stacked": f"{stacked:.1f} mm; fits " + (", ".join(str(h) for h in DRAWER_HEIGHTS if h >= stacked + 2) or "none"),
    }
