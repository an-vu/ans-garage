"""Cross-check of the two readers: the same HLSL compiled to D3D11 bytecode (read by dxbc_eval) and to DXIL (read by
dxil_eval) must give formulas with the same values.

usage: crosscheck.py <dxcompiler.dll> [d3dcompiler_47.dll]
dxcompiler.dll is in NFS Unbound's game folder; d3dcompiler_47.dll is part of Windows. The test shaders are written
here; no game data is read."""
import ctypes as c
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.setrecursionlimit(100000)
import dag_tools as dt
import dxbc_eval as dq
import dxil_eval as dx

HEADER = """
cbuffer View : register(b2) { float4 view[8]; };
cbuffer Params : register(b1) { float4 pa; float4 pb; float4 pc; int4 pi; uint4 pu; };
Texture2D<float4> texA : register(t3);
Texture2D<float4> texB : register(t5);
Texture3D<float4> tex3 : register(t7);
Texture2D<uint4> texU : register(t9);
SamplerState samp : register(s0);
struct In { float4 pos : SV_Position; float4 tc[6] : TEXCOORD; };
struct Out { float4 o0 : SV_Target0; float4 o1 : SV_Target1; float4 o2 : SV_Target2; float4 o3 : SV_Target3; };
"""
TESTS = {
    "arithmetic": """
        float3 n = normalize(i.tc[1].xyz);
        float3 v = normalize(view[5].xyz - i.tc[2].xyz);
        o.o0 = float4(n * 0.5 + 0.5, saturate(dot(n, v)));
        o.o1 = lerp(pa, pb, saturate(i.tc[0].x)) * pc.x + pc.yzwx / (abs(i.tc[0].y) + 1.5);
        o.o2 = float4(min(pa.xy, i.tc[0].zw), max(pb.xy, i.tc[3].xy));
        o.o3 = float4(sqrt(abs(i.tc[3].x)), rsqrt(abs(i.tc[3].y) + 0.1), frac(i.tc[3].z * 7.0), length(i.tc[4].xyz));""",
    "rounding and transcendental": """
        float4 a = i.tc[0] * 9.0 - 4.0;
        o.o0 = float4(floor(a.x), ceil(a.y), round(a.z), trunc(a.w));
        o.o1 = float4(exp2(i.tc[1].x), log2(abs(i.tc[1].y) + 0.25), pow(abs(i.tc[1].z) + 0.5, pa.x), exp(i.tc[1].w * 0.5));
        o.o2 = float4(sin(a.x), cos(a.y), sin(a.z) * cos(a.z), log(abs(a.w) + 1.0));
        o.o3 = float4(step(pa.y, a.x), smoothstep(0.2, 0.8, i.tc[2].x), sign(a.y), fmod(abs(a.z) + 1.0, 0.75));""",
    "branches": """
        float4 r = pa;
        if (i.tc[0].x > pb.x) { r = i.tc[1] * pc; if (i.tc[0].y < 0.25) r.xy += texA.Sample(samp, i.tc[2].xy).zw; }
        else { r = texB.Sample(samp, i.tc[2].zw * pb.zw) + pa.wzyx; }
        o.o0 = r;
        o.o1 = i.tc[3].x >= i.tc[3].y ? i.tc[4] : -i.tc[5];
        o.o2 = float4(i.tc[3].z == pa.z ? 1.0 : 0.0, i.tc[3].w != pb.w ? pc.x : pc.y, any(i.tc[4].xy > 0.5) ? 2.0 : 3.0,
                      all(i.tc[4].zw < 0.5) ? 4.0 : 5.0);
        float m = (i.tc[5].x > 0.3 && i.tc[5].y < 0.7) || i.tc[5].z > 0.9 ? 1.0 : 0.0;
        o.o3 = float4(m, m * pa.x, 1.0 - m, saturate(m + i.tc[5].w));""",
    "integers": """
        uint u = (uint)(saturate(i.tc[0].x) * 255.0 + 0.25);
        uint bits = u & 16u, shifted = (u >> 3) | (u << 5), field = (u >> 2) & 7u;
        o.o0 = float4((float)bits, (float)(shifted & 1023u), (float)field, (u & 4u) != 0u ? pa.x : pb.x);
        int k = (int)(i.tc[0].y * 12.0) + pi.x;
        o.o1 = float4((float)(k * 3 + pi.y), (float)max(k, pi.z), (float)min(k, 5), (float)(-k));
        uint w = pu.x + u * 7u;
        o.o2 = float4((float)(w % 13u), (float)(w / 3u), (float)countbits(u), (float)(w ^ pu.y));
        o.o3 = float4(k > 3 ? 1.0 : 0.0, u >= pu.z ? 1.0 : 0.0, k == pi.w ? 1.0 : 0.0, (float)(u != 0u));""",
    "signed remainder and untyped merges": """
        int a = (int)floor(pa.x * i.tc[0].x * 40.0 - 20.0), b = (int)pa.y;
        float crack = pi.x != 0 ? pb.x : 0.0;
        float pick = i.tc[0].y > 0.5 ? pc.x : 0.0;
        o.o0 = float4((float)(a % b), (float)(a % 7), crack, pick);
        o.o1 = float4(pi.y != 0 ? pb.y : 1.0, i.tc[0].z > 0.25 ? 0.0 : pc.y, (float)((a + 3) % 5), 0.0);
        o.o2 = 0.0; o.o3 = 0.0;""",
    "textures": """
        float4 a = texA.Sample(samp, i.tc[0].xy * pa.xy + pa.zw);
        float4 b = texB.SampleLevel(samp, i.tc[0].zw, 2.0);
        float4 v3 = tex3.Sample(samp, i.tc[1].xyz * pb.xyz);
        uint4 raw = texU.Load(int3((int)(i.tc[2].x * 64.0), (int)(i.tc[2].y * 64.0), 0));
        o.o0 = a.zyxw * b.x;
        o.o1 = float4(a.xy * 2.0 - 1.0, v3.yz);
        o.o2 = float4((float)(raw.x & 255u), (float)(raw.y >> 4), b.zw);
        float3 nn = float3(a.xy * 2.0 - 1.0, 0.0); nn.z = sqrt(saturate(1.0 - dot(nn.xy, nn.xy)));
        o.o3 = float4(dot(nn, i.tc[3].xyz), dot(nn, i.tc[4].xyz), dot(nn, i.tc[5].xyz), a.w);""",
    "discard and masks": """
        float alpha = texA.Sample(samp, i.tc[0].xy).w * pa.x;
        clip(alpha - pb.x);
        if (i.tc[1].x < pc.x) discard;
        float3 mask = float3(i.tc[2].x > 0.5, i.tc[2].y > 0.5, i.tc[2].z > 0.5);
        o.o0 = float4(mask * pa.yzw, alpha);
        o.o1 = float4(i.tc[3].xyz * (i.tc[2].w > pb.y ? 1.0 : 0.0), 1.0);
        o.o2 = 0.0; o.o3 = pc;""",
}


