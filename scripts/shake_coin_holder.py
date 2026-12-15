"""Shake one coin holder cradle with loose coins in MuJoCo and count how often a coin escapes.

The cradle is built from rigid primitives taken from the model's cradle sizes: walls, rims, the two mouth
bumps and the separator bumps. Walls do not flex, so a coin escapes only if it gets past the bumps without
spreading them, by tilting. That is the failure this checks; it says nothing about the snap force.

    python scripts/shake_coin_holder.py country=2 coin=1 coins=1 trials=40
    python scripts/shake_coin_holder.py country=2 coin=1 coins=1 separator=0     # the cradle without separator
    python scripts/shake_coin_holder.py country=2 coin=1 coins=1 view=1 slow=3   # watch, 3x slower than real
"""

import math
import sys
from pathlib import Path

import mujoco
import mujoco.viewer
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "models" / "coin_holder"))
import model  # noqa: E402

ARGS = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
MM = 0.001
COIN_DENSITY = 8000.0     # kg/m³, brass and cupronickel are 8.4-8.9; steel-core coins are lighter
FRICTION = float(ARGS.get("friction", 0.25))  # matched to the printed USA holder: a lone 1¢ in its 10.0 mm slot
                                               # fell out 3 of 8 hard shakes, a lone 25¢ none, as in the owner's hand
SECONDS = float(ARGS.get("seconds", 6))
SHAKE_MM = float(ARGS.get("shake_mm", 30))   # peak travel per axis
SHAKE_DEG = float(ARGS.get("shake_deg", 150))  # peak turn: the holder ends up on its side and upside down
SEGMENTS = 48
RAMP = 1.0                # s
WALL = 3.0                # mm
E_PETG = 2780              # MPa, strength-check materials.json petg_basic modulus_xy (the wall bends in the layer plane)
BUMP_MASS = 0.0002        # kg: about a third of the flexing wall's plastic moves with the bump
BUMP_PLAY = 0.05          # mm: rigid bumps that touch the seated coin would clamp it solid, the print's wall gives


def cradle(country: int, key: str) -> tuple[dict, dict]:
    p = model._values(dict(country=country))
    cs, size = model.layout(p)
    return next(c for c in cs if c["key"] == key), size


def box(name, pos, half, quat=(1, 0, 0, 0)):
    return (f'<geom name="{name}" type="box" pos="{pos[0]} {pos[1]} {pos[2]}" '
            f'size="{half[0]} {half[1]} {half[2]}" quat="{quat[0]} {quat[1]} {quat[2]} {quat[3]}"/>')


def wall_stiffness(c: dict) -> float:
    """N/m at the bump: a cantilever wall with the rims riding on it, 3·E·I / L³, as the model's _snap ranks them."""
    return 3 * E_PETG * model._wall_section(c)[1] / c["arm_len"] ** 3 * 1000 * float(ARGS.get("stiff", 1))


def band(prefix, z, h, r_in, r_out, c):
    """A flat ring band from r_in to r_out at height z, round the back half and along the channel to the mouth."""
    out = []
    mid, half_w = (r_in + r_out) / 2, (r_out - r_in) / 2
    for i in range(SEGMENTS):   # back half circle, y <= 0
        a = math.pi + math.pi * (i + 0.5) / SEGMENTS
        half_len = mid * math.pi / SEGMENTS / 2 * 1.15
        q = (math.cos(a / 2), 0, 0, math.sin(a / 2))
        out.append(box(f"{prefix}{i}", (mid * math.cos(a) * MM, mid * math.sin(a) * MM, (z + h / 2) * MM),
                       (half_w * MM, half_len * MM, h / 2 * MM), q))
    for hand in (1, -1):   # along the channel to the edge
        out.append(box(f"{prefix}s{hand}", (hand * mid * MM, c["e"] / 2 * MM, (z + h / 2) * MM),
                       (half_w * MM, c["e"] / 2 * MM, h / 2 * MM)))
    return out


