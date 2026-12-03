"""Build the install packages into <release_dir>/<add-on version>/ (outside the repository).

usage: python tools/package_release.py [--profiles <unbound|heat> <profiles-agnostic.json>]... [--out <folder>]
  AnsGarage-Blender-<version>.zip    Blender add-on (Install from Disk)
  AnsGarage-Frosty-<version>.zip     Frosty plugin (bin\\ must be built first with build.ps1)
--profiles re-packs blender/ans_garage/<game>_shader_profiles.json.gz from a new compile_all.py output first.
--out writes the packages into another folder (tools/install.ps1: a test install never replaces a release's ZIPs).
"""
import gzip
import hashlib
import re
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
from settings import path as setting  # noqa: E402

addon = REPO / "blender" / "ans_garage"
frosty = REPO / "frosty" / "AnsGarage"
for i, arg in enumerate(sys.argv):
    if arg == "--profiles":
        game, src = sys.argv[i + 1], Path(sys.argv[i + 2])
        if game not in ("unbound", "heat"):
            raise SystemExit("--profiles <unbound|heat> <profiles-agnostic.json>")
        # No time in the gzip header: the same profiles give the same file (no change to commit when nothing changed).
        (addon / (game + "_shader_profiles.json.gz")).write_bytes(gzip.compress(src.read_bytes(), 9, mtime=0))
version = ".".join(map(str, eval(re.search(r'"version": (\([^)]*\))', (addon / "__init__.py").read_text()).group(1))))
plugin_version = re.search(r'const string Version = "(\d+\.\d+\.\d+)"', (frosty / "src" / "Core.cs").read_text()).group(1)
out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else setting("release_dir") / version
out.mkdir(parents=True, exist_ok=True)

with zipfile.ZipFile(out / ("AnsGarage-Blender-%s.zip" % version), "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(addon.iterdir()):
        if f.is_file() and f.suffix in (".py", ".json", ".gz", ".txt"):
            z.write(f, "ans_garage/" + f.name)
dll = frosty / "bin" / "AnsGarage.dll"
if not dll.is_file():
    raise SystemExit("Build the Frosty plugin first: frosty/AnsGarage/build.ps1")
with zipfile.ZipFile(out / ("AnsGarage-Frosty-%s.zip" % plugin_version), "w", zipfile.ZIP_DEFLATED) as z:
    for f in [dll] + sorted(frosty.glob("*ShaderDefaults.json")) + [frosty / "README.md", frosty / "CHANGELOG.md"]:
        z.write(f, f.name)
for f in sorted(out.glob("*.zip")):
    print(f.name, f.stat().st_size, hashlib.sha256(f.read_bytes()).hexdigest()[:16])
