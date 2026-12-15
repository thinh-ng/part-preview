"""Export one country's coin holder as a Bambu Studio 3MF: plate 1 the test cradle (the country's STYLE picks the
largest or smallest coin), plate 2 the holder.

Values come from the model's DEFAULTS and the country's STYLE (country=1 for Taiwan):
    python scripts/export_coin_holder.py [key=value ...]   (key=value overrides a DEFAULTS or STYLE entry)
The file layout copies what Bambu Studio itself writes; see docs/bambu-3mf.md.
"""
import json
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import pyvista as pv
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "models" / "coin_holder"))
import model  # noqa: E402

OVERRIDES = {k: float(v) for k, v in (a.split("=", 1) for a in sys.argv[1:] if "=" in a)}   # e.g. overlap=1.2
BED = 256.0
PLATE_STRIDE = BED * 1.2
OWNER_PROCESS = "0.10mm Fine X2D"             # owner's own preset, once saved in Bambu Studio
FALLBACK_PROCESS = "0.12mm High Quality @BBL X2D"   # nearest Bambu preset to 0.1 mm; layer_height overridden below
FILAMENT = "Generic PETG @BBL X2D 0.4 nozzle"   # owner: gray granite PETG, unknown brand
# Owner preference "strength where it matters": 4 walls make the flexing walls solid wall lines;
# arachne fills the narrow strips between slit and cavity without gaps. Owner: 0.1 mm layers, the model's layer grid.
PRINT_OVERRIDES = {"wall_loops": "4", "wall_generator": "arachne", "layer_height": "0.1",
                   "initial_layer_print_height": "0.1",   # owner: 0.1 mm first layer
                   "ironing_type": "topmost",   # owner: glossy top face so the matte engraved text shows on granite
                   # owner: flat rim underside on support; the support stands on the coin shelf, not the plate
                   "enable_support": "1", "support_on_build_plate_only": "0",
                   "support_remove_small_overhang": "0",   # the 1.4-2.6 mm rims count as small and lose their support
                   # owner: support straight down onto the coin shelf; tree branches reached the plate and grew pads
                   "support_type": "normal(auto)", "raft_first_layer_expansion": "0", "brim_type": "no_brim",
                   "bridge_no_support": "1",   # the bed-face letter ceilings are bridges; only the rims get support
                   # Bambu's advice for PLA support under PETG: contact with no gap, solid interlaced contact layer
                   "support_top_z_distance": "0", "support_interface_spacing": "0",
                   "support_interface_pattern": "rectilinear_interlaced", "support_interface_speed": ["50"] * 6,
                   "support_threshold_angle": "35"}
OWNER_COLOUR = ["#A6A9AA"]
SUPPORT_FILAMENT = "Generic PLA @BBL X2D 0.4 nozzle"   # owner: PLA spool on nozzle 2; PLA lets go of PETG
SUPPORT_COLOUR = "#FFFFFF"
# the slots of the X2D's nozzle variants, in Bambu Studio's order (CardShuffler_v3_Regular.3mf, 02.08.02.61)
# per-filament lists named in no preset; one entry per filament in the reference project
PER_FILAMENT = {"default_filament_colour", "enable_overhang_bridge_fan", "enable_pressure_advance",
                "first_x_layer_part_fan_speed", "ironing_fan_speed", "overhang_threshold_participating_cooling",
                "pre_start_fan_time", "pressure_advance"}
VARIANTS = ["Direct Drive Standard", "Direct Drive High Flow", "Direct Drive E3D High Flow",
            "Bowden Standard", "Bowden High Flow", "Bowden E3D High Flow"]


def resolve_preset(kind, name):
    """A Bambu Studio preset, the owner's own or a system one, with its `inherits` chain merged."""
    base = Path(os.environ.get("APPDATA", "")) / "BambuStudio"
    by_name = {}
    for path in [*(base / "system" / "BBL" / kind).rglob("*.json"), *base.glob(f"user/*/{kind}/*.json")]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        if "name" in data:
            by_name[data["name"]] = data

    def merged(n):
        data = by_name[n]
        return {**(merged(data["inherits"]) if data.get("inherits") else {}), **data}
    return merged(name) if name in by_name else None


