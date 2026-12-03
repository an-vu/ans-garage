"""Does a game's wheel vertex program move vertices by the wheel-fit rule the add-on applies (unbound_wheels.py)?

usage: wheel_fit_check.py <unbound|heat> [shader name ending ...]
  default shaders: cs_pbr_tire_max and cs_pbr_rim_max (NFS Heat's names; NFS Unbound: cs_pbr_tire_max_lookdev roboto/cs_rim)
Reads the game's shader data folder (<shader_data_dir>/<game>, private).

The rule, with W = g_wheelCustomizeParam, F = g_facingParam and a vertex colour (blue b, alpha a):
  radial offset lerp(W.y, W.x + W.z, b);
  axle offset (0.5 - a) * 2 * W.w when F.w = 1 (rims), else (tires) -W.w * a, one sidewall.
NFS Unbound's programs are that rule on every wheel. NFS Heat's are the same except for tires whose F.y is not above 0:
W.w * (1 - a), the other sidewall.

Checked on the program's own formulas, numerically, on every output that W reaches. The checks compare offsets with
offsets, so they hold under any instance transform and no matrix has to be known. The vertex colour is found, not
assumed: the input component that acts as b and the one that acts as a.
"""
import collections
import json
import os
import sys
from pathlib import Path

import numpy as np

game = sys.argv[1]
os.environ["ANS_GARAGE_GAME"] = game
sys.path.insert(0, str(Path(__file__).parent))
sys.setrecursionlimit(100000)
import analyze_ps as ap
import dag_tools as dt
import dxil_eval as dx
import games
import reader
from dxil_eval import E

data = games.data()
N = 96
# "Equal" and "no offset" are measured against the offsets themselves (the D3D11 reader keeps single precision).
TOL = 1e-3
ONE_SIDEWALL = "-W.w * a (one sidewall)"
OTHER_SIDEWALL = "W.w * (1 - a) (the other sidewall)"
EXPECTED = {"unbound": {1.0: ONE_SIDEWALL, -1.0: ONE_SIDEWALL}, "heat": {1.0: ONE_SIDEWALL, -1.0: OTHER_SIDEWALL}}


def djb(text):
    h = 5381
    for ch in text.lower().encode():
        h = ((h * 33) ^ ch) & 0xFFFFFFFF
    return h


programs = json.loads((data / "all-shader-programs.json").read_text())
parsed = json.loads((data / "parsed.json").read_text())[0]
names = {}
for source in ("shader-names.json", "vehicle-shader-programs.json"):
    if (data / source).is_file():
        names.update({str(djb(n)): n for n in json.loads((data / source).read_text())})
names.update({k: v.get("Name") for k, v in json.loads((data / "profiles-agnostic.json").read_text())["Profiles"].items() if v.get("Name")})
wanted = [w.lower() for w in sys.argv[2:]] or ["cs_pbr_tire_max", "cs_pbr_rim_max"]


