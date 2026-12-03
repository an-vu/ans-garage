"""Build a static-state surface profile for one vehicle shader G-buffer program.

The profile is a simplified expression DAG (formulas only, no bytecode) over:
  interpolants (IN), material/runtime parameters (P:<name>.<c>), texture samples (T:<slot>),
  view constants that remain after simplification (V:<reg>.<c>).
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.setrecursionlimit(50000)
import analyze_ps as ap
import dag_tools as dt
import dxil_eval as dx
import games
import reader
from dxil_eval import E, is_num

HERE = Path(__file__).parent
DATA = games.data()  # game-derived inputs (disassembly, parsed shader database); never committed


def srgb_to_linear(c):
    c = np.asarray(c, dtype=float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def uniform_texture_value(path, srgb):
    """Exact decoded channel values if every texel is identical, else None."""
    from ddsread import load
    a = load(path).reshape(-1, 4)
    if not (a == a[0]).all():
        return None
    v = a[0] / 255.0
    if srgb:
        v[:3] = srgb_to_linear(v[:3])
    return [float(x) for x in v]

def extract_smoothness(expr):
    """RT0.z = 0.5 + select(c, 0.001466276 + k*S, -0.001466276 - k*S), k = 0.4980469 (sign bit of the normal)."""
    k, eps = 0.4980469, 0.001466276
    if isinstance(expr, E) and expr.op == "select" and is_num(expr.args[1]) and is_num(expr.args[2]):
        a, b = expr.args[1] - 0.5, 0.5 - expr.args[2]
        if abs(a - b) < 1e-6:
            return dx.f32((a - eps) / k)
        return None
    sel = expr.args[1] if isinstance(expr, E) and expr.op == "add" and is_num(expr.args[0]) and expr.args[0] == 0.5 else None
    if not (isinstance(sel, E) and sel.op == "select"):
        return None
    pos = sel.args[1]
    if is_num(pos):
        return dx.f32((pos - eps) / k)
    if pos.op == "add" and is_num(pos.args[0]) and abs(pos.args[0] - eps) < 1e-6:
        return dx.div(pos.args[1], k)
    return None


def quantized(expr):
    """All (shift, scale, X) for fptoui(0.5 + scale*X) packed into an integer expression."""
    out = []
    def walk(x, shift):
        if not isinstance(x, E):
            return
        if x.op == "ishl" and is_num(x.args[1]):
            return walk(x.args[0], shift + x.args[1])
        if x.op == "ilshr" and is_num(x.args[1]):
            return walk(x.args[0], shift - x.args[1])
        if x.op in ("ior", "iand"):
            for a in x.args: walk(a, shift)
            return
        if x.op == "fptoui_i32":
            a = x.args[0]
            if a.op == "add" and is_num(a.args[0]) and a.args[0] == 0.5 and a.args[1].op == "mul" and is_num(a.args[1].args[0]):
                out.append((shift, a.args[1].args[0], a.args[1].args[1]))
            return
    walk(expr, 0)
    return out

# Program table keyed by shader: vehicle-shader-programs.json (asset names, one export) or all-shader-programs.json
# (name hashes, whole database).
PROGRAMS_FILE = "vehicle-shader-programs.json"
_CACHE = {}


def _cached(name):
    if name not in _CACHE:
        _CACHE[name] = json.loads((DATA / name).read_text(encoding="utf-8-sig"))
    return _CACHE[name]


NO_LOCAL_LIGHTS = "engine light-list buffer read as empty (static state: no local lights in the pixel's cluster)"


def build(shader, ps, material_paths, exposed, overrides=None, bound=None, uniform_ok=True, verbose=True, targets=None,
          extra_cb=None, no_local_lights=False, select=None):
    """bound: {texture parameter name: decoded uniform value or 'image'} as bound by the materials.
    select: roots -> roots, to compile other nodes of the program than its outputs (lit_surface.surface).
    no_local_lights: the engine buffers the program loads from (the light cluster lookup, light lists and their counts:
    resources the shader database doesn't describe) read 0, so no light is found in the pixel's cluster."""
    parsed = _cached("parsed.json")[0]
    programs = _cached(PROGRAMS_FILE)
    defaults_root = DATA / "shader-defaults"
    defaults = {t["ResourceId"]: t for t in _cached("shader-defaults/textures.json")["Textures"]}
    names = _cached("default-texture-names.json")
    consts, sol = ap.constants_for(parsed, programs, shader, ps)
    ext = {v["Name"]: v for v in consts["ExternalValues"]}
    unknown = [n for n in ext if n.casefold() in {e.casefold() for e in exposed}]
    prog, ev, consts, sol, bind = ap.run(parsed, programs, DATA / "asm", shader, ps, overrides or {}, unknown, extra_cb)
    dt.LOOKUPS.update(reader.lookups(prog))
    params = {ext[n]["Index"] - 1 - consts.get("ValueStart", 0): n for n in unknown}
    roots = [("RT%d.%s" % (k[0], dx.XYZW[k[1]]), v) for k, v in sorted(ev.outputs.items())
             if targets is None or k[0] in targets]
    if ev.discards:
        d = False
        for c in ev.discards:
            d = dx.bor(d, c)
        roots.append(("DISCARD", d))
    if select:
        roots = select(roots)
    full = list(roots)

    # Texture slot identities.
    slot_info = {}
    default_by_slot = {t["Index"]: t["Hash"] for t in consts["Textures"]}
    for i in sorted(set(default_by_slot) | {t["Index"] for t in consts["ExternalTextures"]}):
        external = next((t for t in consts["ExternalTextures"] if t["Index"] == i), None)
        h = default_by_slot.get(i)
        info = {"Slot": i, "Dim": prog.texture_dims.get(i), "Parameter": external["Name"] if external else None,
                "ParameterKey": external["ParameterKey"] if external else None, "DefaultHash": h,
                "DefaultAsset": names.get(str(h)) if h else None}
        slot_info[i] = info
    asset_to_resource = {}
    for t in defaults.values():
        for a in t.get("Aliases", []):
            asset_to_resource[a["Asset"].casefold()] = t

    subst, assumptions = {}, []
    samples = [x for x in dt.topo([v for _, v in roots]) if x.op == "tex"]
    for s in samples:
        if s.args[1] not in slot_info:
            slot_info[s.args[1]] = {"Slot": s.args[1], "Dim": prog.texture_dims.get(s.args[1]), "Parameter": None,
                                    "ParameterKey": None, "DefaultHash": None, "DefaultAsset": None,
                                    "Runtime": "Undescribed engine resource (instance data buffer)"}
            if no_local_lights:
                assumptions.append({"Slot": s.args[1], "Parameter": None, "Asset": None, "Value": [0, 0, 0, 0],
                                    "Reason": NO_LOCAL_LIGHTS})
        if no_local_lights and slot_info[s.args[1]].get("Runtime") and s.args[0] in ("bufferLoad", "textureLoad"):
            for k in range(4):
                subst[E("ch", s, k)] = 0
        if slot_info[s.args[1]].get("Runtime"):
            continue
        info = slot_info[s.args[1]]
        value, why = None, None
        p = info["Parameter"]
        if p and bound and p in bound:
            b = bound[p]
            if b == "image":
                continue
            value, why = b, "material binds a texture whose decoded texels are uniform"
        elif p and info["DefaultHash"] is None:
            value, why = [0.0, 0.0, 0.0, 0.0], "runtime-bound texture without shader default; static undamaged state assumes zero"
        elif info["DefaultAsset"]:
            res = asset_to_resource.get(info["DefaultAsset"].casefold())
            if res and res.get("Path") and uniform_ok:
                u = uniform_texture_value(defaults_root / res["Path"], res.get("ColorSpace") == "sRGB")
                if u is not None:
                    value, why = u, "shader default texture with uniform texels"
        if value is not None:
            for k in range(4):
                subst[E("ch", s, k)] = value[k]
            assumptions.append({"Slot": info["Slot"], "Parameter": p, "Asset": info["DefaultAsset"], "Value": value, "Reason": why})
    # Derivatives (specular anti-aliasing from normal curvature) are not reproduced.
    for x in dt.topo([v for _, v in roots]):
        if x.op in ("ddx", "ddy", "ddx_fine", "ddy_fine"):
            subst[x] = 0.0
    simplified = dt.simplify(roots, fixed_subst=subst)
    if reader.d3d11():
        simplified = dt.drop_unread(simplified, lambda x: x.op == "bitcast_float")
    check = dt.compare([(l, dt.rebuild(v, subst, {})) for l, v in full], simplified)
    if verbose:
        print("nodes full", dt.count(full), "-> simplified", dt.count(simplified))
        print("max |full - simplified| per output (after exact substitutions):", {k: v for k, v in check.items() if v[0] > 1e-5})
    return {"prog": prog, "consts": consts, "bind": bind, "params": params, "roots": simplified, "full": full,
            "slots": slot_info, "assumptions": assumptions, "check": check, "exposed": unknown}