def method(obj, index, result, *args):
    return c.WINFUNCTYPE(result, c.c_void_p, *args)(c.cast(obj, c.POINTER(c.POINTER(c.c_void_p)))[0][index])


def blob_bytes(blob):
    return c.string_at(method(blob, 3, c.c_void_p)(blob), method(blob, 4, c.c_size_t)(blob))


class Fxc:
    def __init__(self, path):
        self.dll = c.WinDLL(path)
        self.dll.D3DCompile.argtypes = [c.c_char_p, c.c_size_t, c.c_char_p, c.c_void_p, c.c_void_p, c.c_char_p, c.c_char_p,
                                        c.c_uint, c.c_uint, c.POINTER(c.c_void_p), c.POINTER(c.c_void_p)]
        self.dll.D3DCompile.restype = c.c_long
        self.dll.D3DDisassemble.argtypes = [c.c_void_p, c.c_size_t, c.c_uint, c.c_char_p, c.POINTER(c.c_void_p)]
        self.dll.D3DDisassemble.restype = c.c_long

    def assembly(self, source, target="ps_5_0"):
        code, errors = c.c_void_p(), c.c_void_p()
        text = source.encode()
        hr = self.dll.D3DCompile(text, len(text), b"test", None, None, b"main", target.encode(), 0, 0, c.byref(code), c.byref(errors))
        if hr < 0:
            raise ValueError("fxc: " + blob_bytes(errors).decode(errors="replace"))
        data = blob_bytes(code)
        out = c.c_void_p()
        assert self.dll.D3DDisassemble(data, len(data), 0x80, None, c.byref(out)) >= 0  # exact (hex) literals
        return blob_bytes(out).rstrip(b"\0").decode()


