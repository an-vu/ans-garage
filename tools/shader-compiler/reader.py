"""The reader for the selected game's shader programs (games.py): DXC disassembly of DXIL, or D3D11 assembly.

Both readers give the same formula graph (dxil_eval.E nodes), so everything after them is shared.
"""
import re

import dxbc_eval
import dxil_eval
import games


def d3d11():
    return games.fact("Bytecode") == "dxbc"


def evaluate(text, cbuffers):
    """(program, evaluator) of a disassembled program with the given constant-buffer values."""
    return (dxbc_eval if d3d11() else dxil_eval).evaluate_ps(text, cbuffers)


def lookups(program):
    """{table name: values} of the program's constant tables, as its lookup nodes name them."""
    if d3d11():
        return program.lookups
    return {name.split("?")[1].split("@")[0]: values for name, values in program.globals.items()}


def pixel_kind(text):
    """What a pixel program draws: "gbuffer" (four or more render targets), "forward" (dual-source glass: colour in
    target 0, per-channel transmittance in target 1, no discard), "lit" (NFS Heat: lit colour and opacity in target 0,
    and target 2, no discard; a surface only when lit_surface finds its material conversion) or None.
    Unbound's glass programs write two targets. Heat's write targets 0 and 1, or 0, 1 and 2 (the light lenses; what
    target 2 holds is unchecked). Heat's lit programs write depth, 0, 1 and the opacity to target 2 (read in the
    grille programs; what the target is for is unchecked)."""
    if d3d11():
        head = text.split("ps_5_0")[0].split("Output signature")[-1]
        targets = {int(n) for n in re.findall(r"^// SV_Target\s+(\d+)", head, re.M)}
        if len(targets) >= 4:
            return "gbuffer"
        if re.search(r"^\s*discard_n?z\b", text, re.M):
            return None
        return "forward" if {0, 1} <= targets else "lit" if targets == {0, 2} else None
    targets = len(re.findall(r"^; SV_Target\s+\d+\s+xyzw", text.split("define void")[0], re.M))
    if targets >= 4:
        return "gbuffer"
    return "forward" if targets == 2 and "dx.op.discard" not in text else None


def constant_buffers(text):
    """([bind index as text], [size in bytes]) of the program's constant buffers, in the order they are declared."""
    if d3d11():
        found = re.findall(r"^\s*dcl_constantbuffer CB(\d+)\[(\d+)\]", text, re.M | re.I)
        return [b for b, _ in found], [16 * int(n) for _, n in found]
    sizes = [int(x) for x in re.findall(r"^;\s+\[(\d+) x i8\]", text.split("define void")[0], re.M)]
    return re.findall(r"^;\s+cbuffer\s+NA\s+NA\s+CB\d+\s+cb(\d+)", text, re.M), sizes
