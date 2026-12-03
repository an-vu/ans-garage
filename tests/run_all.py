"""Run the Blender test suite with paths from settings.json.

usage: python tests/run_all.py [full|quick] [--jobs N] [test ...]
  test: existing, fresh, nodes, tires, plates, conditions, paint, twocars, liveries, rims, tires:heat, rims:heat and plates:heat (the one
        part library on an NFS Heat car: the same tests), static, heat, vehicle:<export folder name>,
        vehicle:heat/<export folder name> (an NFS Heat car: the same vehicle test)
  (no tests)  every test: existing, fresh, nodes, tires, plates, conditions, paint, twocars, liveries, rims, static, heat (an NFS Heat
              car, when <exports_dir>/heat/audi-s5 is exported) and each vehicle in VEHICLES and HEAT_VEHICLES that is exported
  quick       nodes and vehicle:murcielago only
  full        run even tests whose inputs have not changed since they last passed
  --jobs N    Blender processes at once (default 12: on a 14-core laptop the run then takes as long as its longest test)

A test is skipped when its inputs are unchanged since it last passed: the test script, the add-on files it uses, its data
files, every file in the folders it reads (the cars' exports and the shared parts: names, sizes and times) and the
Blender version. Fingerprints are kept in <validation_dir>/latest/test-state.json. A test that runs longer than
TIMEOUT seconds fails. "fresh" rebuilds the install ZIP first
(tools/package_release.py). Needs (in test_data_dir): input-merci-tires-0.5.0.blend, Murcielago-Export,
Murcielago-Export-bare. Results go to <validation_dir>/latest.
Manual tools in this folder (not run here): render_views.py (studio renders of an assembled car), DialogShot.cs
(screenshots of the Frosty plugin's dialogs).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
ADDON = REPO / "blender" / "ans_garage"
sys.path.insert(0, str(REPO / "tools"))
from settings import path as setting  # noqa: E402

BLENDER = str(setting("blender_exe"))
DATA = setting("test_data_dir")
EXPORTS = setting("exports_dir")
OUT = setting("validation_dir") / "latest"
STATE = OUT / "test-state.json"
VERSION = ".".join(map(str, eval(re.search(r'"version": (\([^)]*\))', (ADDON / "__init__.py").read_text()).group(1))))
VEHICLES = ["murcielago", "bmw-m3e46", "chiron-sport", "mclaren-p1", "diablo-sv", "taycan", "integra", "audi-s5", "evija",
            "ford-gt", "bmw-m1"]
QUICK = ["nodes", "vehicle:murcielago"]
# NFS Heat exports: <exports_dir>/heat/<car> next to Heat's shader textures (<exports_dir>/heat/shader-defaults).
HEAT = EXPORTS / "heat"
HEAT_VEHICLE = "audi-s5"
HEAT_VEHICLES = ["audi-s5", "ford-gt", "mclaren-p1", "diablo-sv", "murcielago", "bmw-m3e46"]
EXPORT_FILES = ("manifest.json", "assembly.json", "materials.json")
# The shared parts in the exports folder (the tests set it as the shared parts folder).
LIBRARIES = ("shader-defaults", "tire-library", "rim-library", "plate-library")
LIBRARY_OF = {"tires": "tire-library", "rims": "rim-library", "plates": "plate-library"}
LIBRARY_INDEX = {"tires": "tires.json", "rims": "rims.json", "plates": "plates.json"}
TIMEOUT = 1200
# Add-on files each test exercises (the whole add-on where it imports a car).
USES = {"nodes": ["profiles.py", "materials.py", "games.py", "unbound_shader_profiles.json.gz"]}


def addon_files(test):
    names = USES.get(test.split(":")[0])
    return [ADDON / n for n in names] if names else sorted(p for p in ADDON.iterdir() if p.is_file() and p.suffix in (".py", ".json", ".gz", ".txt"))


def folders(test):
    """Folders a test reads beyond its data files: the cars' exports and the shared parts."""
    if test in ("existing", "nodes"):
        return [DATA / "Murcielago-Export"]
    if test == "fresh":
        return [DATA / "Murcielago-Export", DATA / "Murcielago-Export-bare"]
    if test == "heat":
        return [HEAT / HEAT_VEHICLE, HEAT / "shader-defaults"]
    if test in ("rims:heat", "tires:heat", "plates:heat"):
        return [HEAT / HEAT_VEHICLE, HEAT / "shader-defaults"] + [EXPORTS / l for l in LIBRARIES]
    if test.startswith("vehicle:heat/"):
        return [EXPORTS / test.split(":", 1)[1], HEAT / "shader-defaults"]
    cars = (["murcielago", "diablo-sv"] if test in ("paint", "twocars")
            else [test.split(":", 1)[1]] if test.startswith("vehicle:") else ["murcielago"])
    return [EXPORTS / c for c in cars] + [EXPORTS / l for l in LIBRARIES]


