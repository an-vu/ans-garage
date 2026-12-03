"""The games the shader compiler works on: where each one's shader data is and what differs between them.

The game is chosen with --game on compile_all.py (default: unbound) and kept in the ANS_GARAGE_GAME environment
variable, so the worker processes follow it. Each game's data is in <shader_data_dir>/<game>.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from settings import path as setting  # noqa: E402

# Database: format version of the vehicle shader database (parse_database.py), with the SHA-256 of the file compiled.
# Bytecode: what the game's shader programs are: "dxil" (DXC disassembly, dxil_eval.py) or "dxbc" (D3D11 assembly,
#   dxbc_eval.py).
# ViewBind, ViewSemantics: the per-view constant buffer and the registers whose meaning is known.
# ViewMatrix: (rows of the view matrix, row of the camera position) in that buffer, where a vertex program's
#   camera-space position is recognised.
# VerifiedOutputs: vertex outputs the pattern rules can't name, identified numerically:
#   (vertex program, output row, column) -> semantic.
GAMES = {
    "unbound": {
        "Title": "NFS Unbound", "Database": 293,
        "DatabaseSha256": "db8ac19bb35c4cc8dd9a19e06c0dade4e74e3972d1f653a47b8a996ec6572096",
        "Bytecode": "dxil", "Disassembler": "DXC",
        "ViewBind": 2,  # per-view constants (3744 bytes)
        "ViewSemantics": {(41, 0): "CameraPos.x", (41, 1): "CameraPos.y", (41, 2): "CameraPos.z", (0, 2): "Time"},
        "ViewMatrix": ((16, 17, 18), 41),
        # e797477f and c3873ad2 (caliper badge): row 1 = normalize(spin rotation about X of the object normal), so .x is
        # the object normal's x for any spin angle; both match 6fa9a803's recognised ObjectNormal.x (normalized) to
        # 2e-16 over 2000 random tangent-space inputs and angles. (The skinned badge program de1cb89d reads bone
        # buffers: not verified.)
        "VerifiedOutputs": {("e797477f-bf3f-f595-6cf2-3d35a459885f", 1, 0): "ObjectNormal.x",
                            ("c3873ad2-6a06-4d31-0c81-7c121d10aa61", 1, 0): "ObjectNormal.x"},
    },
    "heat": {
        "Title": "NFS Heat", "Database": 271,
        "DatabaseSha256": "a89928d815e333db87f321db02b14569c2ecd7f10fb1790398992eb0cd4dc02f",
        "Bytecode": "dxbc", "Disassembler": "D3D11",
        "ViewBind": 2,
        # Read in the programs, not in a frame capture (unchecked): vertex programs subtract cb2[37] from the world
        # position before the rows cb2[14..17] give the clip position, and pixel programs take the view vector from it;
        # cb2[0].z scrolls the wet effect's noise, the register Unbound has its clock in.
        "ViewSemantics": {(37, 0): "CameraPos.x", (37, 1): "CameraPos.y", (37, 2): "CameraPos.z", (0, 2): "Time"},
        "ViewMatrix": None,
        "VerifiedOutputs": {},
    },
}
NAME = os.environ.get("ANS_GARAGE_GAME", "unbound")


def select(name):
    """Compile for this game from here on (also in the worker processes started later)."""
    global NAME
    if name not in GAMES:
        raise SystemExit("Unknown game %r (%s)" % (name, ", ".join(GAMES)))
    NAME = os.environ["ANS_GARAGE_GAME"] = name


def fact(key):
    return GAMES[NAME][key]


def data():
    """The game's shader data folder: game-derived inputs (disassembly, parsed shader database); never committed."""
    return setting("shader_data_dir") / NAME
