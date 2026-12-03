"""The games An's Garage reads. Every exported document names its game ("Game", written by An's Garage for Frosty);
what was read or measured in one game is not assumed for the other."""

TITLES = {"unbound": "NFS Unbound", "heat": "NFS Heat"}
# A car's collection and its shader groups start with the game's short name ("Heat | ...").
LABELS = {"unbound": "Unbound", "heat": "Heat"}


def of(document):
    """The game an exported document, a restored material's state or an assembled car (its collection) is from. One
    from before 1.3.0 names none: NFS Unbound, the only game then."""
    game = document.get("Game", "unbound") if isinstance(document, dict) else document.get("ans_garage_game", "unbound")
    if game not in TITLES:
        raise ValueError("Unknown game %r: update An's Garage for Blender" % (game,))
    return game