class Dxc:
    def __init__(self, path):
        dll = c.WinDLL(path)
        create = dll.DxcCreateInstance
        create.argtypes = [c.c_void_p, c.c_void_p, c.POINTER(c.c_void_p)]
        create.restype = c.c_long

        def make(clsid, iid):
            out = c.c_void_p()
            hr = create(c.create_string_buffer(uuid.UUID(clsid).bytes_le), c.create_string_buffer(uuid.UUID(iid).bytes_le), c.byref(out))
            assert hr >= 0, hex(hr & 0xffffffff)
            return out
        self.compiler = make("73e22d93-e6ce-47f3-b5bf-f0664f39c1b0", "8c210bf3-011f-4422-8d70-6f9acb8db617")
        self.library = make("6245d6af-66e0-48fd-80b4-4d271796748c", "e5204dc7-d18c-4c3c-bdfb-851673980fe7")

    def assembly(self, source, target="ps_6_0"):
        text = source.encode()
        buf = c.create_string_buffer(text, len(text))
        blob = c.c_void_p()
        assert method(self.library, 6, c.c_long, c.c_void_p, c.c_uint32, c.c_uint32, c.POINTER(c.c_void_p))(
            self.library, buf, len(text), 65001, c.byref(blob)) >= 0
        result = c.c_void_p()
        hr = method(self.compiler, 3, c.c_long, c.c_void_p, c.c_wchar_p, c.c_wchar_p, c.c_wchar_p, c.c_void_p, c.c_uint32,
                    c.c_void_p, c.c_uint32, c.c_void_p, c.POINTER(c.c_void_p))(
            self.compiler, blob, "test.hlsl", "main", target, None, 0, None, 0, None, c.byref(result))
        assert hr >= 0, hex(hr & 0xffffffff)
        status = c.c_long()
        method(result, 3, c.c_long, c.POINTER(c.c_long))(result, c.byref(status))
        if status.value < 0:
            errors = c.c_void_p()
            method(result, 5, c.c_long, c.POINTER(c.c_void_p))(result, c.byref(errors))
            raise ValueError("dxc: " + blob_bytes(errors).decode(errors="replace"))
        code = c.c_void_p()
        method(result, 4, c.c_long, c.POINTER(c.c_void_p))(result, c.byref(code))
        text_blob = c.c_void_p()
        assert method(self.compiler, 5, c.c_long, c.c_void_p, c.POINTER(c.c_void_p))(self.compiler, code, c.byref(text_blob)) >= 0
        return blob_bytes(text_blob).rstrip(b"\0").decode()


def roots(ev):
    out = [("RT%d.%s" % (k[0], "xyzw"[k[1]]), v) for k, v in sorted(ev.outputs.items())]
    if ev.discards:
        d = False
        for x in ev.discards:
            d = dx.bor(d, x)
        out.append(("DISCARD", d))
    return out


if __name__ == "__main__":
    dxc = Dxc(sys.argv[1])
    fxc = Fxc(sys.argv[2] if len(sys.argv) > 2 else "d3dcompiler_47.dll")
    failed = 0
    for rowdot in (False, True):
        dx.ROWDOT = rowdot
        for name, body in TESTS.items():
            source = HEADER + "Out main(In i) { Out o;" + body + "\n return o; }\n"
            _, a = dq.evaluate_ps(fxc.assembly(source), {})
            _, b = dx.evaluate_ps(dxc.assembly(source), {})
            ra, rb = roots(a), roots(b)
            if [l for l, _ in ra] != [l for l, _ in rb]:
                failed += 1
                print("FAIL %-28s outputs differ: %s vs %s" % (name, [l for l, _ in ra], [l for l, _ in rb]))
                continue
            worst = {}
            for seed in (11, 12, 13):
                for label, v in dt.compare(ra, rb, n=20000, seed=seed).items():
                    worst[label] = max(worst.get(label, 0.0), v[0])
            bad = {k: round(v, 6) for k, v in worst.items() if not v <= 1e-4}
            failed += bool(bad)
            print("%s %-28s rowdot %-5s outputs %2d | max difference %.2e%s" % (
                "FAIL" if bad else "ok  ", name, rowdot, len(ra), max(worst.values()), "  " + str(bad) if bad else ""))
    print("FAILED" if failed else "all agree")
    sys.exit(1 if failed else 0)
