"""Surface values of a forward-lit pixel program (NFS Heat: the Max and High grilles).

Such a program has no G-buffer outputs: it lights the surface itself and writes the lit colour and the opacity to
target 0. Its surface values are still in it, as the inputs of the engine's material conversion (Lagarde and de
Rousiers, "Moving Frostbite to Physically Based Rendering", 2014), which every one of these programs computes before
its lighting:
    diffuse colour = base colour * (1 - metallic)
    f0             = lerp(0.16 * reflectance^2, base colour, metallic)
    f90            = saturate(50 * dot(f0, 0.33))
    diffuse energy = lerp(1, 1 / 1.51, linear roughness), linear roughness = 1 - smoothness
surface() finds the nodes that satisfy these equations, numerically, on the program's own formula graph: base colour,
metallic, the dielectric f0 (0.16 * reflectance^2), smoothness, the shading normal (the one normalized product with
the tangent frame) and the opacity (target 0's alpha). Each has to be found exactly once; a program without the
conversion is not recognized (NotRecognized) and gets no profile. What a program adds outside the conversion
(emission, for one) is not read.
"""
import itertools

import numpy as np

import dag_tools as dt
from dxil_eval import E, is_num

SAMPLES = 96
F0_DIELECTRIC = 0.16
F90 = (50.0, 0.33)
DIFFUSE_ENERGY = float(np.float32(1.0 / 1.51 - 1.0))  # lerp(1, 1 / 1.51, r) = 1 + r * DIFFUSE_ENERGY
LABELS = ("BaseColor.x", "BaseColor.y", "BaseColor.z", "Metallic", "SpecularF0", "Smoothness", "Normal.x", "Normal.y",
          "Normal.z", "Opacity")


class NotRecognized(ValueError):
    """The program is not a lit surface this reader knows (no material conversion, or more than one)."""


def close(rows, target):
    """Which rows equal the target (relative 1e-5): rows (k, samples), target (samples)."""
    rows, target = np.asarray(rows, dtype=float), np.asarray(target, dtype=float)
    return np.all(np.abs(rows - target) <= 1e-5 * (1.0 + np.abs(target)), axis=-1)


def surface(roots):
    """[(label, node)] for LABELS, from the roots of target 0 (RT0.x, RT0.y, RT0.z, RT0.w)."""
    r = dict(roots)
    rgb = [r.get("RT0.x"), r.get("RT0.y"), r.get("RT0.z")]
    if "RT0.w" not in r or not all(isinstance(x, E) for x in rgb):
        raise NotRecognized("No lit colour in target 0")
    order = dt.topo(rgb)
    leaf = dt.random_leaf_factory(SAMPLES, np.random.default_rng(20), None, True)
    # The lighting has operations this numeric evaluation does not cover (the light cluster lookup): their nodes, and
    # what depends on them, get no value and are never candidates. The surface values come before the lighting.
    val = {}
    with np.errstate(all="ignore"):
        for x in order:
            try:
                val[x] = dt._eval(x, val, leaf, SAMPLES)
            except Exception:
                val[x] = np.full(SAMPLES, np.nan)

    def arr(x):
        v = val[x] if isinstance(x, E) else dt._f(x, SAMPLES)
        return np.asarray(v, dtype=float) if np.asarray(v).dtype != object else np.full(SAMPLES, np.nan)

    def real(x):
        return bool(np.all(np.isfinite(arr(x))))

    reach = [set(dt.topo([c])) for c in rgb]
    saturated = [x for x in order if x.op == "saturate" and real(x)]
    products = [x for x in order if x.op == "mul" and len(x.args) == 2 and real(x)]
    sums = [x for x in order if x.op in ("add", "sub") and len(x.args) == 2 and real(x)]
    if not saturated:
        raise NotRecognized("No material conversion")
    saturated_values = np.array([arr(x) for x in saturated])
    sum_values = np.array([arr(x) for x in sums]) if sums else np.zeros((0, SAMPLES))

    # Diffuse colour: (1 - metallic) * base colour, per channel.
    diffuse = {}
    for d in products:
        for a, b in (d.args, d.args[::-1]):
            if not isinstance(a, E) or not (isinstance(b, E) or is_num(b)):
                continue
            for i in np.nonzero(close(1.0 - saturated_values, arr(a)))[0]:
                for c in range(3):
                    if d in reach[c]:
                        diffuse.setdefault(saturated[i], [set(), set(), set()])[c].add(b)
    found = set()
    for metallic, bases in diffuse.items():
        m = arr(metallic)
        for base in itertools.product(*bases):
            # f0 = metallic * (base colour - k) + k, with k one of the sum's own operands (k = 0.16 * reflectance^2).
            ks = set()
            for f in sums:
                if f not in reach[0]:
                    continue
                for k in f.args:
                    if (isinstance(k, E) or is_num(k)) and close(arr(f)[None], m * (arr(base[0]) - arr(k)) + arr(k))[0]:
                        ks.add(k)
            for k in ks:
                f0 = [m * (arr(b) - arr(k)) + arr(k) for b in base]
                if not all(any(s in reach[c] for s, hit in zip(sums, close(sum_values, f0[c])) if hit) for c in range(3)):
                    continue
                f90 = np.clip(F90[0] * F90[1] * (f0[0] + f0[1] + f0[2]), 0.0, 1.0)
                if close(saturated_values, f90).any():
                    found.add((metallic, base, k))
    if len(found) != 1:
        raise NotRecognized("No material conversion" if not found else "%d material conversions" % len(found))
    metallic, base, k = next(iter(found))

    # Smoothness: the diffuse energy factor names the linear roughness, 1 - smoothness.
    rough = set()
    for x in products:
        for a, b in (x.args, x.args[::-1]):
            if is_num(a) and abs(abs(float(a)) - abs(DIFFUSE_ENERGY)) < 1e-6 and isinstance(b, E):
                rough.add(b)
    smooth = {saturated[i] for x in rough for i in np.nonzero(close(1.0 - saturated_values, arr(x)))[0]}
    if len(smooth) != 1:
        raise NotRecognized("%d smoothness values" % len(smooth))

    # Shading normal: the normalized product of a vector with three consecutive interpolant rows (the tangent frame),
    # or a normalized interpolant row (no normal map).
    normals = []
    by_length = {}
    for x in products:
        for a, b in (x.args, x.args[::-1]):
            if isinstance(a, E) and a.op == "rsqrt" and isinstance(b, E):
                by_length.setdefault(a, []).append((b, x))
    for length, parts in by_length.items():
        rows = sorted((b.args[1], x) for b, x in parts if b.op == "rowdot")
        cols = sorted((b.args[2], x) for b, x in parts if b.op == "in")
        vectors = {b.args[2] for b, _ in parts if b.op == "rowdot"}
        if len(rows) == 3 and len(vectors) == 1 and [k for k, _ in rows] == list(range(rows[0][0], rows[0][0] + 3)):
            triple = [x for _, x in rows]
        elif not rows and len(cols) == 3 and len({b.args[1] for b, _ in parts if b.op == "in"}) == 1 and [k for k, _ in cols] == [0, 1, 2]:
            triple = [x for _, x in cols]
        else:
            continue
        if close(sum(arr(x) ** 2 for x in triple)[None], np.ones(SAMPLES))[0]:
            normals.append(triple)
    if len(normals) != 1:
        raise NotRecognized("%d shading normals" % len(normals))
    values = list(base) + [metallic, k, next(iter(smooth))] + normals[0] + [r["RT0.w"]]
    return list(zip(LABELS, values))