_STAMPS = {}


def folder_stamp(folder):
    """Every file under a folder by relative path, size and modification time (a re-export changes them)."""
    if folder not in _STAMPS:
        h = hashlib.sha256()
        for base, _, files in sorted(os.walk(folder)):
            for name in sorted(files):
                st = os.stat(os.path.join(base, name))
                h.update(("%s|%d|%d\n" % (os.path.relpath(os.path.join(base, name), folder), st.st_size, st.st_mtime_ns)).encode())
        _STAMPS[folder] = h.hexdigest()
    return _STAMPS[folder]


_BLENDER_VERSION = []


def blender_version():
    if not _BLENDER_VERSION:
        out = subprocess.run([BLENDER, "--version"], capture_output=True, text=True, timeout=120).stdout
        _BLENDER_VERSION.append(out.strip().splitlines()[0] if out.strip() else "unknown")
    return _BLENDER_VERSION[0]


def plan(test):
    """(script, Blender arguments, data files) of one test."""
    if test == "existing":
        script = "test_existing_full.py"
        args = [str(OUT / "work-existing.blend"), "--python", str(HERE / script), "--", str(REPO / "blender"),
                str(DATA / "Murcielago-Export" / "materials.json"), str(OUT)]
        data = [DATA / "input-merci-tires-0.5.0.blend", DATA / "Murcielago-Export" / "materials.json"]
    elif test == "fresh":
        script = "test_fresh.py"
        zipfile = setting("release_dir") / VERSION / ("AnsGarage-Blender-%s.zip" % VERSION)
        args = ["--python", str(HERE / script), "--", str(zipfile), str(OUT / "zip-test"),
                str(DATA / "Murcielago-Export"), str(DATA / "Murcielago-Export-bare"), str(OUT)]
        data = ([DATA / x / f for x in ("Murcielago-Export", "Murcielago-Export-bare") for f in EXPORT_FILES]
                + [REPO / "tools" / "package_release.py"])
    elif test == "nodes":
        script = "test_node_compiler.py"
        args = ["--python", str(HERE / script), "--", str(ADDON), str(DATA / "Murcielago-Export" / "materials.json"),
                str(OUT / "node-compiler.json")]
        data = [DATA / "Murcielago-Export" / "materials.json"]
    elif test == "tires":
        script = "test_tires.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(EXPORTS / "murcielago"),
                str(EXPORTS / "tire-library"), str(OUT / "tires")]
        data = [EXPORTS / "murcielago" / f for f in EXPORT_FILES] + [EXPORTS / "tire-library" / "tires.json"]
    elif test == "tires:heat":
        script = "test_tires.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(HEAT / HEAT_VEHICLE), str(EXPORTS / "tire-library"),
                str(OUT / "tires-heat")]
        data = [HEAT / HEAT_VEHICLE / f for f in EXPORT_FILES] + [EXPORTS / "tire-library" / "tires.json"]
    elif test == "plates":
        script = "test_plates.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(EXPORTS / "murcielago"),
                str(EXPORTS / "plate-library"), str(OUT / "plates")]
        data = [EXPORTS / "murcielago" / f for f in EXPORT_FILES] + [EXPORTS / "plate-library" / "plates.json"]
    elif test == "plates:heat":
        script = "test_plates.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(HEAT / HEAT_VEHICLE), str(EXPORTS / "plate-library"),
                str(OUT / "plates-heat")]
        data = [HEAT / HEAT_VEHICLE / f for f in EXPORT_FILES] + [EXPORTS / "plate-library" / "plates.json"]
    elif test == "conditions":
        script = "test_conditions.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(EXPORTS / "murcielago"), str(OUT / "conditions")]
        data = [EXPORTS / "murcielago" / f for f in EXPORT_FILES]
    elif test == "paint":
        script = "test_paint.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(EXPORTS / "murcielago"), str(EXPORTS / "diablo-sv"),
                str(OUT / "paint")]
        data = [EXPORTS / car / f for car in ("murcielago", "diablo-sv") for f in EXPORT_FILES]
    elif test == "twocars":
        script = "test_two_cars.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(EXPORTS / "murcielago"), str(EXPORTS / "diablo-sv"),
                str(OUT / "two-cars")]
        data = [EXPORTS / car / f for car in ("murcielago", "diablo-sv") for f in EXPORT_FILES]
    elif test == "liveries":
        script = "test_liveries.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(EXPORTS / "murcielago"),
                str(EXPORTS / "plate-library"), str(OUT / "liveries")]
        data = [EXPORTS / "murcielago" / f for f in EXPORT_FILES] + [EXPORTS / "murcielago" / "liveries" / "liveries.json"]
    elif test == "rims":
        script = "test_rims.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(EXPORTS / "murcielago"),
                str(EXPORTS / "rim-library"), str(OUT / "rims")]
        data = [EXPORTS / "murcielago" / f for f in EXPORT_FILES] + [EXPORTS / "rim-library" / "rims.json"]
    elif test == "rims:heat":
        script = "test_rims.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(HEAT / HEAT_VEHICLE), str(EXPORTS / "rim-library"),
                str(OUT / "rims-heat")]
        data = [HEAT / HEAT_VEHICLE / f for f in EXPORT_FILES] + [EXPORTS / "rim-library" / "rims.json"]
    elif test == "static":
        script = "test_static.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(EXPORTS / "murcielago"), str(OUT / "static")]
        data = [EXPORTS / "murcielago" / f for f in EXPORT_FILES]
    elif test == "heat":
        script = "test_heat.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(HEAT / HEAT_VEHICLE), str(OUT / "heat")]
        data = [HEAT / HEAT_VEHICLE / f for f in EXPORT_FILES]
    elif test.startswith("vehicle:"):
        name = test.split(":", 1)[1]
        script = "test_vehicle.py"
        args = ["--python", str(HERE / script), "--", str(REPO / "blender"), str(EXPORTS / name), str(OUT), name.replace("/", "-")]
        data = [EXPORTS / name / f for f in EXPORT_FILES]
    else:
        raise SystemExit("unknown test " + test)
    return script, args, data


