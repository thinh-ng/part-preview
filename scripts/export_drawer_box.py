"""Export flat-bottom drawer boxes as one Bambu Studio 3MF, one plate per group of boxes.

Boxes are given as COLSxROWSxHEIGHT (add 'r' to turn one 90° on the plate, 'o' for the first 43.75 x 45 mm
cells instead of square ones); ',' between boxes in a row,
';' between rows on a plate, '/' between plates:
    python scripts/export_drawer_box.py "2x4x45,2x4x45,1x4x45;1x1x45,1x1x45" [out-name]
The file layout copies what Bambu Studio itself writes; see docs/bambu-3mf.md.
"""
import json
import math
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import pyvista as pv
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "models" / "drawer_box"))
import model  # noqa: E402
from print_checks import require_no_overhang_contacts  # noqa: E402

SPEC = sys.argv[1] if len(sys.argv) > 1 else "2x2x45,2x2x45"
OUT = HERE.parent / "prints" / "drawer-boxes" / f"{sys.argv[2] if len(sys.argv) > 2 else 'drawer-boxes'}.3mf"
BED = 256.0
PLATE_STRIDE = BED * 1.2
GAP = 5.0


OWNER_COLOUR = ["#A6A9AA"]


def with_owner_colours(settings_text):
    """Use the filament colours selected in the owner's Bambu Studio, so opening the file doesn't replace them."""
    import os
    conf = Path(os.environ.get("APPDATA", "")) / "BambuStudio" / "BambuStudio.conf"
    try:
        text = conf.read_text(encoding="utf-8")
        presets = json.loads(text[:text.rfind("# MD5 checksum")])["presets"]
    except (OSError, ValueError, KeyError):
        print("Bambu Studio config not readable; keeping the template's filament colour")
        return settings_text
    settings = json.loads(settings_text)
    # One entry per filament of the template; more colours than filaments crashes Bambu Studio on open.
    count = len(settings["filament_settings_id"])
    colours = re.split("[;,]", presets["filament_colors"])[:count]
    settings["filament_colour"] = colours
    OWNER_COLOUR[0] = colours[0]
    settings["filament_multi_colour"] = re.split("[;,]", presets.get("filament_multi_colors", presets["filament_colors"]))[:count]
    settings["filament_colour_type"] = re.split("[;,]", presets.get("filament_color_types", "1"))[:count]
    print("filament colour from Bambu Studio:", colours)
    return json.dumps(settings, indent=4)


def resolve_system_preset(kind, name):
    """A Bambu Studio system preset with its `inherits` chain merged, read from the owner's install."""
    import os
    root = Path(os.environ.get("APPDATA", "")) / "BambuStudio" / "system" / "BBL" / kind
    by_name = {}
    for path in root.rglob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        if "name" in data:
            by_name[data["name"]] = data

    def merged(n):
        data = by_name[n]
        return {**(merged(data["inherits"]) if data.get("inherits") else {}), **data}
    return merged(name)


def same_value(a, b):
    """True when two setting values differ only in how they are written ("100%" and "100", "1" and "1.0",
    "0.3,0.5" and "0.3x0.5"). Keeping the template's spelling keeps the file in the form Bambu Studio wrote."""
    def norm(v):
        if isinstance(v, list):
            return [norm(x) for x in v]
        text = str(v).strip().rstrip("%").replace("x", ",")
        try:
            return [float(x) for x in text.split(",")]
        except ValueError:
            return text
    return norm(a) == norm(b)


# Owner: thickest stock layer for the 0.4 nozzle, for speed; these boxes have no fine detail.
PROCESS = "0.24mm Standard @BBL X2D"


def with_stock_presets(settings_text):
    """Reset every setting to the stock value of the presets this file names, so nothing a template project
    changed (or an older Bambu Studio profile froze in) carries into the export. Lists Bambu expands per
    nozzle variant keep their length; only same-shaped values are replaced."""
    settings = json.loads(settings_text)
    settings["print_settings_id"] = PROCESS
    stock = {}
    stock.update(resolve_system_preset("machine", settings["printer_settings_id"]))
    stock.update(resolve_system_preset("filament", settings["filament_settings_id"][0]))
    stock.update(resolve_system_preset("process", settings["print_settings_id"]))
    keep = {"name", "inherits", "from", "version", "type", "instantiation", "setting_id", "filament_id",
            "different_settings_to_system", "print_settings_id", "printer_settings_id", "filament_settings_id"}
    replaced = 0
    for key, value in stock.items():
        if key in keep or key not in settings:
            continue
        current = settings[key]
        if isinstance(current, list) and not isinstance(value, list):
            value = [value]
        if isinstance(current, list) != isinstance(value, list) or (
                isinstance(current, list) and len(current) != len(value)):
            continue   # Bambu expands some lists per nozzle variant itself; leave those as it wrote them
        if current != value and not same_value(current, value):
            settings[key] = value
            replaced += 1
    settings["different_settings_to_system"] = ["", "", ""][:len(settings["different_settings_to_system"])]
    print(f"stock presets applied: {replaced} values reset to the installed system presets")
    return json.dumps(settings, indent=4)


