"""Fresh import of an NFS Heat vehicle (factory settings): its own shader profiles, runtime values and wheel rule.
blender --background --factory-startup --python-exit-code 1 --python test_heat.py -- <addon parent dir> <export dir> <out dir>
The export's parent folder is the shared parts folder (Heat's shader textures: shader-defaults).
"""
import importlib
import json
import sys
from collections import Counter
from pathlib import Path

import bpy

args = sys.argv[sys.argv.index("--") + 1:]
addon_parent, export, out_dir = Path(args[0]), Path(args[1]), Path(args[2])
out_dir.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene["ans_garage_shared_parts"] = str(export.parent)
sys.path.insert(0, str(addon_parent))
addon = importlib.import_module("ans_garage")
assert Path(addon.__file__).resolve().parent.parent == addon_parent.resolve(), addon.__file__
addon.register()
P = addon.surfaces_module().profiles_module()
checks = []
# What is left unbuilt for now, by reason (see docs/development-notes.md, NFS Heat). Anything else fails.
# The factory wheels' hidden source parts aren't on a wheel (their four mounted copies are built).
# The one permutation tie left is a hidden prop mesh (SH_MeshP_Tintable: two programs that differ in smoothness);
# a tie on a light lens (transmittance) fails.
KNOWN_GAPS = ("Permutations disagree for this vertex layout (Smoothness)", "Not mounted on an assembled wheel")


def check(name, ok, detail=None):
    checks.append({"Check": name, "Passed": bool(ok), **({"Detail": detail} if detail is not None else {})})
    print(("PASS " if ok else "FAIL ") + name + ("" if detail is None else "  " + json.dumps(detail, ensure_ascii=False)[:600]))


manifest = json.loads((export / "manifest.json").read_text(encoding="utf-8-sig"))
assembly = json.loads((export / "assembly.json").read_text(encoding="utf-8-sig"))
check("The export names its game in every document", all(
    json.loads((export / f).read_text(encoding="utf-8-sig")).get("Game") == "heat" for f in ("manifest.json", "materials.json", "assembly.json")))
status = bpy.ops.import_scene.ans_garage_vehicle(filepath=str(export / "manifest.json"))
root = next((c for c in bpy.context.scene.collection.children if c.get("unbound_assembly_path")), None)
check("Imported and assembled", status == {"FINISHED"} and root is not None, list(status))
check("The car and its collection know their game", root is not None and addon.car_game(root) == "heat"
      and any(c.name.startswith("Heat | ") for c in bpy.data.collections), root.name if root else None)
text = bpy.data.texts[root["ans_garage_report"]].as_string()
issues, unused = addon.assembly_module().findings(root)
check("Assembly without issues", issues == 0, {"Issues": issues, "Unused": unused})

# Materials: built from Heat's own profiles; the unbuilt ones only for the known reasons.
report = addon.surfaces_module().last_report()
built = [m for m in bpy.data.materials if m.get("unbound_surface_profile")]
databases = Counter(json.loads(m["unbound_surface_evidence_json"]).get("ShaderDatabaseSHA256") for m in built)
check("Materials come from NFS Heat's shader database", built and set(databases) == {P.profiles("heat")["DatabaseSHA256"]}
      and P.profiles("heat")["DatabaseSHA256"] != P.profiles("unbound")["DatabaseSHA256"], {"Built materials": len(built)})
reasons = Counter((u.get("Reason") or u.get("Issue") or "?") for u in report["Unsupported"] + report["Issues"])
unknown = {r: n for r, n in reasons.items() if not r.startswith(KNOWN_GAPS)}
check("Nothing unbuilt beyond the known gaps", not unknown, {"Unknown": unknown, "Known": {r[:60]: n for r, n in reasons.items() if r not in unknown}})
shown, done = addon.visible_surfaces(root, ttl=0.0)
check("Every visible surface built", shown and done == shown, {"Shown": shown, "Built": done})

# Grilles: NFS Heat lights them in their own programs; built from the surface values of the program's material conversion.
lit = [m for m in built if m["unbound_surface_profile"] == "unbound-compiled-forward-lit-v1"]
lit_evidence = [json.loads(m["unbound_surface_evidence_json"]) for m in lit]


def linked(material):
    """Names of the linked inputs of the material's Principled shader."""
    bsdf = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED" and n.outputs[0].is_linked)
    return {s.name for s in bsdf.inputs if s.is_linked}


check("Grilles built from their lit programs: colour, metalness, roughness, opacity and specular level",
      lit and all({"Base Color", "Metallic", "Roughness", "Alpha", "Specular IOR Level"} <= linked(m) for m in lit),
      {"Materials": len(lit), "Shaders": sorted({e["Shader"].rsplit("/", 1)[-1] for e in lit_evidence})})