def fingerprint(test):
    script, _, data = plan(test)
    h = hashlib.sha256()
    for path in [HERE / script, HERE / "wheel_fit.py"] + addon_files(test) + data:
        h.update(str(path.name).encode())
        h.update(path.read_bytes() if path.is_file() else b"missing")
    for folder in folders(test):
        h.update((folder.name + folder_stamp(folder)).encode())
    h.update(blender_version().encode())
    return h.hexdigest()


def run(test):
    """Run one test in its own Blender; returns (test, passed, seconds, summary lines)."""
    _, args, _ = plan(test)
    log = OUT / (test.replace(":", "-").replace("/", "-") + ".log")
    if test == "existing":
        shutil.copy2(DATA / "input-merci-tires-0.5.0.blend", OUT / "work-existing.blend")
    started = time.time()
    # A Blender config folder of the tests' own: the add-on remembers the shared parts folder there, so the tests never
    # read or change the one on this machine.
    # Blender ignores the variable when the folder doesn't exist, so it is created first.
    (OUT / "blender-config").mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, BLENDER_USER_CONFIG=str(OUT / "blender-config"))
    with open(log, "w", encoding="utf-8") as f:
        try:
            code = subprocess.run([BLENDER, "--background", "--factory-startup", "--python-exit-code", "1"] + args,
                                  stdout=f, stderr=subprocess.STDOUT, env=env, timeout=TIMEOUT).returncode
        except subprocess.TimeoutExpired:  # the Blender is stopped; the run goes on
            code = None
    text = log.read_text(encoding="utf-8", errors="replace")
    summary = [l for l in text.splitlines() if l.startswith(("PASSED", "FAIL "))]
    if code is None:
        summary.append("FAIL timed out after %d s" % TIMEOUT)
    return test, code == 0, time.time() - started, summary[-4:]


