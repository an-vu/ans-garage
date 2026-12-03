"""Reads a Frostbite vehicle shader database (IShaderDatabase resource) into the JSON the shader compiler works from.

usage: parse_database.py <shaderdb.bin> <out.json>
       parse_database.py <shaderdb.bin> --check <parsed.json>     compare with an existing parsed.json
       parse_database.py <shaderdb.bin> --probe                   parse as far as it goes and say where it stopped
Format versions 293 (NFS Unbound) and 271 (NFS Heat). The output holds names, keys, indices and default values only:
no shader code.
"""
import json
import struct
import sys
import uuid
from pathlib import Path


class Reader:
    def __init__(self, data, pos=0):
        self.data, self.pos = data, pos

    def take(self, fmt):
        values = struct.unpack_from("<" + fmt, self.data, self.pos)
        self.pos += struct.calcsize("<" + fmt)
        return values

    def u32(self):
        return self.take("I")[0]

    def raw(self, n):
        self.pos += n
        return self.data[self.pos - n:self.pos]

    def guid(self):
        return str(uuid.UUID(bytes_le=self.raw(16)))


def text(raw):
    return raw.split(b"\0", 1)[0].decode("ascii")


# Per format version: the size of an external value and of an external texture record in a constants block, and
# whether parameters are identified by a GUID key (293) or by a 32-bit hash that follows the name (271).
# Solution: (record size, index slots, first constants slot, offset of the id).
# Shader: (bytes of the raw block, words of an external texture's parameter key).
FORMATS = {293: {"ExternalValue": 80, "ExternalTexture": 64, "GuidKeys": True, "SizedSections": True,
                 "Solution": (272, 16, 8, 224), "PermutationTail": 12, "Shader": (284, 4)},
           271: {"ExternalValue": 60, "ExternalTexture": 40, "GuidKeys": False, "SizedSections": False,
                 "Solution": (176, 10, 5, 160), "PermutationTail": 0, "Shader": (104, 2)}}
TEXTURE = 16


def parameter(r, fmt):
    """(key, name) of an external value or texture. Format 271 has no GUID: its key is the hash, as 8 hex digits."""
    if fmt["GuidKeys"]:
        key = r.guid()
        return key, text(r.raw(32))
    name = text(r.raw(32))
    return "%08x" % r.u32(), name


def constants(data, offset, fmt):
    """One constants block: its default textures and the values and textures a material can set."""
    r = Reader(data, offset)
    size, = r.take("Q")
    starts = r.take("6Q")  # values, textures, external values, external textures, two kinds not read here
    count, value_start = r.take("2H")
    counts = list(r.take("6B"))
    block = {"Offset": offset, "Size": size, "ConstantCount": count, "ValueStart": value_start, "Counts": counts,
             "Values": [], "Textures": [], "ExternalValues": [], "ExternalTextures": []}
    if counts[0]:
        raise ValueError("Constants block at %d has plain values: their record is unknown" % offset)
    for i in range(counts[1]):
        t = Reader(data, offset + starts[1] + i * TEXTURE)
        h, index, kind = t.take("I2B")
        block["Textures"].append({"Hash": h, "Index": index, "Type": kind})
    for i in range(counts[2]):
        at = offset + starts[2] + i * fmt["ExternalValue"]
        v = Reader(data, at)
        key, name = parameter(v, fmt)
        index, array, width, required, kind = v.take("2H3Bx")
        value = list(v.take("4f"))
        record = {"Offset": at, "ParameterKey": key, "Name": name, "Index": index, "ArraySize": array, "Width": width,
                  "Required": required, "Type": kind, "Value": value}
        if fmt["GuidKeys"]:
            record["Unknown"] = v.raw(8).hex()
        block["ExternalValues"].append(record)
    for i in range(counts[3]):
        at = offset + starts[3] + i * fmt["ExternalTexture"]
        t = Reader(data, at)
        key, name = parameter(t, fmt)
        index, kind, flags = t.take("H2B")
        record = {"Offset": at, "ParameterKey": key, "Name": name, "Index": index, "Type": kind, "Flags": flags}
        if fmt["GuidKeys"]:
            record["Unknown"] = t.raw(12).hex()
        block["ExternalTextures"].append(record)
    return block


def functions(r, fmt):
    """The engine's constant, texture and buffer functions: which engine value goes into which register."""
    out = {}
    if fmt["SizedSections"]:
        r.u32()  # byte size
    out["ConstantFunctions"] = []
    for _ in range(r.u32()):
        items, registers = r.take("2H")
        out["ConstantFunctions"].append({"Registers": registers, "Items": [list(r.take("2B2H")) for _ in range(items)]})
    if fmt["SizedSections"]:
        r.u32()
    out["TextureFunctions"] = [[list(r.take("4B")) for _ in range(r.u32())] for _ in range(r.u32())]
    if fmt["SizedSections"]:
        r.u32()
    out["BufferFunctions"] = [[list(r.take("3B")) for _ in range(r.u32())] for _ in range(r.u32())]
    return out


