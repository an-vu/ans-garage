"""Read-only D3D11 bytecode disassembly via d3dcompiler_47.dll (D3DDisassemble), with literals as exact bit patterns
(the default prints floats with six decimals).
usage: disassemble_dxbc.py <bytecode dir with index.json> <asm dir> [d3dcompiler_47.dll]"""
import ctypes as c
import hashlib
import json
import struct
import sys
from pathlib import Path

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
dll = c.WinDLL(sys.argv[3] if len(sys.argv) > 3 else "d3dcompiler_47.dll")
dst.mkdir(exist_ok=True)
disassemble = dll.D3DDisassemble
disassemble.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_char_p, c.POINTER(c.c_void_p)]
disassemble.restype = c.c_long
HEX_LITERALS = 0x80  # D3D_DISASM_PRINT_HEX_LITERALS


def method(obj, index, result, *args):
    return c.WINFUNCTYPE(result, c.c_void_p, *args)(c.cast(obj, c.POINTER(c.POINTER(c.c_void_p)))[0][index])


report, failed = [], 0
for item in json.loads((src / "index.json").read_text()):
    data = (src / item["File"]).read_bytes()
    off = data.find(b"DXBC")
    size = struct.unpack_from("<I", data, off + 24)[0]
    blob = data[off:off + size]
    out = c.c_void_p()
    hr = disassemble(blob, len(blob), HEX_LITERALS, None, c.byref(out))
    if hr < 0:
        failed += 1
        print("FAIL", item["Name"], hex(hr & 0xffffffff))
        continue
    text = c.string_at(method(out, 3, c.c_void_p)(out), method(out, 4, c.c_size_t)(out)).rstrip(b"\0").decode("utf-8", "replace")
    method(out, 2, c.c_uint)(out)
    guid = item["Name"].split("/")[-1]
    (dst / (guid + ".asm")).write_text(text, encoding="utf-8")
    report.append({**item, "Offset": off, "Length": size, "SHA256": hashlib.sha256(blob).hexdigest(), "Lines": len(text.splitlines())})
(dst / "disassembly-index.json").write_text(json.dumps(report, indent=1))
print("disassembled", len(report), "failed", failed)