unchecked = [e["EngineConstantAssumption"] for e in lit_evidence if e.get("EngineConstantAssumption", {}).get("Unchecked")]
check("Grille metalness: the engine constant taken from NFS Unbound is marked unchecked",
      unchecked and all(a["Values"] == {"cb0[1].x": 1.0} for a in unchecked)
      and "Grilles are built from the surface values" in text, {"Materials": len(unchecked)})
check("No shader group carries the other game's name", not any(
    g.name.startswith("Unbound | CS_") or g.name.startswith("Unbound | cs_") for g in bpy.data.node_groups))

# Runtime values by Heat's 32-bit parameter handles: the stock paint and the window tint from the car's data.
runtime, notes, _ = P.runtime_values(export / "assembly.json")
by_field = {v["Field"]: v for v in runtime.values()}
item = next(n["Raw"] for n in assembly["Nodes"] if n.get("Raw", {}).get("Type") == "RaceVehicleItemData")
paint = by_field.get("PaintFacingColorParameter", {})
check("Stock paint read from the vehicle item", paint.get("Value") == [item["DefaultPaint"][c] for c in "xyz"] and paint.get("Live"), paint)
tint = by_field.get("WindowTintParameter", {})
check("Window tint read as the item's number, not live", tint.get("Value") == [float(item["WindowTint"])] and not tint.get("Live"), tint)
check("Paint finish is not live (NFS Unbound's finish tables are not Heat's)", by_field.get("PaintMaterialParameter", {}).get("Live") is False)
scope = addon.car_scope(root)
group = P.runtime_group(scope, "Ext_Carpaint_Diffuse")
check("Paint colour control holds the stock colour", group is not None and all(
    abs(a - b) < 1e-6 for a, b in zip(P.runtime_rgb(group).default_value[:3], paint.get("Value", [9, 9, 9]))))
check("No paint finish control", P.runtime_group(scope, "Ext_Carpaint_Material") is None)

# Shared parts by game: Heat's shader textures are found, and none of the libraries only read for NFS Unbound.
shared = str(export.parent)
status = addon.library_status(shared, "heat")
check("Shared parts folder: NFS Heat's shader textures found", [label for label, _ in status] == ["Shader textures"]
      and all(found for _, found in status) and addon.library_folder(bpy.context, "shader", "heat"), status)
check("No tire, rim or plate library for an NFS Heat car", not any(
    addon.library_folder(bpy.context, kind, "heat") for kind in ("tire", "rim", "plate"))
    and not addon.library_folder(bpy.context, "shader", "unbound"))
notes = [text for _, _, text in addon.car_notes(bpy.context, root)]
check("The car's section says what isn't read for NFS Heat yet", any("NFS Heat: tires, rims, license plates" in n for n in notes), notes)

# What is only read for NFS Unbound stays off.
check("No dirt, dust and wet sliders", not any(prop in bpy.context.scene for _, prop, _ in P.CONDITIONS.values()))
check("License plate left as the car has it, and said so", "NFS Heat's plates aren't read yet" in text)
check("Report states what is unchecked in NFS Heat", "unchecked in NFS Heat" in text)

# Wheels: Heat's tire shader moves the other sidewall on right wheels (g_facingParam.y <= 0).
tires = [o for o in root.all_objects if o.type == "MESH" and o.get("unbound_wheel_fit_tire")]
sides = Counter()
for o in tires:
    facing = P.wheel_facing(o, assembly) or {}
    modifier = o.modifiers.get("Wheel fit")
    ids = {i.name: i.identifier for i in modifier.node_group.interface.items_tree if getattr(i, "in_out", None) == "INPUT"}
    key = ids["Tire's other sidewall (NFS Heat, right wheels)"]
    inputs = getattr(getattr(modifier, "properties", None), "inputs", None)
    other = bool(getattr(inputs, key).value) if inputs is not None else bool(modifier[key])
    sides[("Left" if facing.get("Left") else "Right", other)] += 1
check("Tires fitted: right wheels move the other sidewall, left wheels don't", tires and set(sides) == {("Left", False), ("Right", True)},
      {"%s, other sidewall %s" % k: n for k, n in sides.items()})
obj, controls = addon.animation_module().controls(root)
check("Moving parts with readable names", controls and not any("propertyinfo" in c["Label"].lower() for c in controls),
      [c["Label"] for c in controls])

bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "heat.blend"))
result = {"Version": ".".join(map(str, addon.bl_info["version"])), "Vehicle": manifest.get("Scope"), "Checks": checks,
          "Unbuilt": dict(reasons), "Passed": sum(c["Passed"] for c in checks), "Failed": sum(not c["Passed"] for c in checks)}
(out_dir / "heat.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
print("PASSED", result["Passed"], "FAILED", result["Failed"])
if result["Failed"]:
    raise SystemExit(1)
