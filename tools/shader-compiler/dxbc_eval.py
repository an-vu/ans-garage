"""Symbolic partial evaluator for D3D11 shader assembly (D3DDisassemble output of vs_5_0 / ps_5_0 programs).

Builds the same formula graph as dxil_eval.py does from DXIL: every output component as a DAG over texture samples,
interpolants and constants. D3D11 registers are untyped bit patterns, so each register component carries what it holds
(a float, an integer, a comparison result, or a raw value read from a constant buffer or a structured buffer) and is
converted where an instruction reads it. Read-only: it never writes game data.
"""
import hashlib
import math
import re

import dxil_eval as dx
from dxil_eval import E, is_num

XYZW = "xyzw"
MAX_UNROLL = 64
# D3D11 resource dimension -> (name as DXC prints it, number of coordinates)
DIMENSIONS = {"texture1d": ("1d", 1), "texture2d": ("2d", 2), "texture2dms": ("2dMS", 2), "texture3d": ("3d", 3),
              "texturecube": ("cube", 3), "texture1darray": ("1darray", 2), "texture2darray": ("2darray", 3),
              "texturecubearray": ("cubearray", 4), "buffer": ("buf", 1)}
RET = "returned"
PRECISE = re.compile(r"\s*\[precise(?:\([xyzw]*\))?\]")


class LoopOpaque(Exception):
    """A loop (or a break under an unknown condition) that can't be unrolled exactly."""


# ---------------------------------------------------------------- values: ("f", v) | ("i", v) | ("b", v) | ("x", f, i)
def F(val):
    """The value as a float."""
    tag = val[0]
    if tag == "f":
        return val[1]
    if tag == "x":
        return val[1]
    v = val[1]
    if tag == "b":
        return dx.select(v, dx.as_float_bits(0xffffffff), 0.0) if not isinstance(v, bool) else (dx.as_float_bits(0xffffffff) if v else 0.0)
    return float_bits(v)


def float_bits(v):
    """An integer value read as a float. A choice between bit patterns becomes a choice between floats."""
    if is_num(v):
        return dx.as_float_bits(int(v))
    if v.op == "select" and all(is_num(a) or (isinstance(a, E) and a.op == "select") for a in v.args[1:]):
        return dx.select(v.args[0], float_bits(v.args[1]), float_bits(v.args[2]))
    return E("bitcast_float", v)


def I(val):
    """The value as a 32-bit integer."""
    tag = val[0]
    if tag == "i":
        return val[1]
    if tag == "x":
        return val[2]
    v = val[1]
    if tag == "b":
        return (0xffffffff if v else 0) if isinstance(v, bool) else dx.select(v, 0xffffffff, 0)
    if is_num(v):
        return dx.as_int_bits(v)
    return E("bitcast_i32", v)


def B(val):
    """The value as a condition: any bit set."""
    if val[0] == "b":
        return val[1]
    v = I(val)
    return (int(v) & 0xffffffff) != 0 if is_num(v) else dx.cmp("icmp", "ne", v, 0)


def raw(val):
    """A literal as a raw value: the same bits read as a float or as an integer."""
    if val[0] == "x":
        return val
    if is_num(val[1]):
        return ("x", F(val), I(val))
    return None


def unify(a, b):
    """(tag, a's value, b's value) with both values of one type. A raw value met by a literal stays raw (a literal's
    bits fit either reading), so a parameter is typed only where something reads it."""
    if "x" in (a[0], b[0]) and raw(a) and raw(b):
        return "x", raw(a), raw(b)
    if a[0] == b[0]:
        return a[0], a[1], b[1]
    if "f" in (a[0], b[0]):
        return "f", F(a), F(b)
    return "i", I(a), I(b)


def merge(cond, a, b):
    if a is b or a == b:
        return a
    tag, va, vb = unify(a, b)
    if tag == "x":
        return ("x", dx.select(cond, va[1], vb[1]), dx.select(cond, va[2], vb[2]))
    if tag == "i":
        remainder = signed_remainder(cond, va, vb)
        if remainder is not None:
            return ("i", remainder)
    return (tag, dx.select(cond, va, vb))


def signed_remainder(cond, negative, positive):
    """a % b for signed integers, as fxc spells it: (a & 0x80000000) ? -(|a| umod |b|) : (|a| umod |b|) with
    |x| = imax(x, -x). The same node DXIL's srem gives."""
    def magnitude(x):
        if isinstance(x, E) and x.op == "binop37" and isinstance(x.args[1], E) and x.args[1].op == "isub" \
                and x.args[1].args[0] == 0 and x.args[1].args[1] is x.args[0]:
            return x.args[0]
        return None
    if not (isinstance(positive, E) and positive.op == "iurem" and isinstance(negative, E) and negative.op == "isub"
            and negative.args[0] == 0 and negative.args[1] is positive):
        return None
    a, b = magnitude(positive.args[0]), magnitude(positive.args[1])
    if a is None or b is None:
        return None
    sign = dx.cmp("icmp", "ne", dx.intop("and", a, 0x80000000, "i32"), 0)
    return dx.intop("srem", a, b, "i32") if cond is sign else None