def check(shader_hash, name):
    solutions = programs[shader_hash]["Solutions"]
    # A shader has several vertex programs (deforming body parts, wheels): the most used one that takes W.
    wheel = [s for s in solutions if any(e["Name"] == "g_wheelCustomizeParam" for e in parsed["Constants"][s["VSConstants"]]["ExternalValues"])]
    if not wheel:
        print(name, "| no vertex program takes g_wheelCustomizeParam")
        return False
    vs, count = collections.Counter(s["VS"] for s in wheel).most_common(1)[0]
    consts = parsed["Constants"][next(s for s in wheel if s["VS"] == vs)["VSConstants"]]
    text = (data / "asm" / (vs + ".asm")).read_text(encoding="utf-8")
    bind = 1 if reader.d3d11() else ap.external_cbuffer(text, consts)[0]
    reg = {e["Name"]: e["Index"] - 1 - consts.get("ValueStart", 0) for e in consts["ExternalValues"]}
    print("%s | vertex program %s (%d of %d solutions)" % (name, vs[:8], count, len(solutions)))
    dx.OPAQUE_LOOPS = True
    try:
        _, ev = reader.evaluate(text, {})
    finally:
        dx.OPAQUE_LOOPS = False
    param = lambda x, name, c: x.op == "cb" and x.args[0] == bind and x.args[1] == reg[name] and x.args[2] == c
    reads_w = lambda v: any(x.op == "cb" and x.args[0] == bind and x.args[1] == reg["g_wheelCustomizeParam"] for x in dt.topo([v]))
    outputs = {k: v for k, v in ev.outputs_rows.items() if isinstance(v, E) and reads_w(v)}
    roots = [outputs[k] for k in sorted(outputs)]
    inputs = sorted({x.args[:3] for x in dt.topo(roots) if x.op == "in"})

    def run(w, facing_w, facing_y, fixed_inputs):
        fixed = [(lambda x, c=c: param(x, "g_wheelCustomizeParam", c), float(w[c])) for c in range(4)]
        fixed += [(lambda x: param(x, "g_facingParam", 3), float(facing_w)), (lambda x: param(x, "g_facingParam", 1), float(facing_y))]
        for comp, value in fixed_inputs.items():
            fixed.append((lambda x, comp=comp: x.op == "in" and x.args[:3] == comp, float(value)))
        leaf = dt.random_leaf_factory(N, np.random.default_rng(11), fixed=fixed, continuous=True)
        val = dt.evaluate(roots, leaf, N)
        return np.stack([np.asarray(dt._get(r, val, N), dtype=float) for r in roots])

    def delta(w, facing_w=0.0, facing_y=1.0, fixed_inputs=None):
        d = run(w, facing_w, facing_y, fixed_inputs or {}) - run((0, 0, 0, 0), facing_w, facing_y, fixed_inputs or {})
        return np.where(np.isfinite(d), d, 0.0)

    size = lambda d: float(np.abs(d).max())
    same = lambda a, b: size(a - b) <= TOL * max(size(a), size(b), 1e-30)
    none = lambda d, against: size(d) <= TOL * size(against)
    unit = lambda c: tuple(1.0 if i == c else 0.0 for i in range(4))
    ok = True
    linear = all(same(delta(tuple(2 * v for v in unit(c))), 2 * delta(unit(c))) for c in range(4))
    as_one = same(delta(unit(0)), delta(unit(2)))
    print("  offsets linear in W: %s | W.x and W.z act as one: %s" % (linear, as_one))
    ok &= linear and as_one
    # The blue weight: at 0 only W.y moves the vertex, at 1 only W.x + W.z, halfway half of each.
    blue = []
    for comp in inputs:
        at = lambda b, w: delta(w, fixed_inputs={comp: b})
        y0, x0, y1, x1 = at(0.0, unit(1)), at(0.0, unit(0)), at(1.0, unit(1)), at(1.0, unit(0))
        if size(y0) > 0 and size(x1) > 0 and none(x0, y0) and none(y1, x1):
            blue.append((comp, same(at(0.5, unit(1)), 0.5 * y0) and same(at(0.5, unit(0)), 0.5 * x1) and same(y0, x1)))
    print("  radial offset lerp(W.y, W.x + W.z, b): b =", ["in%s.%s: %s" % (c[:2], "xyzw"[c[2]], good) for c, good in blue] or "not found")
    ok &= len(blue) == 1 and blue[0][1]
    # The alpha weight, for rims (F.w = 1) and for tires (F.w = 0) on either side (F.y above 0 or not).
    found = False
    for comp in inputs:
        rim = lambda a, y: delta(unit(3), 1.0, y, {comp: a})
        tire = lambda a, y: delta(unit(3), 0.0, y, {comp: a})
        r0, r1 = rim(0.0, 1.0), rim(1.0, 1.0)
        if not (size(r0) > 0 and none(rim(0.5, 1.0), r0) and same(r0, -r1)):
            continue
        found = True
        rims = all(same(rim(a, y), rim(a, 1.0)) for a in (0.0, 1.0) for y in (-1.0,))
        print("  axle offset: a = in%s.%s | rims (0.5 - a) * 2 * W.w on both sides: %s" % (comp[:2], "xyzw"[comp[2]], rims))
        ok &= rims
        for y in (1.0, -1.0):
            t0, t1, half = tire(0.0, y), tire(1.0, y), tire(0.5, y)
            if size(t1) > 0 and none(t0, t1) and same(half, 0.5 * t1) and same(t1, r1):
                rule = ONE_SIDEWALL
            elif size(t0) > 0 and none(t1, t0) and same(half, 0.5 * t0) and same(t0, r0):
                rule = OTHER_SIDEWALL
            else:
                rule = "neither form"
            print("    tires, F.y %+d: %s%s" % (y, rule, "" if rule == EXPECTED[game][y] else "   (expected: %s)" % EXPECTED[game][y]))
            ok &= rule == EXPECTED[game][y]
    if not found:
        print("  axle offset: a not found")
    print("  RESULT:", "as the add-on applies it" if ok and found else "DIFFERENT (or not decided)")
    return ok and found


results = []
for shader_hash in programs:
    name = names.get(shader_hash) or ""
    if any(name.lower().endswith(w) for w in wanted):
        results.append(check(shader_hash, name))
if not results:
    raise SystemExit("no shader matches " + ", ".join(wanted))
raise SystemExit(0 if all(results) else 1)
