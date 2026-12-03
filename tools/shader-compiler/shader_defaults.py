"""The textures a game's vehicle shaders read by default: the list An's Garage for Frosty exports as shader textures.

usage: shader_defaults.py <profiles-agnostic.json> <out: frosty/AnsGarage/<Game>ShaderDefaults.json>
Asset names only, from the compiled profiles' texture slots.
"""
import json
import sys
from pathlib import Path

profiles = json.loads(Path(sys.argv[1]).read_text())["Profiles"]
assets = {slot["DefaultAsset"] for p in profiles.values() for e in p["Entries"] for slot in e["Slots"].values()
          if slot.get("DefaultAsset")}
Path(sys.argv[2]).write_text(json.dumps(sorted(assets, key=str.lower), indent=1))
print(len(assets), "textures")