def scene(c: dict, size: dict, coins: int, separator: bool, upper: bool) -> str:
    r, rc, rl, t = c["r"], c["rc"], c["rl"], c["t"]
    floor, slot = 0.0, size["slot"]
    g = []
    w = WALL   # thicker than the print, outward only, so a hard shake can't push a coin through
    g += band("floor", floor - w, w, rl, rc + w, c)
    g += band("ceil", slot, w, rl, rc + w, c)
    g += band("wall", floor - w, slot + 2 * w, rc, rc + w, c)
    # the mouth bumps, full height, each on a spring with its flexing wall's stiffness: they give outward and spring
    # back, never inward. They sit just clear of a seated coin; the print's preload is left out.
    by = math.sqrt((r + model.BUMP_R) ** 2 - c["bx"] ** 2) - model.RADIAL_CLEAR + BUMP_PLAY
    k = wall_stiffness(dict(c, stack_slot=slot))
    damp = 2 * math.sqrt(k * BUMP_MASS) * 0.3
    for hand in (1, -1):
        g.append(f'<body name="bumpbody{hand}" pos="{hand * c["bx"] * MM} {by * MM} {slot / 2 * MM}">'
                 f'<joint name="flex{hand}" type="slide" axis="{hand} 0 0" stiffness="{k}" damping="{damp}" '
                 f'limited="true" range="0 0.003"/>'
                 f'<geom name="bump{hand}" type="cylinder" size="{model.BUMP_R * MM} {slot / 2 * MM}" mass="{BUMP_MASS}" '
                 f'rgba=".85 .3 .3 .8"/></body>')
    sep_z = c.get("sep_z") if separator else None
    if sep_z is not None:   # the separator bumps round the wall
        reach = rc - (r - model.SEP_REACH)
        for i, deg in enumerate(model.SEP_ANGLES):
            a = math.radians(deg)
            mid = rc - reach / 2
            g.append(box(f"sep{i}", (mid * math.cos(a) * MM, mid * math.sin(a) * MM, (sep_z + model.SEP_T / 2) * MM),
                         (reach / 2 * MM, model.SEP_TAB / 2 * MM, model.SEP_T / 2 * MM),
                         (math.cos(a / 2), 0, 0, math.sin(a / 2))))
    z0 = (sep_z + model.SEP_T) if (sep_z is not None and upper) else floor
    bodies = []
    for i in range(coins):
        z = z0 + t / 2 + i * t + 0.01
        bodies.append(f'<body name="coin{i}" pos="0 {-model.RADIAL_CLEAR * MM} {z * MM}"><freejoint/>'
                      f'<geom type="cylinder" size="{r * MM} {t / 2 * MM}" density="{COIN_DENSITY}" group="1" rgba=".8 .6 .2 1"/>'
                      f'</body>')
    return f"""<mujoco>
  <size memory="200M"/>
  <option timestep="0.0001" gravity="0 0 -9.81" integrator="implicitfast" cone="elliptic" noslip_iterations="5">
    <flag multiccd="enable"/>
  </option>
  <default><geom density="200000" friction="{FRICTION} 0.005 0.0001" solref="0.0005 1" solimp="0.99 0.999 0.00005" rgba=".6 .6 .65 .5"/></default>
  <worldbody>
    <light pos="0 0 0.3"/>
    <body name="target" mocap="true"/>
    <body name="holder"><freejoint/>{''.join(g)}</body>
    {''.join(bodies)}
  </worldbody>
  <equality><weld body1="target" body2="holder" solref="0.0005 1"/></equality>
</mujoco>"""


def shake(rng):
    """A random smooth shake: three sines per axis for travel and for turn."""
    f = rng.uniform(1.0, float(ARGS.get("hz", 5)), (6, 3))   # a hand or a pocket while walking, not a paint mixer
    ph = rng.uniform(0, 2 * math.pi, (6, 3))
    amp = rng.uniform(0.3, 1.0, (6, 3))

    def at(time):
        ramp = min(1.0, time / RAMP) ** 2   # from rest, so the holder never jumps away from the coins
        s = ramp * (amp * (np.sin(2 * math.pi * f * time + ph) - np.sin(ph))).sum(axis=1) / 3
        pos = s[:3] * SHAKE_MM * MM
        rot = s[3:] * math.radians(SHAKE_DEG)
        quat = np.zeros(4)
        mujoco.mju_axisAngle2Quat(quat, rot / (np.linalg.norm(rot) + 1e-12), np.linalg.norm(rot))
        return pos, quat
    return at


def escaped(data, m, c, size, coins) -> bool:
    """A coin is out when its centre leaves the cradle: past the mouth or above or below the plate."""
    hid = m.body("holder").id   # the hand moves the target; the holder follows it with real velocity, so contacts hold
    hpos, hquat = data.xpos[hid], data.xquat[hid]
    inv = np.zeros(4)
    mujoco.mju_negQuat(inv, hquat)
    for i in range(coins):
        local = np.zeros(3)
        mujoco.mju_rotVecQuat(local, data.xpos[m.body(f"coin{i}").id] - hpos, inv)
        x, y, z = local / MM
        if y > c["e"] + c["r"] * 0.6 or z < -3 or z > size["slot"] + 3 or math.hypot(x, min(y, 0)) > c["rc"] + 3:
            return True
    return False


