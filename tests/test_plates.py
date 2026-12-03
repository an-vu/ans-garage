"""License plate library and plate text on a freshly imported car (factory settings).
blender --background --factory-startup --python-exit-code 1 --python test_plates.py -- <addon parent dir> <export dir> <plate library dir> <out dir>
"""
import importlib
import json
import sys
from pathlib import Path

import bpy

args = sys.argv[sys.argv.index("--") + 1:]
addon_parent, export, library, out_dir = Path(args[0]), Path(args[1]), Path(args[2]), Path(args[3])
out_dir.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene["ans_garage_shared_parts"] = str(Path(args[1]).parent)  # the test exports folder: shader textures and libraries
sys.path.insert(0, str(addon_parent))
addon = importlib.import_module("ans_garage")
addon.register()
checks = []


def check(name, ok, detail=None):
    checks.append({"Check": name, "Passed": bool(ok), **({"Detail": detail} if detail is not None else {})})
    print(("PASS " if ok else "FAIL ") + name + ("" if detail is None else "  " + json.dumps(detail, ensure_ascii=False)[:600]))


P = addon.plates_module()
index = P.load_index(library)
keys = [p["Key"] for p in index["Plates"]]
groups = {}
for p in index["Plates"]:
    groups[p["Group"]] = groups.get(p["Group"], 0) + 1
check("Plate library: 50 US states and the chosen extras", groups.get("US states") == 51 and "newjersey" in keys
      and not any(k.startswith(("animated", "nfs", "infinity")) for k in keys), groups)

frames = {f["Key"]: f for f in index.get("Frames", [])}
check("Library: Simple and Palifornia plates, An's eight frames",
      {"simple", "deluxe"} <= set(keys) and sorted(frames) == sorted(["none", "simple", "illest", "meanstreets", "shirtstuckedin",
                                                                       "germanautomotive", "mostwanted", "underground"]),
      {"Common": [p["Label"] for p in index["Plates"] if p["Group"] == "Common"], "Frames": [f["Label"] for f in frames.values()]})

bpy.context.scene["ans_garage_shared_parts"] = str(library.parent)
addon.import_manifest(str(export / "manifest.json"))
root = next(c for c in bpy.context.scene.collection.children if c.get("unbound_assembly_path"))
# The libraries sit side by side, as Frosty's Export shared parts... writes them: one shared folder finds them all.
status = addon.library_status(str(library.parent), "unbound")
bpy.context.scene["ans_garage_shared_parts"] = str(library.parent)
check("Shared parts folder: tires, rims, plates and frames found by themselves",
      all(found for _, found in status) and addon.library_folder(bpy.context, "plate", "unbound") == str(library), status)
slots = P.plate_slots(root)
check("Car has license plate slots", len(slots) > 0, len(slots))


def plate_state():
    """{(object, slot): (built, plate textures, text values)} of every plate slot."""
    state = {}
    for o, i in slots:
        m = o.material_slots[i].material
        built = bool(m and m.get("unbound_surface_profile"))
        images = set()
        if m and m.node_tree:
            for g in P._addon().surfaces_module().profiles_module().group_nodes(m.node_tree):
                if g.type == "TEX_IMAGE" and g.image and "licenseplate_" in g.image.name.lower():
                    images.add(g.image.name.lower())
        evidence = json.loads(m.get("unbound_surface_evidence_json", "{}")) if m else {}
        text = [a["Value"] for a in evidence.get("Parameters", evidence.get("AppliedParameters", []))
                if isinstance(a, dict) and a.get("Parameter", "").startswith("Ext_LicensePlateText")]
        state[(o.name, i)] = (built, sorted(images), text)
    return state


def text_overrides(o):
    """The plate text parameters set on a plate part (its other parameter overrides left out)."""
    return {k: v for k, v in json.loads(o.get("unbound_parameter_overrides_json", "{}")).items() if k.startswith("Ext_LicensePlateText")}


def frame_images():
    """{(object, slot): frame textures} of every plate slot (image nodes in use; the source material's own texture nodes
    stay in the material, unconnected, for reference)."""
    out = {}
    for o, i in slots:
        m = o.material_slots[i].material
        names = set()
        if m and m.node_tree:
            for g in P._addon().surfaces_module().profiles_module().group_nodes(m.node_tree):
                if g.type == "TEX_IMAGE" and g.image and "frame" in g.image.name.lower() and any(x.is_linked for x in g.outputs):
                    names.add(g.image.name.lower())
        out[(o.name, i)] = sorted(names)
    return out


def plate_samples(o, i, texture):
    """How many image nodes of a plate slot read the given texture (the text colour is a second read of it)."""
    m = o.material_slots[i].material
    return sum(1 for g in P._addon().surfaces_module().profiles_module().group_nodes(m.node_tree)
               if g.type == "TEX_IMAGE" and g.image and texture in g.image.name.lower() and any(x.is_linked for x in g.outputs))


report_name = addon.surfaces_module().last_report()
stock = plate_state()
check("Every plate slot built", all(s[0] for s in stock.values()), sum(s[0] for s in stock.values()))
game = P.game_stock(root)
# What each game sells its cars with: NFS Unbound the Lakeshore plate and "NFS"; NFS Heat its plate item 12, whose picture
# is the Florida plate, and "HEAT". The picture is recorded by exports since 1.6.0.
car_game = addon.car_game(root)
SOLD = {"unbound": ("lakeshore", "lakeshore", "NFS"), "heat": ("12", "florida", "HEAT")}[car_game]
check("The car as the game sells it: %s plate, no frame item, text %s" % (SOLD[1].capitalize(), SOLD[2]),
      (game["Plate"], game["Frame"], game["Text"]) == (SOLD[0], None, SOLD[2])
      and (P.stock_plate(root, index) or {}).get("Key") == SOLD[1], game)