def to_int(op, a):
    if is_num(a):
        return 0 if math.isnan(a) or math.isinf(a) else int(math.trunc(a)) & 0xffffffff
    return E(op, a)


def to_float(op, a):
    if is_num(a):
        return dx.f32(float(int(a) & 0xffffffff)) if op == "uitofp_float" else dx.f32(float(dx.s32(int(a))))
    return E(op, a)


FLOAT_BINARY = {"add": dx.add, "mul": dx.mul, "div": dx.div, "max": dx.fmax, "min": dx.fmin}
FLOAT_UNARY = {"sqrt": 24, "rsq": 25, "frc": 22, "exp": 21, "log": 23, "round_ni": 27, "round_pi": 28, "round_z": 29,
               "round_ne": 26, "deriv_rtx": 83, "deriv_rty": 84, "deriv_rtx_coarse": 83, "deriv_rty_coarse": 84,
               "deriv_rtx_fine": 85, "deriv_rty_fine": 86}
FLOAT_COMPARE = {"lt": "olt", "ge": "oge", "eq": "oeq", "ne": "une"}
INT_COMPARE = {"ilt": "slt", "ige": "sge", "ieq": "eq", "ine": "ne", "ult": "ult", "uge": "uge"}
INT_BINARY = {"iadd": "add", "ishl": "shl", "ishr": "ashr", "ushr": "lshr", "xor": "xor"}
INT_MINMAX = {"imax": 37, "imin": 38, "umax": 39, "umin": 40}
SAMPLES = {"sample": "sample", "sample_l": "sampleLevel", "sample_b": "sampleBias", "sample_d": "sampleGrad",
           "sample_c": "sampleCmp", "sample_c_lz": "sampleCmpLevelZero", "gather4": "textureGather",
           "gather4_c": "textureGatherCmp", "gather4_po": "textureGather", "gather4_po_c": "textureGatherCmp"}
IGNORED = ("nop", "store_structured", "store_raw", "store_uav_typed", "atomic_umax", "atomic_umin", "atomic_imax",
           "atomic_imin", "atomic_and", "atomic_or", "atomic_xor", "atomic_iadd", "sync")


def minmax(code, a, b):
    if is_num(a) and is_num(b):
        return {37: lambda: max(dx.s32(a), dx.s32(b)) & 0xffffffff, 38: lambda: min(dx.s32(a), dx.s32(b)) & 0xffffffff,
                39: lambda: max(a & 0xffffffff, b & 0xffffffff), 40: lambda: min(a & 0xffffffff, b & 0xffffffff)}[code]()
    return E("binop%d" % code, a, b)


# ---------------------------------------------------------------- parser
def split_operands(text):
    out, depth, cur = [], 0, ""
    for ch in text:
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
            continue
        depth += ch in "([{"
        depth -= ch in ")]}"
        cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def number(tok):
    """A literal as ("f", float) or ("i", int): the disassembler prints floats with a point and bit patterns without."""
    tok = tok.strip()
    low = tok.lower()
    if low.startswith(("0x", "-0x")):
        return ("i", int(low, 16) & 0xffffffff)
    if "#" in low or "nan" in low or "inf" in low:
        sign = -1.0 if low.startswith("-") else 1.0
        return ("f", sign * math.inf if "inf" in low else math.nan)
    if "." in low or "e" in low:
        return ("f", dx.f32(float(low)))
    return ("i", int(low) & 0xffffffff)


class Operand:
    """One operand: a register with its swizzle and modifiers, or a literal."""
    __slots__ = ("kind", "index", "inner", "swizzle", "neg", "abs", "values")

    def __init__(self, text):
        text = text.strip()
        self.neg = self.abs = False
        self.inner = self.values = self.index = None
        if text.startswith("-"):
            self.neg, text = True, text[1:].strip()
        if text.startswith("|") and text.endswith("|"):
            self.abs, text = True, text[1:-1].strip()
        if text.startswith("l("):
            self.kind, self.swizzle = "l", None
            self.values = [number(t) for t in text[2:-1].split(",")]
            return
        m = re.match(r"([A-Za-z]+)(\d+)?(?:\[(.*)\])?(?:\.([xyzwrgba]+))?$", text)
        if not m:
            raise ValueError("Unreadable operand: " + text)
        self.kind = m.group(1).lower()
        self.index = int(m.group(2)) if m.group(2) is not None else None
        self.swizzle = m.group(4).translate(str.maketrans("rgba", "xyzw")) if m.group(4) else None
        if m.group(3) is not None:
            inner = m.group(3).strip()
            if re.fullmatch(r"\d+", inner):
                self.inner = (None, int(inner))
            else:
                base, _, offset = inner.partition("+")
                self.inner = (Operand(base), int(offset) if offset.strip() else 0)

    def component(self, i):
        """Source component for position i (the destination component, or the i-th of a dot product)."""
        s = self.swizzle
        if s is None:
            return i
        return XYZW.index(s[i] if i < len(s) else s[-1]) if len(s) != 1 else XYZW.index(s)

    def mask(self):
        return [XYZW.index(c) for c in self.swizzle] if self.swizzle else [0, 1, 2, 3]