# Changes from stock 0.20mm Standard: 4 wall loops make the 1.6 mm walls solid lines with no sparse fill between;
# arachne fills the 45° stacking flare and rim chamfer, where the wall changes thickness, without gaps.
PRINT_OVERRIDES = {"wall_loops": "4", "wall_generator": "arachne"}


def with_print_overrides(settings_text):
    """Apply PRINT_OVERRIDES and list them as changed, so Bambu Studio marks them like hand-made edits."""
    settings = json.loads(settings_text)
    settings.update(PRINT_OVERRIDES)
    changed = [k for k in settings["different_settings_to_system"][0].split(";") if k]
    settings["different_settings_to_system"][0] = ";".join(sorted(set(changed) | set(PRINT_OVERRIDES)))
    return json.dumps(settings, indent=4)


def render_png(meshes, size, colour, plate=False):
    """PNG bytes of meshes seen from the front-left; `plate` draws the build plate under them."""
    import tempfile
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


def mesh_in_place(shape):
    m = shape.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=True)


def mesh_of(shape, flip=False):
    m = shape.to_mesh()
    mesh = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=True)
    if flip:  # clip: flat top on the bed, legs up
        mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
    assert mesh.is_watertight
    lo, hi = mesh.bounds
    mesh.apply_translation([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])  # centred, on z=0
    return mesh


def rows_on_plate(rows):
    """Lay each row of parts left to right, rows front to back, the whole block centred on the plate."""
    widths = [sum(m.extents[0] for _, m in r) + GAP * (len(r) - 1) for r in rows]
    depths = [max(m.extents[1] for _, m in r) for r in rows]
    total_depth = sum(depths) + GAP * (len(rows) - 1)
    assert max(widths) <= BED - 20 and total_depth <= BED - 20,         f"{max(widths):.0f} x {total_depth:.0f} mm does not fit the plate with 10 mm margins"
    placed, y = [], (BED + total_depth) / 2
    for r, width, depth in zip(rows, widths, depths):
        x = (BED - width) / 2
        for name, mesh in r:
            placed.append((name, mesh, x + mesh.extents[0] / 2, y - depth / 2))
            x += mesh.extents[0] + GAP
        y -= depth + GAP
    return placed


def parse(item):
    """COLSxROWSxHEIGHT, with trailing 'r' (turned 90° on the plate) and 'o' (first-print cells) flags."""
    item = item.strip().lower()
    turned, first = "r" in item, "o" in item
    cols, rows, height = item.rstrip("ro").split("x")
    return int(cols), int(rows), float(height), turned, first


def cell_d(first):
    return model.FIRST_CELL_D if first else model.CELL_D


