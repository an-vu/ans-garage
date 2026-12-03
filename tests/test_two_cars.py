"""Two cars in one scene: the second import leaves the first car alone, and each car is built from its own parts only.
The Murciélago and the Diablo share tire, brake disc and caliper meshes (same mesh Ids). The first car gets a library rim
before the second is imported, so a part library is in the scene too.
blender --background --factory-startup --python-exit-code 1 --python test_two_cars.py -- <addon parent dir> <export dir> <second export dir> <out dir>
"""
import importlib
import json
import re
import sys
from pathlib import Path

import bpy
import numpy as np

args = sys.argv[sys.argv.index("--") + 1:]
addon_parent, first, second, out_dir = Path(args[0]), Path(args[1]), Path(args[2]), Path(args[3])
out_dir.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene["ans_garage_shared_parts"] = str(first.parent)  # the test exports folder: shader textures and libraries
sys.path.insert(0, str(addon_parent))
addon = importlib.import_module("ans_garage")
addon.register()
P = addon.surfaces_module().profiles_module()
rims, anim = addon.rims_module(), addon.animation_module()
checks = []


def check(name, ok, detail=None):
    checks.append({"Check": name, "Passed": bool(ok), **({"Detail": detail} if detail is not None else {})})
    print(("PASS " if ok else "FAIL ") + name + ("" if detail is None else "  " + json.dumps(detail, ensure_ascii=False)[:600]))


def car(export):
    return next(c for c in bpy.context.scene.collection.children if c.get("unbound_assembly_path")
                and Path(c["unbound_assembly_path"]).parent == export.resolve())


def own_slots(root):
    """Material slots the car's report should count: every occupied slot of its own parts (a part with a face index
    out of range counts once, as the report does)."""
    n = 0
    for o in root.all_objects:
        if o.type != "MESH" or not o.get("unbound_mesh_id"):
            continue
        idx = np.empty(len(o.data.polygons), np.int32)
        o.data.polygons.foreach_get("material_index", idx)
        used = set(np.unique(idx).tolist())
        inside = {i for i in used if i < len(o.material_slots)}
        n += len(inside) + (1 if used - inside else 0)
    return n


def report_slots(root):
    m = re.search(r"\d+ of (\d+) material slots built", bpy.data.texts[root["ans_garage_report"]].as_string())
    return int(m.group(1)) if m else None


def sources(root):
    lib = next(c for c in root.children if c.name.split(".")[0] == "Source geometry (preserved)")
    return [o for o in lib.all_objects if o.get("unbound_mesh_id")]


def doubled(root, meshids):
    """Placed copies of the shared meshes (tires, brake discs, calipers: they stay whole in their instance) whose object
    count differs from the car's own source objects for that mesh. Body parts are spread over option collections, so
    only the shared meshes are counted."""
    count = {}
    for o in sources(root):
        count[o["unbound_mesh_id"]] = count.get(o["unbound_mesh_id"], 0) + 1
    bad = {}
    for inst in [c for c in root.children_recursive if c.get("unbound_instance_key")]:
        meshid = json.loads(inst["unbound_instance_key"])[0]
        if meshid not in meshids:
            continue
        copies = sum(1 for o in inst.all_objects if o.get("unbound_mesh_id") == meshid)
        if copies != count.get(meshid, 0):
            bad[inst.name] = [copies, count.get(meshid, 0)]
    return bad


addon.import_manifest(str(first / "manifest.json"))
a = car(first)
check("First car: its report counts its own material slots", report_slots(a) == own_slots(a), [report_slots(a), own_slots(a)])
rim_folder = addon.library_folder(bpy.context, "rim", "unbound")
rim = rims.rim_names(rims.load_index(rim_folder))[0]
notes = rims.apply_rim(a, rim, rim_folder)
library = bpy.data.collections.get(rims.LIBRARY)
check("A library rim on the first car (rim library in the scene)", library is not None and a.get("ans_garage_rim") == rim,
      {"Rim": rim, "Notes": notes})
before = {o.name for o in a.all_objects}
library_before = {o.name for o in library.all_objects}