class Program:
    def __init__(self, text):
        self.text = text
        self.stage = None
        self.inputs, self.outputs = {}, {}  # register -> [(name, semantic index, first component, components, order)]
        self.texture_dims, self.texture_types, self.cbuffers, self.arrays = {}, {}, {}, {}
        self.icb, self.lookups, self.icb_name = [], {}, None
        self.instructions = []
        self.early_out = False
        section, order, icb_text = None, {"in": 0, "out": 0}, None
        for raw in text.splitlines():
            line = raw.strip()
            if icb_text is not None:
                icb_text += " " + line
                if line.endswith("} }"):
                    self._icb(icb_text)
                    icb_text = None
                continue
            if line.startswith("//"):
                if "Input signature" in line:
                    section = "in"
                elif "Output signature" in line:
                    section = "out"
                m = re.match(r"^// (\S+)\s+(\d+)   ([xyzw ]{4})\s+(\d+|N/A)\s+(\S+)\s+(\S+)", raw)
                if m and section and m.group(1) not in ("Name", "--------------------"):
                    mask = [k for k, c in enumerate(m.group(3)) if c != " "]
                    register = int(m.group(4)) if m.group(4).isdigit() else m.group(1)
                    table = self.inputs if section == "in" else self.outputs
                    table.setdefault(register, []).append((m.group(1), int(m.group(2)), mask[0] if mask else 0, mask, order[section]))
                    order[section] += 1
                continue
            if not line:
                continue
            if self.stage is None:
                self.stage = line[:2]
                continue
            if line.startswith("dcl_immediateConstantBuffer"):
                icb_text = line
                if line.endswith("} }"):
                    self._icb(icb_text)
                    icb_text = None
                continue
            line = PRECISE.sub("", line)  # "[precise(xyz)]": no reordering of this result; no meaning here
            m = re.match(r"([a-z_0-9]+)((?:\s*\([^)]*\))*)\s*(.*)$", line)
            op, deco, rest = m.group(1), re.findall(r"\(([^)]*)\)", m.group(2)), m.group(3)
            if op.startswith("dcl_"):
                self._declare(op, deco, rest)
                continue
            self.instructions.append((op, deco, [Operand(t) for t in split_operands(rest)] if op not in ("case",) else
                                      [Operand(rest)], line))
        self._match()

    def _icb(self, text):
        rows = re.findall(r"\{\s*([^{}]+?)\s*\}", text)
        self.icb = [[number(t) for t in row.split(",")] for row in rows]
        self.icb_name = "icb" + hashlib.sha1(repr(self.icb).encode()).hexdigest()[:12]
        for c in range(4):
            column = [row[c] for row in self.icb]
            self.lookups["%s.%s.f" % (self.icb_name, XYZW[c])] = [F(v) for v in column]
            self.lookups["%s.%s.i" % (self.icb_name, XYZW[c])] = [I(v) for v in column]

    def _declare(self, op, deco, rest):
        if op == "dcl_constantbuffer":
            m = re.match(r"CB(\d+)\[(\d+)\]", rest, re.I)
            self.cbuffers[int(m.group(1))] = int(m.group(2))
        elif op.startswith("dcl_resource_"):
            kind = op[len("dcl_resource_"):]
            slot = int(re.search(r"\bt(\d+)", rest).group(1))
            if kind in DIMENSIONS:
                self.texture_dims[slot] = DIMENSIONS[kind][0]
                first = (deco[0] if deco else rest.split(")")[0].strip("( ")).split(",")[0].strip()
                self.texture_types[slot] = "f" if first in ("float", "unorm", "snorm") else "i"
            else:
                self.texture_dims[slot] = "buf"
                self.texture_types[slot] = "x"
        elif op == "dcl_indexableTemp" or op == "dcl_indexabletemp" or op == "dcl_indexable":
            m = re.search(r"x(\d+)\[(\d+)\]", rest)
            if m:
                self.arrays[int(m.group(1))] = int(m.group(2))

    def _match(self):
        """For every block opener: (index of its else or None, index of its end); switches also list their labels."""
        self.match, stack = {}, []
        for i, (op, _, _, line) in enumerate(self.instructions):
            if op in ("if_nz", "if_z", "loop", "switch"):
                stack.append([i, None, []])
            elif op == "else":
                stack[-1][1] = i
            elif op in ("case", "default"):
                stack[-1][2].append(i)
            elif op in ("endif", "endloop", "endswitch"):
                start, els, labels = stack.pop()
                self.match[start] = (els, i, labels)
        if stack:
            raise ValueError("Unclosed block at instruction %d" % stack[-1][0])

    def written(self, i, j):
        """Register components (and whole indexable arrays) written by instructions i..j-1."""
        out = set()
        for op, _, args, _ in self.instructions[i:j]:
            count = 2 if op.split("_")[0] in ("sincos", "udiv", "imul", "umul", "swapc") else 0 if op in IGNORED else 1
            for dest in args[:count]:
                if dest.kind in ("r", "o"):
                    out.update((dest.kind, dest.index, c) for c in dest.mask())
                elif dest.kind == "x":
                    out.add(("xall", dest.index))
                elif dest.kind.startswith("o"):
                    out.update((dest.kind, 0, c) for c in dest.mask())
        return out