PROCESS = OWNER_PROCESS if resolve_preset("process", OWNER_PROCESS) else FALLBACK_PROCESS


def same_value(a, b):
    def norm(v):
        if isinstance(v, list):
            return [norm(x) for x in v]
        text = str(v).strip().rstrip("%").replace("x", ",")
        try:
            return [float(x) for x in text.split(",")]
        except ValueError:
            return text
    return norm(a) == norm(b)


def with_stock_presets(settings):
    """Every setting at the stock value of the named presets. A filament list the project holds once per nozzle
    variant gets the preset's single value in every slot, so no value of the template filament survives."""
    settings["print_settings_id"] = PROCESS
    settings["filament_settings_id"] = [FILAMENT] * len(settings["filament_settings_id"])
    filament = resolve_preset("filament", FILAMENT)
    stock = {**resolve_preset("machine", settings["printer_settings_id"]), **filament,
             **resolve_preset("process", PROCESS)}
    keep = {"name", "inherits", "from", "version", "type", "instantiation", "setting_id",
            "different_settings_to_system", "print_settings_id", "printer_settings_id", "filament_settings_id"}
    replaced, skipped = 0, []
    for key, value in stock.items():
        if key in keep or key not in settings:
            continue
        current = settings[key]
        if isinstance(current, list) and not isinstance(value, list):
            value = [value]
        if isinstance(current, list) and isinstance(value, list) and len(current) != len(value):
            if key in filament and len(value) == 1:
                value = value * len(current)
            else:
                skipped.append(key)
                continue
        if isinstance(current, list) != isinstance(value, list):
            skipped.append(key)
            continue
        if current != value and not same_value(current, value):
            settings[key] = value
            replaced += 1
    settings["different_settings_to_system"] = ["", "", ""][:len(settings["different_settings_to_system"])]
    print(f"stock presets applied: {replaced} values reset; left as Bambu wrote them: {sorted(skipped)}")
    return settings, filament


def with_owner_colours(settings):
    conf = Path(os.environ.get("APPDATA", "")) / "BambuStudio" / "BambuStudio.conf"
    try:
        text = conf.read_text(encoding="utf-8")
        presets = json.loads(text[:text.rfind("# MD5 checksum")])["presets"]
    except (OSError, ValueError, KeyError):
        print("Bambu Studio config not readable; keeping the template's filament colour")
        return settings
    count = len(settings["filament_settings_id"])   # more colours than filaments crashes Bambu Studio on open
    colours = re.split("[;,]", presets["filament_colors"])[:count]
    settings["filament_colour"] = colours
    OWNER_COLOUR[0] = colours[0]
    settings["filament_multi_colour"] = re.split("[;,]", presets.get("filament_multi_colors", presets["filament_colors"]))[:count]
    settings["filament_colour_type"] = re.split("[;,]", presets.get("filament_color_types", "1"))[:count]
    print("filament colour from Bambu Studio:", colours)
    return settings


def with_print_overrides(settings):
    settings.update(PRINT_OVERRIDES)
    changed = [k for k in settings["different_settings_to_system"][0].split(";") if k]
    settings["different_settings_to_system"][0] = ";".join(sorted(set(changed) | set(PRINT_OVERRIDES)))
    return settings