def main(argv):
    OUT.mkdir(parents=True, exist_ok=True)
    jobs, force, tests = 12, False, []
    args = list(argv)
    while args:
        a = args.pop(0)
        if a == "--jobs":
            jobs = int(args.pop(0))
        elif a == "full":
            force = True
        elif a == "quick":
            tests += QUICK
        else:
            tests.append(a)
    if not tests:
        tests = ["existing", "fresh", "nodes", "tires"] + ["plates"] * (EXPORTS / "plate-library" / "plates.json").is_file() + ["conditions", "paint", "twocars", "static"] + ["heat"] * (HEAT / HEAT_VEHICLE / "manifest.json").is_file() + ["liveries"] * (EXPORTS / "murcielago" / "liveries" / "liveries.json").is_file() + ["rims"] * (EXPORTS / "rim-library" / "rims.json").is_file() + [t + ":heat" for t in ("tires", "rims", "plates") if (EXPORTS / LIBRARY_OF[t] / LIBRARY_INDEX[t]).is_file() and (HEAT / HEAT_VEHICLE / "manifest.json").is_file()] + ["vehicle:" + v for v in VEHICLES if (EXPORTS / v / "manifest.json").is_file()] + ["vehicle:heat/" + v for v in HEAT_VEHICLES if (HEAT / v / "manifest.json").is_file()]
    if "fresh" in tests:
        # The install test always checks the current code: rebuild the ZIP first (a few seconds).
        subprocess.run([sys.executable, "-I", str(REPO / "tools" / "package_release.py")], check=True, stdout=subprocess.DEVNULL)
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.is_file() else {}
    prints = {t: fingerprint(t) for t in tests}
    todo = [t for t in tests if force or state.get(t, {}).get("Fingerprint") != prints[t]]
    for t in tests:
        if t not in todo:
            print("skip %-22s unchanged since it passed (%s, %d s)" % (t, state[t]["PassedAt"], state[t]["Seconds"]))
    started, ok = time.time(), True
    # Longest tests first, so the slowest one isn't left running alone at the end.
    todo.sort(key=lambda t: -state.get(t, {}).get("Seconds", 0))
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        for future in as_completed([pool.submit(run, t) for t in todo]):
            test, passed, seconds, summary = future.result()
            ok &= passed
            print("%-4s %-26s %4d s  %s" % ("ok" if passed else "FAIL", test, seconds, " | ".join(summary)), flush=True)
            if passed:
                state[test] = {"Fingerprint": prints[test], "PassedAt": time.strftime("%Y-%m-%d %H:%M"), "Seconds": round(seconds)}
            else:
                state.pop(test, None)
            STATE.write_text(json.dumps(state, indent=1), encoding="utf-8")
    print("%s: %d run, %d skipped, %d s" % ("all passed" if ok else "FAILED", len(todo), len(tests) - len(todo), time.time() - started))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