def permutations(r, fmt):
    out = {}
    for stage in ("Vertex", "Pixel", "Geometry", "Hull", "Domain"):
        out[stage] = []
        for _ in range(r.u32()):
            at = r.pos
            out[stage].append({"Offset": at, "Id": r.guid(), "Bytecode": r.guid(), "Constants": r.u32(),
                               "ConstantFunctions": r.u32(), "TextureFunctions": r.u32(), "BufferFunctions": r.u32()})
    r.raw(fmt["PermutationTail"])  # 293: three more counts, 0 in the vehicle database
    return out


def solutions(r, fmt):
    """One solution per (shader, state, vertex declaration): which vertex and pixel program and constants it uses."""
    size, slots, constants_slot, id_offset = fmt["Solution"]
    out = []
    for _ in range(r.u32()):
        at = r.pos
        s = Reader(r.data, at)
        state_hash, = s.take("Q")
        _, _, surface, blend = s.take("4B")
        _, state = s.take("2I")
        s.raw(4)
        indices = list(s.take("%dQ" % slots))
        s.pos = at + id_offset
        out.append({"Offset": at, "StateHash": state_hash, "Surface": surface, "Blend": blend, "State": state,
                    "VS": indices[0], "PS": indices[1], "VSConstants": indices[constants_slot],
                    "PSConstants": indices[constants_slot + 1],
                    "Indices": indices, "Id": s.guid()})
        r.pos = at + size
    return out


def shaders(r, fmt):
    raw_size, key_words = fmt["Shader"]
    out = []
    for _ in range(r.u32()):
        at = r.pos
        h, kind = r.take("2I")
        raw = r.raw(raw_size).hex()
        textures = [list(r.take("3If")) for _ in range(r.u32())]
        # parameter key (a GUID's four words, or two hashes), two indices, a scale
        external = [list(r.take("%dIf" % (key_words + 2))) for _ in range(r.u32())]
        out.append({"Offset": at, "Hash": h, "Type": kind, "Raw": raw, "Textures": textures, "ExternalTextures": external,
                    "Solutions": list(r.take("%dI" % r.u32()))})
    return out


def parse(data, progress=None):
    r = Reader(data)
    one, path, size, version, path2, quality = r.take("6I")
    if version not in FORMATS:
        raise ValueError("Shader database version %d is not supported (%s)" % (version, ", ".join(map(str, sorted(FORMATS)))))
    fmt = FORMATS[version]
    if fmt["SizedSections"]:
        r.take("2I")  # 1, byte size of the constants section
    doc = {"Path": path, "Quality": quality, "Version": version, "Constants": []}
    steps = [("Constants", None), ("Functions", lambda: functions(r, fmt)), ("Permutations", lambda: permutations(r, fmt)),
             ("Solutions", lambda: solutions(r, fmt)), ("States", lambda: [list(r.take("8I")) for _ in range(r.u32())]),
             ("Declarations", None), ("DeclarationIndices", lambda: list(r.take("%dI" % r.u32()))),
             ("Shaders", lambda: shaders(r, fmt))]
    for name, read in steps:
        start = r.pos
        if name == "Constants":
            for _ in range(r.u32()):
                block = constants(data, r.pos, fmt)
                doc["Constants"].append(block)
                r.pos += block["Size"]
        elif name == "Declarations":
            doc[name] = []
            for _ in range(r.u32()):
                n = r.u32()
                elements = [list(r.take("4B")) for _ in range(16)]
                doc[name].append(elements[:n])
        else:
            doc[name] = read()
        if progress:
            progress(name, start, r.pos, doc[name])
    doc["End"] = r.pos
    if r.pos != len(data):
        raise ValueError("Stopped at %d of %d bytes" % (r.pos, len(data)))
    return [doc]


def differences(a, b, path="", out=None, limit=12):
    """First places where two JSON values differ."""
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if type(a) is not type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        out.append("%s: %s vs %s" % (path, type(a).__name__, type(b).__name__))
    elif isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append("%s.%s: only in %s" % (path, k, "new" if k in a else "old"))
            else:
                differences(a[k], b[k], path + "." + k, out, limit)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append("%s: length %d vs %d" % (path, len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            differences(x, y, "%s[%d]" % (path, i), out, limit)
    elif a != b and not (a != a and b != b):
        out.append("%s: %r vs %r" % (path, a, b))
    return out


def size_of(value):
    return {k: len(v) for k, v in value.items()} if isinstance(value, dict) else len(value)


if __name__ == "__main__":
    data = Path(sys.argv[1]).read_bytes()
    if sys.argv[2] == "--probe":
        try:
            parse(data, lambda name, a, b, value: print("%-18s %9d .. %9d  %s" % (name, a, b, size_of(value))))
            print("parsed to the end:", len(data))
        except Exception as exc:
            print("stopped:", type(exc).__name__, exc)
        sys.exit(0)
    doc = parse(data)
    if sys.argv[2] == "--check":
        old = json.loads(Path(sys.argv[3]).read_text())
        diff = differences(doc, old)
        print("identical to %s" % sys.argv[3] if not diff else "\n".join(diff))
        sys.exit(1 if diff else 0)
    Path(sys.argv[2]).write_text(json.dumps(doc))