SETTLE = 0.3   # s at rest before the shake starts


def holder_at(path, time):
    return path(time - SETTLE) if time > SETTLE else (np.zeros(3), np.array([1.0, 0, 0, 0]))


def trial(xml, c, size, coins, seed) -> bool:
    m = mujoco.MjModel.from_xml_string(xml)
    data = mujoco.MjData(m)
    path = shake(np.random.default_rng(seed))
    for k in range(int((SETTLE + SECONDS) / m.opt.timestep)):
        data.mocap_pos[0], data.mocap_quat[0] = holder_at(path, k * m.opt.timestep)
        mujoco.mj_step(m, data)
        if k % 100 == 0 and escaped(data, m, c, size, coins):
            return True
    return False


def watch(xml, c, size, coins, slow: float, seed: int = 0) -> None:
    """Plays shakes one after another in a window, `slow` times slower than real, until the window is closed.
    Space pauses and resumes; R replays the current shake from the start."""
    import time as clock
    m = mujoco.MjModel.from_xml_string(xml)
    data = mujoco.MjData(m)
    paused, replay = [False], [False]

    def on_key(key: int) -> None:
        if key == 32:   # space
            paused[0] = not paused[0]
        elif key == 82:   # R
            replay[0] = True

    with mujoco.viewer.launch_passive(m, data, key_callback=on_key) as viewer:
        viewer.cam.distance, viewer.cam.elevation, viewer.cam.azimuth = 0.09, -35, 90
        while viewer.is_running():
            mujoco.mj_resetData(m, data)
            path = shake(np.random.default_rng(seed))
            start, lost_at = clock.perf_counter(), None
            for k in range(int((SETTLE + SECONDS) / m.opt.timestep)):
                sim_time = k * m.opt.timestep
                data.mocap_pos[0], data.mocap_quat[0] = holder_at(path, sim_time)
                while paused[0] and viewer.is_running():
                    pause_start = clock.perf_counter()
                    viewer.sync()
                    clock.sleep(0.03)
                    start += clock.perf_counter() - pause_start
                mujoco.mj_step(m, data)
                if k % 100 == 0:
                    if lost_at is None and escaped(data, m, c, size, coins):
                        lost_at = sim_time
                        print(f"shake {seed}: coin out at {sim_time:.2f} s")
                    viewer.cam.lookat[:] = data.xpos[m.body("holder").id]
                    viewer.sync()
                    wait = sim_time * slow - (clock.perf_counter() - start)
                    if wait > 0:
                        clock.sleep(wait)
                if replay[0] or not viewer.is_running() or (lost_at is not None and sim_time > lost_at + 1.5):
                    break
            if replay[0]:
                replay[0], paused[0] = False, False
                continue
            if lost_at is None:
                print(f"shake {seed}: held")
            seed += 1


def main():
    if "reach" in ARGS:   # try another separator reach over the coin, mm
        model.SEP_REACH = float(ARGS["reach"])
    if "angles" in ARGS:   # try other separator bump positions, e.g. angles=0,180,225,270,315
        model.SEP_ANGLES = tuple(float(x) for x in ARGS["angles"].split(","))
    country = int(ARGS.get("country", 2))
    c, size = cradle(country, ARGS.get("coin", "1"))
    if "slot" in ARGS:   # another slot height, e.g. slot=10.0 for the printed USA holder
        size = dict(size, slot=float(ARGS["slot"]))
    coins = int(ARGS.get("coins", 1))
    separator = ARGS.get("separator", "1") != "0"
    upper = ARGS.get("part", "lower") == "upper"
    trials = int(ARGS.get("trials", 40))
    xml = scene(c, size, coins, separator, upper)
    if ARGS.get("view") == "1":
        watch(xml, c, size, coins, float(ARGS.get("slow", 2)), int(ARGS.get("seed", 0)))
        return
    out = sum(trial(xml, c, size, coins, seed) for seed in range(trials))
    sep = f"separator bumps at {c['sep_z']:.1f} mm, angles {model.SEP_ANGLES}" if separator and c.get("sep_z") is not None else "no separator"
    print(f"{model.COUNTRY[country]} {c['label']}: {coins} coin(s), slot {size['slot']:.1f} mm, {sep}, "
          f"{'upper' if upper else 'lower'} part: {out}/{trials} shakes lost a coin")


if __name__ == "__main__":
    main()
