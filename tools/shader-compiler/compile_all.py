"""Vehicle-agnostic shader profiles for every shader in a game's vehicle shader database (games.py).

Unlike profile_compiler.py (one export's material states and vertex layouts), this compiles every program for every
vertex declaration in the database:
  - profiles are keyed by the shader name hash (DJB2-xor of the lower-case asset name, as the database stores it);
  - every external parameter stays symbolic (the add-on specializes with each material's values), except the fixed
    static-state overrides (undamaged);
  - every material-bindable texture stays a texture (the add-on folds bound textures whose texels are uniform);
  - interpolants are named by declaration element ("Elem<i>.<k>"); the add-on maps elements to the section's usages.

usage: compile_all.py <out.json> [--game unbound|heat] [--jobs N] [--timeout S] [shader filter ...]
       compile_all.py --worker <shader hash> <cache.json>
Formulas only; no game bytecode or textures are written. The same compiler and inputs give the same file.
"""
import hashlib
import json
import os
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import games  # noqa: E402
import reader  # noqa: E402

SOURCES = ("compile_all.py", "profile_compiler.py", "dxil_eval.py", "dxbc_eval.py", "reader.py", "games.py", "dag_tools.py",
           "build_profile.py", "make_profiles.py", "analyze_ps.py")
INPUT_FILES = ("parsed.json", "all-shader-programs.json", "default-texture-names.json")
INPUT_FOLDERS = ("asm", "shader-defaults")


def cache_dir():
    """The per-shader results of this compiler on these inputs: a folder per key (the compiler's source, the input files'
    contents, the input folders' file names, sizes and times), so a changed compiler or input never reuses a result."""
    DATA = games.data()
    h = hashlib.sha256(games.NAME.encode())
    for name in SOURCES:
        h.update((HERE / name).read_bytes())
    for name in INPUT_FILES:
        path = DATA / name
        h.update(path.read_bytes() if path.is_file() else b"missing")
    for name in INPUT_FOLDERS:
        for path in sorted((DATA / name).rglob("*")):
            if path.is_file():
                st = path.stat()
                h.update(("%s|%d|%d\n" % (path.relative_to(DATA).as_posix(), st.st_size, st.st_mtime_ns)).encode())
    return DATA / "agnostic-cache" / h.hexdigest()[:16]


def write_json(path, doc):
    """Written whole or not at all (a stopped run leaves no truncated result)."""
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":")))
    os.replace(tmp, path)


def error_line(stderr):
    """A failed worker's exception line, without this machine's paths (it goes into the shipped report)."""
    lines = [l for l in stderr.strip().splitlines() if l.strip()]
    return (lines[-1] if lines else "no output").replace(str(Path.home()), "~")


def djb(name):
    h = 5381
    for c in name.lower().encode():
        h = ((h * 33) ^ c) & 0xFFFFFFFF
    return h


def known_names():
    """{shader name hash: asset name} from the lists of names in the game's data folder."""
    names = {}
    for f in ("vehicle-shader-programs.json", "shader-names.json"):
        if (games.data() / f).is_file():
            for n in json.loads((games.data() / f).read_text()):
                names[str(djb(n))] = n
    return names


def worker(shader, out_path):
    sys.path.insert(0, str(HERE))
    import build_profile as bp
    import make_profiles as mp
    import profile_compiler as pc

    DATA = games.data()
    bp.PROGRAMS_FILE = "all-shader-programs.json"
    programs = bp._cached("all-shader-programs.json")
    parsed = bp._cached("parsed.json")[0]
    pc.PARSED["p"] = parsed

    # Layouts: one synthetic usage tuple per database declaration (Pos at element 0, others by element and format).
    decl_formats = {}
    for d in parsed["Declarations"]:
        fmts = tuple(pc.FMT.get(x[0], str(x[0])) for x in d)
        usage = tuple("Pos" if i == 0 else "Elem%d:%s" % (i, f) for i, f in enumerate(fmts))
        decl_formats[usage] = fmts
    layouts = {tuple(zip(u, f)) for u, f in decl_formats.items()}

    ext_textures = set()
    for s in programs[shader]["Solutions"]:
        ext_textures |= {t["Name"] for t in parsed["Constants"][s["PSConstants"]]["ExternalTextures"]}
    mp.EXTERNAL_TEXTURES = sorted(ext_textures)

    sols = Counter(s["PS"] for s in programs[shader]["Solutions"])
    gbuf, fwd, lit = [], [], []
    # Lit programs: only the full ones (state bit 9 clear), as for the glass pairs; the reduced ones leave out the
    # material conversion the surface is read from.
    full = {s["PS"] for s in programs[shader]["Solutions"] if not parsed["States"][s["SolutionIndex"]][4] & 0x200}
    for ps, count in sols.items():
        path = DATA / "asm" / (ps + ".asm")
        if not path.is_file():
            continue
        kind = reader.pixel_kind(path.read_text())
        if kind == "gbuffer":
            gbuf.append((count, ps))
        elif kind == "forward":
            fwd.append((count, ps))
        elif kind == "lit" and ps in full:
            lit.append((count, ps))
    rep = {"Programs": len(sols), "GBufferPrograms": len(gbuf), "ForwardPrograms": len(fwd)}
    if lit:
        rep["LitPrograms"] = len(lit)
    if gbuf:
        kind, entries = "gbuffer", pc.compile_entries(shader, sorted(gbuf, reverse=True), pc.compile_shader, None, None,
                                                       None, programs, parsed, layouts, rep)
    elif fwd:
        kind, entries = "forward_transmittance", pc.compile_entries(shader, sorted(fwd, reverse=True), pc.compile_forward,
                                                                    None, None, None, programs, parsed, layouts, rep)
    elif lit:
        kind, entries = "forward_lit", pc.compile_entries(shader, sorted(lit, reverse=True), pc.compile_lit, None, None,
                                                          None, programs, parsed, layouts, rep)
    else:
        kind, entries = None, []
    for e in entries:
        e["Formats"] = [list(decl_formats[tuple(l)]) for l in e["Layouts"]]
        del e["Layouts"]
        e["Shader"] = shader
    entries.sort(key=lambda e: -e["SolutionCount"])
    if not entries:
        rep["Status"] = "not_profiled"
        rep["Reason"] = ("No program could be profiled" if gbuf or fwd or rep.get("Errors")
                         else "No G-buffer or dual-source program")
    else:
        rep["Status"] = "profiled" if any(not e["Unresolved"] for e in entries) else "unresolved"
        rep["Entries"] = [{"Programs": e["Programs"], "Declarations": len(e["Formats"]), "Nodes": len(e["Nodes"]),
                           "Unresolved": e["Unresolved"][:4], "AssumedUsages": e["AssumedUsages"]} for e in entries]
    profile = {"Shader": shader, "Kind": kind, "Agnostic": True, "Entries": entries} if entries else None
    write_json(out_path, {"Profile": profile, "Report": rep})