check("Imported with the game's plate (not the mesh's placeholder), no frame, the game's text",
      all("licenseplate_%s_d.dds" % SOLD[1] in s[1] for s in stock.values())
      and all(json.loads(o["unbound_texture_overrides_json"]).get("Ext_T_Frame_Diffuse", "").endswith("no_frame_11_d") for o, _ in slots)
      and not any("blackframe01" in n for v in frame_images().values() for n in v)
      and root.get("ans_garage_plate_text") == SOLD[2],
      {"Plates": sorted({tuple(s[1]) for s in stock.values()}), "Frames": sorted({tuple(v) for v in frame_images().values()}),
       "Text": root.get("ans_garage_plate_text")})
blank = P._addon().surfaces_module().profiles_module().plate_text_values("")
check("Default plate text is blank (cell 36 everywhere)", blank == {"Ext_LicensePlateText1": [36.0] * 4,
                                                                   "Ext_LicensePlateText2": [36.0] * 3})
values = P._addon().surfaces_module().profiles_module().plate_text_values("an5 grg")
check("Typed text maps to the plate font cells", values == {"Ext_LicensePlateText1": [10.0, 23.0, 5.0, 36.0],
                                                            "Ext_LicensePlateText2": [16.0, 27.0, 16.0]}, values)

ok = bpy.ops.object.ans_garage_plate_text(root=root.name, text="an5 grg") == {"FINISHED"}
after_text = plate_state()
check("Plate text applied and rebuilt", ok and root.get("ans_garage_plate_text") == "AN5 GRG"
      and all(s[0] for s in after_text.values())
      and all(text_overrides(o) == values for o, _ in slots), root.get("ans_garage_plate_text"))

ok = bpy.ops.object.ans_garage_plate(root=root.name, plate="california") == {"FINISHED"}
cal = plate_state()
check("California on every plate", ok and all(s[0] and "licenseplate_california_d.dds" in s[1] for s in cal.values()),
      sorted({tuple(s[1]) for s in cal.values()}))
check("Plate text kept when the background changes", all(text_overrides(o) == values for o, _ in slots))

ok = bpy.ops.object.ans_garage_plate(root=root.name, plate="japanese01") == {"FINISHED"}
jp = plate_state()
check("Japanese plate on every plate", ok and all("licenseplate_japanese01_d.dds" in s[1] and
                                                  "licenseplate_california_d.dds" not in s[1] for s in jp.values()))

if P.takes_text_colour(root):
    # NFS Heat's plate shader has a text colour parameter: set to the texel NFS Unbound's shader reads it from.
    colour = P.text_colour(library, next(p["Texture"] for p in index["Plates"] if p["Key"] == "japanese01"))
    check("Plate text colour set from the plate's own picture (the shader's TextColor parameter)",
          len(colour) == 3 and all(json.loads(o["unbound_parameter_overrides_json"]).get("TextColor") == colour for o, _ in slots),
          [round(c, 4) for c in colour])
else:
    check("Plate text colour read from the plate's own texture, as in the game (a second read of it)",
          all(plate_samples(o, i, "licenseplate_japanese01_d") >= 2 for o, i in slots),
          [plate_samples(o, i, "licenseplate_japanese01_d") for o, i in slots])

stock_frames = frame_images()
ok = bpy.ops.object.ans_garage_plate_frame(root=root.name, frame="simple", pick=False) == {"FINISHED"}
simple = frame_images()
check("Simple frame on every plate", ok and all(any("simple_01_d" in n for n in v) and not any("blackframe01" in n for n in v)
                                                 for v in simple.values()), sorted({tuple(v) for v in simple.values()}))
ok = bpy.ops.object.ans_garage_plate_frame(root=root.name, frame="germanautomotive", pick=False) == {"FINISHED"}
check("German Automotive frame on every plate", ok and all(any("vol6_01" in n for n in v) for v in frame_images().values())
      and all(s[0] for s in plate_state().values()))
ok = bpy.ops.object.ans_garage_plate_frame(root=root.name, frame="Stock", pick=False) == {"FINISHED"}
check("Stock brings the game's frame back (none)", ok and frame_images() == stock_frames and root.get("ans_garage_plate_frame") == "Stock",
      sorted({tuple(v) for v in frame_images().values()}))

ok = bpy.ops.object.ans_garage_plate(root=root.name, plate="Stock") == {"FINISHED"}
back = plate_state()
check("Stock brings the game's plate back", ok and root.get("ans_garage_plate") == "Stock"
      and all(s[1] == stock[k][1] for k, s in back.items()))
check("The car's surface report stays current (plate rebuilds don't replace it)",
      addon.surfaces_module().last_report() is report_name)

result = {"Version": ".".join(map(str, addon.bl_info["version"])), "Checks": checks,
          "Passed": sum(c["Passed"] for c in checks), "Failed": sum(not c["Passed"] for c in checks)}
(out_dir / "plates.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
print("PASSED", result["Passed"], "FAILED", result["Failed"])
if result["Failed"]:
    raise SystemExit(1)