# ---------------------------------------------------------------- evaluator
class Evaluator:
    def __init__(self, program, cbuffers):
        """cbuffers: {bind index: {register: [x, y, z, w] with None for unknown}}"""
        self.p, self.cb = program, cbuffers
        self.outputs, self.outputs_rows, self.discards = {}, {}, []
        self.opaque = 0

    # ----- reading
    def input(self, register, comp):
        rows = self.p.inputs.get(register, [])
        for name, index, first, mask, order in rows:
            if comp in mask or len(rows) == 1:
                col = comp - first
                if self.p.stage == "vs":
                    return ("x", E("in", order, 0, col), E("in", order, 0, col))
                if name == "SV_Position":
                    return ("f", E("in", 0, 0, col))
                if name == "TEXCOORD":
                    return ("f", E("in", 1, index, col))
                node = E("in", 2 + order, index, col)
                return ("x", node, node)
        node = E("in", 100 + (register if isinstance(register, int) else 99), 0, comp)
        return ("x", node, node)

    def index(self, operand, st):
        base, offset = operand.inner
        if base is None:
            return offset
        return dx.intop("add", I(self.get(base, 0, st)), offset, "i32")

    def get(self, operand, i, st):
        """The tagged value an operand gives for position i, before its modifiers."""
        kind = operand.kind
        if kind == "l":
            return operand.values[i if len(operand.values) > 1 else 0]
        c = operand.component(i)
        if kind in ("r", "o"):
            return st.get((kind, operand.index, c), ("i", 0))
        if kind == "v":
            return self.input(operand.index, c)
        if kind == "cb":
            reg = self.index(operand, st)
            if is_num(reg):
                row = self.cb.get(operand.index, {}).get(int(reg))
                if row is not None and row[c] is not None:
                    return ("f", row[c]) if isinstance(row[c], float) else ("i", int(row[c]) & 0xffffffff)
            return ("x", E("cb", operand.index, reg, c, "float"), E("cb", operand.index, reg, c, "i32"))
        if kind == "icb":
            reg = self.index(operand, st)
            if is_num(reg):
                return self.p.icb[int(reg)][c] if 0 <= int(reg) < len(self.p.icb) else ("i", 0)
            name = "%s.%s" % (self.p.icb_name, XYZW[c])
            return ("x", E("lookup", name + ".f", reg), E("lookup", name + ".i", reg))
        if kind == "x":
            reg = self.index(operand, st)
            n = operand.index
            if ("xall", n) in st:
                node = E("memload", "x%d.%s" % (n, XYZW[c]), reg, st[("xall", n)])
                return ("x", node, node)
            if is_num(reg):
                return st.get(("x", n, int(reg), c), ("i", 0))
            size = self.p.arrays.get(n)
            if size and all(("x", n, k, c) in st for k in range(size)):
                result = st[("x", n, size - 1, c)]
                for k in range(size - 2, -1, -1):
                    result = merge(dx.cmp("icmp", "eq", reg, k), st[("x", n, k, c)], result)
                return result
            node = E("memload", "x%d.%s" % (n, XYZW[c]), reg)
            return ("x", node, node)
        node = E("in", 200, 0, c, kind)  # vPrim, vCoverage and other system values
        return ("x", node, node)

    def f(self, operand, i, st):
        v = F(self.get(operand, i, st))
        if operand.abs:
            v = dx.unary(6, v)
        return dx.neg(v) if operand.neg else v

    def n(self, operand, i, st):
        v = I(self.get(operand, i, st))
        return dx.intop("sub", 0, v, "i32") if operand.neg else v

    # ----- writing
    def put(self, dest, c, value, st):
        if dest.kind == "null":
            return
        if dest.kind == "x":
            reg = self.index(dest, st)
            if is_num(reg):
                st[("x", dest.index, int(reg), c)] = value
            else:
                self.opaque += 1
                st[("xall", dest.index)] = self.opaque
            return
        key = (dest.kind, dest.index if dest.index is not None else 0, c)
        if dest.kind != "r" and st[RET] is not False and key in st:
            value = merge(st[RET], st[key], value)  # an earlier conditional return keeps what it wrote
        st[key] = value

    def each(self, dest, fn, st):
        """Write fn(i) to every masked component of dest (all values are computed before any is written)."""
        values = [(c, fn(c)) for c in dest.mask()]
        for c, v in values:
            self.put(dest, c, v, st)

    # ----- control flow
    def run(self):
        st = {RET: False}
        self.block(0, len(self.p.instructions), st, True)
        for key, value in st.items():
            if not (isinstance(key, tuple) and len(key) == 3 and key[0].startswith("o")):
                continue
            kind, register, c = key
            if kind != "o":  # oDepth and other outputs without a register
                self.outputs[(100, c)] = F(value)
                continue
            rows = self.p.outputs.get(register, [])
            for name, index, first, mask, order in rows:
                if c not in mask and len(rows) > 1:
                    continue
                col, v = c - first, F(value)
                if name == "SV_Target":
                    self.outputs[(index, col)] = v
                    self.outputs_rows[(index, 0, col)] = v
                elif name == "SV_Position":
                    self.outputs_rows[(0, 0, col)] = v
                elif name == "TEXCOORD":
                    self.outputs_rows[(1, index, col)] = v
                else:
                    self.outputs_rows[(2 + order, index, col)] = v
                break
        return self

    def block(self, i, j, st, path):
        ins = self.p.instructions
        while i < j:
            if st[RET] is True:
                return "ret"
            op, deco, args, line = ins[i]
            if op in ("if_nz", "if_z"):
                els, end, _ = self.p.match[i]
                c = B(self.get(args[0], 0, st))
                if op == "if_z":
                    c = dx.bnot(c)
                status = "next"
                if c is True:
                    status = self.block(i + 1, end if els is None else els, st, path)
                elif c is False:
                    if els is not None:
                        status = self.block(els + 1, end, st, path)
                else:
                    a, b = dict(st), dict(st)
                    sa = self.block(i + 1, end if els is None else els, a, dx.band(path, c))
                    sb = self.block(els + 1, end, b, dx.band(path, dx.bnot(c))) if els is not None else "next"
                    if "break" in (sa, sb):
                        raise LoopOpaque()
                    self.join(st, c, a, b)
                if status == "break":
                    return "break"
                i = end + 1
                continue
            if op == "loop":
                i = self.loop(i, st, path)
                continue
            if op == "switch":
                i = self.switch(i, st, path)
                continue
            if op in ("case", "default", "endif", "endloop", "endswitch", "else"):
                i += 1
                continue
            if op == "break":
                return "break"
            if op in ("breakc_nz", "breakc_z", "continuec_nz", "continuec_z", "continue"):
                c = B(self.get(args[0], 0, st)) if args else True
                if op.endswith("_z"):
                    c = dx.bnot(c)
                if op.startswith("continue"):
                    if c is False:
                        i += 1
                        continue
                    raise LoopOpaque()
                if c is True:
                    return "break"
                if c is not False:
                    raise LoopOpaque()
                i += 1
                continue
            if op == "ret":
                st[RET] = True
                return "ret"
            if op in ("retc_nz", "retc_z"):
                c = B(self.get(args[0], 0, st))
                st[RET] = dx.bor(st[RET], dx.bnot(c) if op.endswith("_z") else c)
                i += 1
                continue
            self.step(op, deco, args, line, st, path)
            i += 1
        return "next"

    def join(self, st, cond, a, b):
        """The state after an if: cond ? a : b. A vertex program's branch that only writes constants to its outputs and
        returns is the early-out of a hidden instance (its triangles are dropped): not the program's outputs."""
        if self.p.stage == "vs" and (a[RET] is True) != (b[RET] is True):
            gone, kept = (a, b) if a[RET] is True else (b, a)
            changed = [v for k, v in gone.items() if k != RET and k[0] == "o" and st.get(k) is not v]
            if changed and all(v[0] != "x" and (is_num(v[1]) or isinstance(v[1], bool)) for v in changed):
                self.p.early_out = True
                st.clear()
                st.update(kept)
                return
        for key in set(a) | set(b):
            va, vb = a.get(key), b.get(key)
            if key == RET:
                st[RET] = dx.select(cond, va, vb)
            elif isinstance(key, tuple) and key[0] == "xall":
                if va is not None or vb is not None:
                    self.opaque += 1
                    st[key] = self.opaque
            elif va is None or vb is None:
                st[key] = va if vb is None else vb
            else:
                st[key] = merge(cond, va, vb)

    def loop(self, i, st, path):
        _, end, _ = self.p.match[i]
        snapshot, discards = dict(st), len(self.discards)
        try:
            for _ in range(MAX_UNROLL):
                status = self.block(i + 1, end, st, path)
                if status in ("break", "ret"):
                    return end + 1
            raise LoopOpaque()
        except LoopOpaque:
            if not dx.OPAQUE_LOOPS:
                raise ValueError("Loop not supported: " + self.p.instructions[i + 1][3])
            st.clear()
            st.update(snapshot)
            del self.discards[discards:]
            for key in sorted(self.p.written(i + 1, end), key=str):
                self.opaque += 1
                if key[0] == "xall":
                    st[key] = self.opaque
                else:
                    node = E("loopcarried", "L%d:%s%s.%s" % (i, key[0], key[1], XYZW[key[2]]))
                    st[key] = ("x", node, node)
            return end + 1

    def switch(self, i, st, path):
        _, end, labels = self.p.match[i]
        ins = self.p.instructions
        selector = self.n(ins[i][2][0], 0, st)
        groups, k = [], 0  # (values or None for default, body start)
        while k < len(labels):
            values, start = [], labels[k]
            while k < len(labels) and labels[k] == start + len(values):
                op, _, args, _ = ins[labels[k]]
                values.append(None if op == "default" else I(args[0].values[0]))
                k += 1
            groups.append((values, start + len(values)))
        bounds = [g[1] for g in groups[1:]] + [end]
        if is_num(selector):
            pick = next((n for n, (values, _) in enumerate(groups) if any(v is not None and v == selector for v in values)),
                        next((n for n, (values, _) in enumerate(groups) if None in values), None))
            if pick is not None:
                self.block(groups[pick][1], end, st, path)
            return end + 1
        result, conditions = None, []
        states = []
        for (values, start), stop in zip(groups, bounds):
            cond = False
            for v in values:
                if v is not None:
                    cond = dx.bor(cond, dx.cmp("icmp", "eq", selector, v))
            branch = dict(st)
            status = self.block(start, stop, branch, path)
            if status != "break" and stop != end:
                raise ValueError("Switch case falls through: " + ins[i][3])
            states.append((None in values, cond, branch))
        default = next((s for is_default, _, s in states if is_default), dict(st))
        result = default
        for is_default, cond, branch in reversed(states):
            if is_default:
                continue
            merged = {}
            self.join(merged, cond, branch, result)
            result = merged
        st.clear()
        st.update(result)
        return end + 1

    # ----- instructions
    def step(self, op, deco, args, line, st, path):
        name = op
        for part in ("_aoffimmi", "_indexable"):
            name = name.replace(part, "")
        sat = name.endswith("_sat")
        if sat:
            name = name[:-4]

        def done(v):
            return dx.unary(7, v) if sat else v

        if name in IGNORED:
            return
        d = args[0] if args else None
        if name == "mov":
            src = args[1]
            if sat or src.neg or src.abs:
                self.each(d, lambda c: ("f", done(self.f(src, c, st))), st)
            else:
                self.each(d, lambda c: self.get(src, c, st), st)
        elif name in FLOAT_BINARY:
            fn = FLOAT_BINARY[name]
            self.each(d, lambda c: ("f", done(fn(self.f(args[1], c, st), self.f(args[2], c, st)))), st)
        elif name == "mad":
            self.each(d, lambda c: ("f", done(dx.add(dx.mul(self.f(args[1], c, st), self.f(args[2], c, st)), self.f(args[3], c, st)))), st)
        elif name in ("dp2", "dp3", "dp4"):
            count = int(name[2])
            a = [self.f(args[1], k, st) for k in range(count)]
            b = [self.f(args[2], k, st) for k in range(count)]
            result = None
            if count == 3 and dx.ROWDOT:
                for row, other in ((a, b), (b, a)):
                    if all(isinstance(v, E) and v.op == "in" for v in row) and len({(v.args[0], v.args[1]) for v in row}) == 1 \
                            and [v.args[2] for v in row] == [0, 1, 2] and not all(isinstance(v, E) and v.op == "in" for v in other):
                        result = E("rowdot", row[0].args[0], row[0].args[1], tuple(other))
                        break
            if result is None:
                result = 0.0
                for x, y in zip(a, b):
                    result = dx.add(result, dx.mul(x, y))
            result = done(result)
            self.each(d, lambda c: ("f", result), st)
        elif name in FLOAT_UNARY:
            code = FLOAT_UNARY[name]
            self.each(d, lambda c: ("f", done(dx.unary(code, self.f(args[1], c, st)))), st)
        elif name == "rcp":
            self.each(d, lambda c: ("f", done(dx.div(1.0, self.f(args[1], c, st)))), st)
        elif name == "sincos":
            src = args[2]
            sines = [(c, ("f", dx.unary(13, self.f(src, c, st)))) for c in (args[0].mask() if args[0].kind != "null" else [])]
            cosines = [(c, ("f", dx.unary(12, self.f(src, c, st)))) for c in (args[1].mask() if args[1].kind != "null" else [])]
            for c, v in sines:
                self.put(args[0], c, v, st)
            for c, v in cosines:
                self.put(args[1], c, v, st)
        elif name in FLOAT_COMPARE:
            pred = FLOAT_COMPARE[name]
            self.each(d, lambda c: ("b", dx.cmp("fcmp", pred, self.f(args[1], c, st), self.f(args[2], c, st))), st)
        elif name in INT_COMPARE:
            pred = INT_COMPARE[name]
            self.each(d, lambda c: ("b", dx.cmp("icmp", pred, self.n(args[1], c, st), self.n(args[2], c, st))), st)
        elif name == "movc":
            def choose(c):
                cond = B(self.get(args[1], c, st))
                a = self.modified(args[2], c, st)
                b = self.modified(args[3], c, st)
                if cond is True:
                    return a
                if cond is False:
                    return b
                value = merge(cond, a, b)
                return ("f", done(F(value))) if sat else value
            self.each(d, choose, st)
        elif name in ("and", "or"):
            self.each(d, lambda c: self.logic(name, self.get(args[1], c, st), self.get(args[2], c, st)), st)
        elif name == "not":
            def invert(c):
                v = self.get(args[1], c, st)
                return ("b", dx.bnot(v[1])) if v[0] == "b" else ("i", dx.intop("xor", I(v), 0xffffffff, "i32"))
            self.each(d, invert, st)
        elif name in INT_BINARY:
            kind = INT_BINARY[name]
            self.each(d, lambda c: ("i", dx.intop(kind, self.n(args[1], c, st), self.n(args[2], c, st), "i32")), st)
        elif name == "ineg":
            self.each(d, lambda c: ("i", dx.intop("sub", 0, self.n(args[1], c, st), "i32")), st)
        elif name in INT_MINMAX:
            code = INT_MINMAX[name]
            self.each(d, lambda c: ("i", minmax(code, self.n(args[1], c, st), self.n(args[2], c, st))), st)
        elif name in ("imul", "umul"):
            low = args[1]
            if low.kind != "null":
                self.each(low, lambda c: ("i", dx.intop("mul", self.n(args[2], c, st), self.n(args[3], c, st), "i32")), st)
            if args[0].kind != "null":
                raise ValueError("High half of a multiplication: " + line)
        elif name == "imad":
            self.each(d, lambda c: ("i", dx.intop("add", dx.intop("mul", self.n(args[1], c, st), self.n(args[2], c, st), "i32"),
                                                  self.n(args[3], c, st), "i32")), st)
        elif name == "udiv":
            quotient = [(c, ("i", dx.intop("udiv", self.n(args[2], c, st), self.n(args[3], c, st), "i32")))
                        for c in (args[0].mask() if args[0].kind != "null" else [])]
            remainder = [(c, ("i", dx.intop("urem", self.n(args[2], c, st), self.n(args[3], c, st), "i32")))
                         for c in (args[1].mask() if args[1].kind != "null" else [])]
            for c, v in quotient:
                self.put(args[0], c, v, st)
            for c, v in remainder:
                self.put(args[1], c, v, st)
        elif name == "ubfe":
            def extract(c):
                width, offset, src = self.n(args[1], c, st), self.n(args[2], c, st), self.n(args[3], c, st)
                if not (is_num(width) and is_num(offset)):
                    return ("i", E("ubfe", width, offset, src))
                width, offset = width & 31, offset & 31
                if width == 0:
                    return ("i", 0)
                return ("i", dx.intop("and", dx.intop("lshr", src, offset, "i32"), (1 << width) - 1, "i32"))
            self.each(d, extract, st)
        elif name == "countbits":
            def count(c):
                v = self.n(args[1], c, st)
                return ("i", bin(v & 0xffffffff).count("1") if is_num(v) else E("bits31", v))
            self.each(d, count, st)
        elif name in ("ftoi", "ftou"):
            kind = "fptosi_i32" if name == "ftoi" else "fptoui_i32"
            self.each(d, lambda c: ("i", to_int(kind, self.f(args[1], c, st))), st)
        elif name in ("itof", "utof"):
            kind = "sitofp_float" if name == "itof" else "uitofp_float"
            self.each(d, lambda c: ("f", done(to_float(kind, self.n(args[1], c, st)))), st)
        elif name == "f16tof32":
            self.each(d, lambda c: ("f", E("f16tof32", self.n(args[1], c, st))), st)
        elif name in ("discard_nz", "discard_z"):
            c = B(self.get(args[0], 0, st))
            if name == "discard_z":
                c = dx.bnot(c)
            self.discards.append(dx.band(dx.band(path, dx.bnot(st[RET])), c))
        elif name in SAMPLES:
            self.sample(SAMPLES[name], name, deco, args, st)
        elif name in ("ld", "ld_structured", "ld_raw", "ld_uav_typed", "ld2dms"):
            self.load(name, args, st)
        elif name == "imm_atomic_alloc":
            self.opaque += 1
            node = E("uavcounter", self.opaque)
            self.each(d, lambda c: ("x", node, node), st)
        elif name in ("resinfo", "bufinfo", "sampleinfo", "samplepos"):
            self.opaque += 1
            node = E("resourceinfo", name, self.opaque)
            self.each(d, lambda c: ("x", E("ch", node, c), E("ch", node, c)), st)
        else:
            raise ValueError("Unhandled instruction: " + line)

    def modified(self, operand, c, st):
        """A source value with its sign and absolute-value modifiers (they make it a float)."""
        if operand.neg or operand.abs:
            return ("f", self.f(operand, c, st))
        return self.get(operand, c, st)

    def logic(self, name, a, b):
        """and / or: on conditions they are logic; a condition and-ed with a value selects that value or 0."""
        if a[0] == "b" and b[0] == "b":
            return ("b", (dx.band if name == "and" else dx.bor)(a[1], b[1]))
        if name == "and" and "b" in (a[0], b[0]):
            cond, other = (a, b) if a[0] == "b" else (b, a)
            if other[0] == "f":
                return ("f", dx.select(cond[1], other[1], 0.0))
            if other[0] == "x":
                return ("x", dx.select(cond[1], other[1], 0.0), dx.select(cond[1], other[2], 0))
            return ("i", dx.select(cond[1], I(other), 0))
        return ("i", dx.intop(name, I(a), I(b), "i32"))

    def texture(self, operand):
        slot = operand.index
        return slot, self.p.texture_types.get(slot, "x")

    def result(self, dest, source, sample, kind, st):
        def channel(c):
            node = E("ch", sample, source.component(c))
            return ("x", node, node) if kind == "x" else (kind, node)
        self.each(dest, channel, st)

    def sample(self, kind, name, deco, args, st):
        dest, coords, source = args[0], args[1], args[2]
        slot, tag = self.texture(source)
        dim = next((DIMENSIONS[x.strip()] for x in deco if x.strip() in DIMENSIONS), None)
        count = dim[1] if dim else {"2d": 2, "3d": 3, "cube": 3, "2darray": 3, "cubearray": 4, "1d": 1}.get(self.p.texture_dims.get(slot), 2)
        values = tuple(self.f(coords, k, st) for k in range(count))
        extra = ()
        if name == "sample_l":
            extra = (("lod", self.f(args[4], 0, st)),)
        elif name == "sample_b":
            extra = (("bias", self.f(args[4], 0, st)),)
        self.result(dest, source, E("tex", kind, slot, values, extra), tag, st)

    def load(self, name, args, st):
        dest = args[0]
        if name == "ld_structured":
            source = args[3]
            coords = (self.n(args[1], 0, st), self.n(args[2], 0, st))
            kind = "bufferLoad"
        elif name == "ld_raw":
            source = args[2]
            coords = (self.n(args[1], 0, st),)
            kind = "bufferLoad"
        else:
            source = args[2]
            dim = self.p.texture_dims.get(source.index, "2d")
            if source.kind == "u" or dim == "buf":
                coords, kind = (self.n(args[1], 0, st),), "bufferLoad"
            else:
                count = {"1d": 1, "2d": 2, "2dMS": 2, "3d": 3, "2darray": 3, "1darray": 2}.get(dim, 2)
                coords = (self.n(args[1], 3, st),) + tuple(self.n(args[1], k, st) for k in range(count))
                kind = "textureLoad"
        slot, tag = (source.index, "x") if source.kind == "u" else self.texture(source)
        if source.kind == "u":
            slot = "u%d" % source.index
        self.result(dest, source, E("tex", kind, slot, coords, ()), tag, st)


def evaluate_ps(text, cbuffers):
    prog = Program(text)
    ev = Evaluator(prog, cbuffers).run()
    return prog, ev