addon.import_manifest(str(second / "manifest.json"))
b = car(second)
roots = [c for c in bpy.context.scene.collection.children if c.get("unbound_assembly_path")]
check("Two cars imported", len(roots) == 2 and addon.car_scope(a) != addon.car_scope(b), [addon.car_scope(r) for r in roots])
shared = {o["unbound_mesh_id"] for o in sources(a)} & {o["unbound_mesh_id"] for o in sources(b)}
check("The two cars share meshes (what this test is about)", len(shared) >= 4, len(shared))
check("The second import leaves the first car as it was", {o.name for o in a.all_objects} == before,
      {"Added": sorted({o.name for o in a.all_objects} - before)[:6], "Gone": sorted(before - {o.name for o in a.all_objects})[:6]})
check("The second import leaves the rim library as it was", {o.name for o in library.all_objects} == library_before,
      len({o.name for o in library.all_objects}))
check("Each car's source geometry holds its own parts only",
      all(o.get("unbound_car_scope") == addon.car_scope(r) for r in (a, b) for o in sources(r)),
      {r.name: sorted({o.get("unbound_car_scope", "?") for o in sources(r)}) for r in (a, b)})
placed = sum(1 for r in (a, b) for c in r.children_recursive
             if c.get("unbound_instance_key") and json.loads(c["unbound_instance_key"])[0] in shared)
check("No shared tire, brake disc or caliper is doubled", placed and not doubled(a, shared) and not doubled(b, shared),
      {"Placed": placed, "First": dict(list(doubled(a, shared).items())[:4]), "Second": dict(list(doubled(b, shared).items())[:4])})
check("Second car: its report counts its own material slots, not the first car's", report_slots(b) == own_slots(b),
      [report_slots(b), own_slots(b), own_slots(a)])
texts = sorted(t.name for t in bpy.data.texts if t.name.startswith("An's Garage report"))
check("One report per car, none for the part libraries", len(texts) == 2, texts)

# Runtime controls are per export folder, by full path: two exports with the same folder name are two cars.
check("Cars are told apart by export folder, not its name", P.car_key(Path("x") / "murcielago") != P.car_key(Path("y") / "murcielago"))

# Moving parts: recorded as the object, so renaming it keeps the sliders; a second build is refused.
ctrl, controls = anim.controls(a)
if ctrl is not None:
    ctrl.name = "Renamed by the user"
    check("Renaming the moving-parts object keeps the sliders", anim.controls(a)[0] == ctrl and anim.controls(a)[1] == controls,
          len(anim.controls(a)[1]))
    try:
        anim.build(a)
        refused = False
    except ValueError:
        refused = True
    check("Moving parts can't be added a second time", refused)
else:
    check("First car has moving parts", False)

# The plate's back-to-Stock button resets without opening the search.
plate_folder = addon.library_folder(bpy.context, "plate", "unbound")
key = addon.plate_index(plate_folder)["Plates"][0]["Key"]
addon.plates_module().apply_plate(a, key, plate_folder)
status = bpy.ops.object.ans_garage_plate("INVOKE_DEFAULT", root=a.name, plate="Stock", pick=False)
check("The plate's Stock button puts the stock plate back", status == {"FINISHED"} and a.get("ans_garage_plate") == "Stock",
      [list(status), a.get("ans_garage_plate")])

# Stock rims when the export folder has moved: refused with a reason, nothing claimed.
path = a["unbound_assembly_path"]
a["unbound_assembly_path"] = str(Path(path).parent.with_name("moved-away") / "assembly.json")
try:
    rims.apply_rim(a, rims.STOCK, rim_folder)
    refused = False
except FileNotFoundError:
    refused = True
a["unbound_assembly_path"] = path
check("Stock rims after the export moved are refused, the rims kept", refused and a.get("ans_garage_rim") == rim,
      a.get("ans_garage_rim"))

result = {"Version": ".".join(map(str, addon.bl_info["version"])), "Checks": checks,
          "Passed": sum(c["Passed"] for c in checks), "Failed": sum(not c["Passed"] for c in checks)}
(out_dir / "two-cars.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
print("PASSED", result["Passed"], "FAILED", result["Failed"])
if result["Failed"]:
    raise SystemExit(1)