def with_support_filament(settings, petg):
    """Adds the PLA as filament 2 on nozzle 2 and prints the support from it. Every per-filament list grows by one
    block (one value, or one per nozzle variant), as Bambu Studio writes a project with more filaments."""
    pla = resolve_preset("filament", SUPPORT_FILAMENT)
    for key, value in list(settings.items()):
        if not isinstance(value, list) or key.startswith("filament_mixed") or key == "filament_is_mixed":
            continue
        if not (key in petg or key in pla or key.startswith("filament_") or key in PER_FILAMENT):
            continue
        if key in ("filament_settings_id", "filament_map", "filament_nozzle_map", "filament_volume_map"):
            continue
        n = len(value)
        if key == "filament_self_index":
            block = ["2"] * n
        elif key == "filament_extruder_variant":
            settings[key] = VARIANTS * 2
            continue
        elif key in pla and isinstance(pla[key], list) and len(pla[key]) == n:
            block = list(pla[key])
        elif key in pla and isinstance(pla[key], list) and len(pla[key]) == 1:
            block = list(pla[key]) * n
        elif key in pla and not isinstance(pla[key], list):
            block = [pla[key]] * n
        else:
            block = list(value)
        settings[key] = list(value) + block
    if settings.get("filament_self_index"):
        settings["filament_self_index"] = ["1"] * len(VARIANTS) + ["2"] * len(VARIANTS)
    for key in ("filament_colour", "filament_multi_colour", "default_filament_colour"):
        if key in settings:
            settings[key] = settings[key][:1] + [SUPPORT_COLOUR]
    settings["filament_colour_type"] = settings["filament_colour_type"][:1] * 2
    settings["filament_settings_id"] = [FILAMENT, SUPPORT_FILAMENT]
    settings["filament_ids"] = [petg["filament_id"], pla["filament_id"]]   # the template carried a PLA id
    settings["filament_map"] = ["1", "2"]               # PETG on nozzle 1 (direct drive), PLA on nozzle 2
    settings["filament_map_mode"] = "Manual"
    settings["filament_nozzle_map"] = settings["filament_nozzle_map"][:1] * 2
    settings["filament_volume_map"] = settings["filament_volume_map"][:1] * 2
    # one 2 x 2 flush table per nozzle; each filament has its own nozzle, so these never run
    settings["flush_volumes_matrix"] = ["0", "280", "280", "0"] * 2
    settings["flush_volumes_vector"] = settings["flush_volumes_vector"][:1] * 4
    settings["different_settings_to_system"] = settings["different_settings_to_system"] + [""]
    # owner: a smaller prime tower. The support body prints in PETG from nozzle 1 and only its contact layers
    # (2 top, 2 bottom) in PLA, so nozzles switch on a few layers instead of every support layer; a 35 mm tower
    # (60 by default) primes the same 45 mm³ per switch in less footprint
    settings["support_filament"] = "1"
    settings["support_interface_filament"] = "2"
    settings["prime_tower_width"] = "35"
    # Bambu Studio keeps only the process values listed as changed and takes the rest from the preset
    changed = set(settings["different_settings_to_system"][0].split(";")) - {""}
    settings["different_settings_to_system"][0] = ";".join(
        sorted(changed | {"support_filament", "support_interface_filament", "prime_tower_width"}))
    return settings