def main(argv):
    out = Path(argv[0])
    jobs, timeout, filters = 12, 3600, []
    i = 1
    while i < len(argv):
        if argv[i] == "--jobs":
            jobs, i = int(argv[i + 1]), i + 2
        elif argv[i] == "--timeout":
            timeout, i = int(argv[i + 1]), i + 2
        else:
            filters.append(argv[i])
            i += 1
    DATA = games.data()
    programs = json.loads((DATA / "all-shader-programs.json").read_text())
    names = known_names()
    shaders = [h for h in programs if not filters or any(f in h or f in names.get(h, "") for f in filters)]
    cache = cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    print("cache", cache, flush=True)

    def done(path):
        """A result to keep: complete, and not a failure (errors and timeouts are tried again)."""
        try:
            return json.loads(path.read_text())["Report"].get("Status") not in ("error", "timeout")
        except (OSError, ValueError, KeyError):
            return False

    def run(h):
        path = cache / (h + ".json")
        if done(path):
            return h, "cached"
        t = time.time()
        try:
            r = subprocess.run([sys.executable, "-I", str(Path(__file__)), "--worker", h, str(path)],
                               capture_output=True, text=True, timeout=timeout)
            if r.returncode != 0:
                write_json(path, {"Profile": None, "Report": {"Status": "error", "Error": error_line(r.stderr)}})
        except subprocess.TimeoutExpired:
            write_json(path, {"Profile": None, "Report": {"Status": "timeout", "Seconds": timeout}})
        return h, "%.0fs" % (time.time() - t)

    with ThreadPoolExecutor(jobs) as pool:
        for n, (h, how) in enumerate(pool.map(run, shaders), 1):
            print("%d/%d %s %s %s" % (n, len(shaders), h, names.get(h, ""), how), flush=True)

    # States[solution][4] bit 9 separates the full and reduced programs of a pair; a frame capture of the game shows
    # light lenses drawn with the full one (bit 9 clear). Recorded per entry so the add-on can pick it.
    parsed = json.loads((DATA / "parsed.json").read_text())
    states = (parsed[0] if isinstance(parsed, list) else parsed)["States"]
    profiles, report = {}, {}
    for h in programs:
        path = cache / (h + ".json")
        if not path.is_file():
            continue
        r = json.loads(path.read_text())
        rep = r["Report"]
        if names.get(h):
            rep["Name"] = names[h]
        report[h] = rep
        if r["Profile"]:
            if names.get(h):
                r["Profile"]["Name"] = names[h]
            bit9 = {}
            for s in programs[h]["Solutions"]:
                bit9.setdefault(s["PS"], set()).add(bool(states[s["SolutionIndex"]][4] & 0x200))
            for e in r["Profile"]["Entries"]:
                e["StateBit9"] = sorted({b for ps in e["Programs"] for b in bit9.get(ps, ())})
            profiles[h] = r["Profile"]
    import profile_compiler as pc
    doc = {"Schema": 3, "Generator": "compile_all.py (%s disassembly of the v%d vehicle shader database; symbolic "
                                     "evaluation with parameters symbolic; one entry per program/vertex-declaration result)"
                                     % (games.fact("Disassembler"), games.fact("Database")),
           "DatabaseSHA256": pc.DB_SHA256, "Keys": "DJB2-xor hash of the lower-case shader asset name",
           "Profiles": profiles, "Report": report}
    text = json.dumps(doc, separators=(",", ":"))
    home = str(Path.home())
    if any(h in text for h in (home, home.replace("\\", "/"), json.dumps(home)[1:-1])):
        raise SystemExit("not written: the profiles hold a path of this machine (%s)" % home)
    out.write_text(text)
    print("wrote", out, out.stat().st_size, Counter(r.get("Status") for r in report.values()))


if __name__ == "__main__":
    if "--game" in sys.argv:
        at = sys.argv.index("--game")
        games.select(sys.argv[at + 1])
        del sys.argv[at:at + 2]
    if sys.argv[1] == "--worker":
        worker(sys.argv[2], sys.argv[3])
    else:
        main(sys.argv[1:])
