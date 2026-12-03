"""What the compiled formulas keep symbolic: every parameter and texture a material can set, so the add-on can
specialize each formula with the material's own values."""

# Runtime customization parameters set per vehicle through RaceVehicleCustomizationComponentData keys.
RUNTIME_EXPOSED = {"Ext_Carpaint_Diffuse", "Ext_Carpaint_Material", "Ext_Glass_Color"}
# Runtime damage state, fixed to the undamaged static state. Evidence: the program gates the damage texture with it.
STATIC_UNDAMAGED = {"Ext_GlassDamage": [0.0, 0.0, 0.0, 0.0]}
# The material-bindable textures of the shader being compiled (every solution's), in name order; set by compile_all.py.
EXTERNAL_TEXTURES = []


def overridden_params(shader, states, ext_defaults):
    """External values kept symbolic: all of them, except the fixed static-state overrides."""
    static = {k.casefold() for k in STATIC_UNDAMAGED}
    return {v["Name"] for v in ext_defaults.values() if v["Name"].casefold() not in static}


def bindings_for(shader, states, root):
    """{texture parameter: 'image'}: every material-bindable texture stays a sample (the add-on folds the ones whose
    texels are uniform)."""
    return {n: "image" for n in EXTERNAL_TEXTURES}