def box_mesh(c, r, h, turned, first):
    mesh = mesh_of(model.flat_box(c, r, h, cell_d(first)))
    if turned:
        mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1]))
        lo, hi = mesh.bounds
        mesh.apply_translation([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    return mesh


plates = []
for plate_spec in SPEC.split("/"):
    rows, names = [], []
    for row_spec in plate_spec.split(";"):
        boxes = [parse(s) for s in row_spec.split(",") if s.strip()]
        for c, r, h, _, _ in boxes:
            model.check(c, r, h)
        rows.append([(f"box {c}x{r} h{h:g}", box_mesh(c, r, h, t, f)) for c, r, h, t, f in boxes])
        names += [n for n, _ in rows[-1]]
    plates.append((", ".join(names), rows_on_plate(rows)))

print("overhang check (each box with a copy stacked on it):")
for c, r, h, _, f in {parse(s) for p in SPEC.split("/") for rs in p.split(";") for s in rs.split(",") if s.strip()}:
    lower = model.flat_box(c, r, h, cell_d(f))
    require_no_overhang_contacts({"lower": mesh_in_place(lower),
                                  "upper": mesh_in_place(lower.translate([0, 0, h - model.FLAT_STACK_PITCH_LOSS]))})
COLUMNS = math.ceil(math.sqrt(len(plates)))

FLAT_ROOF_LIMIT = 250.0   # mm²; one flat downward-facing area larger than this gets support


def needs_support(mesh):
    """Area of the largest flat roof (facing straight down, above the bed) if it calls for support, else 0.

    The parts print in their only usable orientation (open side up), so a large flat roof is supported
    rather than rotated away; support stands on the bed only, never on the part.
    """
    down = np.where((mesh.face_normals[:, 2] < -0.95) & (mesh.triangles_center[:, 2] > 0.3))[0]
    if len(down) == 0:
        return 0.0
    roofs = mesh.submesh([down], append=True).split(only_watertight=False)
    largest = max(r.area for r in roofs)
    return largest if largest > FLAT_ROOF_LIMIT else 0.0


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
        col, plate_row = plate_index % COLUMNS, plate_index // COLUMNS
        items.append((wrapper_id, mesh_id, path, cx + col * PLATE_STRIDE, cy - plate_row * PLATE_STRIDE))
        label = escape(name, {'"': "&quot;"})
        support = needs_support(mesh)
        if support:
            print(f"  support on (build plate only) for {name}: {support:.0f} mm² of flat roof")
        support_cfg = ('<metadata key="enable_support" value="1"/>'
                       '<metadata key="support_on_build_plate_only" value="1"/>') if support else ''
        objects_cfg.append(f'<object id="{wrapper_id}"><metadata key="name" value="{label}"/>'
                           f'<metadata key="extruder" value="1"/>{support_cfg}'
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

main = ('<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
        'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
        'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">'
        '<metadata name="Application">BambuStudio-02.08.02.61</metadata>'
        '<metadata name="BambuStudio:3mfVersion">1</metadata>'
        '<metadata name="Title">Drawer boxes</metadata><resources>'
        + "".join(f'<object id="{w}" type="model"><components><component p:path="/{path}" objectid="{m}" '
                  'transform="1 0 0 0 1 0 0 0 1 0 0 0"/></components></object>' for w, m, path, _, _ in items)
        + "</resources><build>"
        + "".join(f'<item objectid="{w}" transform="1 0 0 0 1 0 0 0 1 {x:.4f} {y:.4f} 0" printable="1"/>'
                  for w, _, _, x, y in items)
        + "</build></model>")
files["3D/3dmodel.model"] = main
# Bambu Studio rejects a Bambu-tagged 3MF without its project settings ("invalid config"); these come from an
# X2D project saved by Bambu Studio 02.08 (0.20mm Standard, Generic PLA).
for name in ("project_settings.config", "slice_info.config"):
    files[f"Metadata/{name}"] = (HERE / f"bambu-x2d-{name}").read_text(encoding="utf-8")
files["Metadata/project_settings.config"] = with_print_overrides(with_owner_colours(with_stock_presets(files["Metadata/project_settings.config"])))
files["Metadata/filament_sequence.json"] = json.dumps(
    {f"plate_{i + 1}": {"nozzle_sequence": [], "optimal_assignment": [], "sequence": []} for i in range(len(plates))})
files["3D/_rels/3dmodel.model.rels"] = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships '
                                         'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                         + "".join(rels) + "</Relationships>")
files["Metadata/model_settings.config"] = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>'
                                            + "".join(objects_cfg) + "".join(plates_cfg) + "</config>")
# Previews: one picture per plate for Bambu Studio's plate list, and a cover of the assembled box.
for plate_index, (_, parts) in enumerate(plates):
    placed = [m.copy().apply_translation([cx, cy, 0]) for _, m, cx, cy in parts]
    picture = render_png(placed, 512, OWNER_COLOUR[0], plate=True)
    files[f"Metadata/plate_{plate_index + 1}.png"] = picture
    files[f"Metadata/plate_no_light_{plate_index + 1}.png"] = picture
    files[f"Metadata/plate_{plate_index + 1}_small.png"] = render_png(placed, 128, OWNER_COLOUR[0], plate=True)
assembled = [m.copy().apply_translation([cx, cy, 0]) for _, m, cx, cy in plates[0][1]]
for name, size in {"thumbnail_3mf.png": 512, "thumbnail_middle.png": 256, "thumbnail_small.png": 128}.items():
    files[f"Auxiliaries/.thumbnails/{name}"] = render_png(assembled, size, OWNER_COLOUR[0])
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

OUT.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
    for name, text in files.items():
        zf.writestr(name, text)
for plate_name, parts in plates:
    print(plate_name)
    for name, mesh, cx, cy in parts:
        print(f"  {name}: {mesh.extents.round(1).tolist()} mm at x {cx - mesh.extents[0] / 2:.1f}..{cx + mesh.extents[0] / 2:.1f}, "
              f"y {cy - mesh.extents[1] / 2:.1f}..{cy + mesh.extents[1] / 2:.1f}")
print("wrote", OUT)