def audit(settings, filament):
    """Fail if a filament value differs from the PETG preset, or a process value from stock beyond the overrides."""
    bad = []
    for key in ("filament_type", "nozzle_temperature", "nozzle_temperature_initial_layer", "hot_plate_temp",
                "textured_plate_temp", "cool_plate_temp", "fan_max_speed", "filament_max_volumetric_speed"):
        if key in filament and key in settings:
            want = filament[key] if isinstance(filament[key], list) else [filament[key]]
            have = settings[key][:max(1, len(settings[key]) // 2)] if isinstance(settings[key], list) else [settings[key]]
            if any(not same_value(h, want[0]) for h in have):
                bad.append(f"{key}: {have} != preset {want}")
    process = resolve_preset("process", PROCESS)
    for key, value in process.items():
        if key in settings and key not in PRINT_OVERRIDES and not isinstance(value, list) \
                and not isinstance(settings[key], list) and not same_value(settings[key], value) \
                and key not in {"name", "inherits", "from", "version", "type", "instantiation", "setting_id",
                                "print_settings_id"}:
            bad.append(f"{key}: {settings[key]} != stock {value}")
    if bad:
        raise SystemExit("settings audit failed:\n  " + "\n  ".join(bad))
    print("settings audit clean; changed from stock:", settings["different_settings_to_system"][0])


def mesh_of(shape):
    m = shape.to_mesh()
    # process=False: merging manifold's near-coincident vertices on the stepped edge rounding opens the mesh
    mesh = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=False)
    assert mesh.is_watertight, "mesh not watertight"
    lo, hi = mesh.bounds
    mesh.apply_translation([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    return mesh


def render_png(meshes, size, colour, plate=False):
    pv.OFF_SCREEN = True
    plotter = pv.Plotter(off_screen=True, window_size=(size, size))
    plotter.set_background("#f2f2f2")
    if plate:
        plotter.add_mesh(pv.Box(bounds=(0, BED, 0, BED, -1.5, 0)), color="#3a3a3a")
    for mesh in meshes:
        faces = np.hstack([np.full((len(mesh.faces), 1), 3), mesh.faces]).ravel()
        plotter.add_mesh(pv.PolyData(np.asarray(mesh.vertices), faces), color=colour, specular=0.2)
    plotter.view_isometric()
    plotter.camera.azimuth = -20
    plotter.camera.elevation = 10
    plotter.reset_camera()
    plotter.camera.zoom(1.15 if plate else 1.0)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "shot.png"
        plotter.screenshot(str(path))
        plotter.close()
        return path.read_bytes()


values = {**model.DEFAULTS, **OVERRIDES}
laid = model.test_pieces(values)
lo = np.min([piece.bounding_box()[:3] for _, piece in laid], axis=0)
hi = np.max([piece.bounding_box()[3:] for _, piece in laid], axis=0)
tests = []
for name, piece in laid:
    b = np.asarray(piece.bounding_box())
    centre = (b[:2] + b[3:5]) / 2 - (lo[:2] + hi[:2]) / 2
    tests.append((name, mesh_of(piece), BED / 2 + centre[0], BED / 2 + centre[1]))
holder_solid, _, _, _ = model.holder(values)
holder = [("coin holder", mesh_of(holder_solid), BED / 2, BED / 2)]
plates = [("Test", tests), ("Coin holder", holder)]   # owner: one file per country, test plate first
for _, parts in plates:
    for name, mesh, cx, cy in parts:
        lo, hi = mesh.bounds[0][:2] + [cx, cy], mesh.bounds[1][:2] + [cx, cy]
        assert lo.min() >= 10 and hi.max() <= BED - 10, f"{name} is closer than 10 mm to the plate edge"

files, items, rels, objects_cfg, plates_cfg = {}, [], [], [], []
next_id = 1
for plate_index, (plate_name, parts) in enumerate(plates):
    instances = []
    for name, mesh, cx, cy in parts:
        mesh_id, wrapper_id = next_id, next_id + 1
        next_id += 2
        vertices = "".join(f'<vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}"/>' for x, y, z in mesh.vertices)
        triangles = "".join(f'<triangle v1="{i}" v2="{j}" v3="{k}"/>' for i, j, k in mesh.faces)
        path = f"3D/Objects/object_{mesh_id}.model"
        files[path] = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                       '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
                       f'<resources><object id="{mesh_id}" type="model"><mesh><vertices>{vertices}</vertices>'
                       f'<triangles>{triangles}</triangles></mesh></object></resources><build/></model>')
        rels.append(f'<Relationship Target="/{path}" Id="rel-{len(rels) + 1}" '
                    'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
        items.append((wrapper_id, mesh_id, path, cx + plate_index * PLATE_STRIDE, cy))
        label = escape(name, {'"': "&quot;"})
        # owner: the test cradle prints without support; its top rim underside is sloped instead
        no_support = '<metadata key="enable_support" value="0"/>' if plate_name == "Test" else ''
        objects_cfg.append(f'<object id="{wrapper_id}"><metadata key="name" value="{label}"/>'
                           f'<metadata key="extruder" value="1"/>{no_support}'
                           f'<part id="{mesh_id}" subtype="normal_part"><metadata key="name" value="{label}"/>'
                           '<metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/></part></object>')
        instances.append(f'<model_instance><metadata key="object_id" value="{wrapper_id}"/>'
                         '<metadata key="instance_id" value="0"/></model_instance>')
    n = plate_index + 1
    plates_cfg.append(f'<plate><metadata key="plater_id" value="{n}"/>'
                      f'<metadata key="plater_name" value="{escape(plate_name)}"/>'
                      '<metadata key="locked" value="false"/>'
                      f'<metadata key="thumbnail_file" value="Metadata/plate_{n}.png"/>'
                      f'<metadata key="thumbnail_no_light_file" value="Metadata/plate_no_light_{n}.png"/>'
                      + "".join(instances) + "</plate>")

files["3D/3dmodel.model"] = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
    'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
    'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">'
    '<metadata name="Application">BambuStudio-02.08.02.61</metadata>'
    '<metadata name="BambuStudio:3mfVersion">1</metadata>'
    '<metadata name="Title">Coin holder</metadata><resources>'
    + "".join(f'<object id="{w}" type="model"><components><component p:path="/{path}" objectid="{m}" '
              'transform="1 0 0 0 1 0 0 0 1 0 0 0"/></components></object>' for w, m, path, _, _ in items)
    + "</resources><build>"
    + "".join(f'<item objectid="{w}" transform="1 0 0 0 1 0 0 0 1 {x:.4f} {y:.4f} 0" printable="1"/>'
              for w, _, _, x, y in items)
    + "</build></model>")
for name in ("project_settings.config", "slice_info.config"):
    files[f"Metadata/{name}"] = (HERE / f"bambu-x2d-{name}").read_text(encoding="utf-8")
settings, petg = with_stock_presets(json.loads(files["Metadata/project_settings.config"]))
settings = with_print_overrides(with_owner_colours(settings))
audit(settings, petg)
settings = with_support_filament(settings, petg)
files["Metadata/project_settings.config"] = json.dumps(settings, indent=4)
files["Metadata/filament_sequence.json"] = json.dumps(
    {f"plate_{i + 1}": {"nozzle_sequence": [], "optimal_assignment": [], "sequence": []} for i in range(len(plates))})
files["3D/_rels/3dmodel.model.rels"] = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships '
                                         'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                         + "".join(rels) + "</Relationships>")
files["Metadata/model_settings.config"] = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>'
                                            + "".join(objects_cfg) + "".join(plates_cfg) + "</config>")
for plate_index, (_, parts) in enumerate(plates):
    placed = [m.copy().apply_translation([cx, cy, 0]) for _, m, cx, cy in parts]
    picture = render_png(placed, 512, OWNER_COLOUR[0], plate=True)
    files[f"Metadata/plate_{plate_index + 1}.png"] = picture
    files[f"Metadata/plate_no_light_{plate_index + 1}.png"] = picture
    files[f"Metadata/plate_{plate_index + 1}_small.png"] = render_png(placed, 128, OWNER_COLOUR[0], plate=True)
cover = [m.copy().apply_translation([cx, cy, 0]) for _, m, cx, cy in holder]
for name, px in {"thumbnail_3mf.png": 512, "thumbnail_middle.png": 256, "thumbnail_small.png": 128}.items():
    files[f"Auxiliaries/.thumbnails/{name}"] = render_png(cover, px, OWNER_COLOUR[0])
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
files["_rels/.rels"] = (
    f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{RELS}">'
    '<Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
    f'<Relationship Target="/Auxiliaries/.thumbnails/thumbnail_3mf.png" Id="rel-2" Type="{RELS}/metadata/thumbnail"/>'
    '<Relationship Target="/Auxiliaries/.thumbnails/thumbnail_middle.png" Id="rel-4" '
    'Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-middle"/>'
    '<Relationship Target="/Auxiliaries/.thumbnails/thumbnail_small.png" Id="rel-5" '
    'Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-small"/></Relationships>')
files["[Content_Types].xml"] = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types '
                                'xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                                '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
                                '<Default Extension="png" ContentType="image/png"/>'
                                '<Default Extension="config" ContentType="text/xml"/></Types>')

land = model.country(values)["name"].lower()
suffix = "".join(f"-{k}{v:g}" for k, v in sorted(OVERRIDES.items()) if k != "country")   # the country names the file
OUT = HERE.parent / "prints" / "coin-holder" / f"coin-holder-{land}{suffix}.3mf"
OUT.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
    for name, data in files.items():
        zf.writestr(name, data)
for plate_name, parts in plates:
    for name, mesh, _, _ in parts:
        print(f"{plate_name}: {name} {mesh.extents.round(1).tolist()} mm, watertight {mesh.is_watertight}")
print("wrote", OUT)
