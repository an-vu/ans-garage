# Changelog

Older Frosty plugin history: `frosty/AnsGarage/CHANGELOG.md`.

## 1.6.0

One part library for the cars of both games. NFS Heat cars take their library tires, rims, plates and plate frames from NFS Unbound's export, so nothing is exported or kept twice. This replaces 1.5.0's separate NFS Heat rim library.

- **An exception to "only what the game does", on purpose:** a part from the library can be one the car's own game doesn't have (a California plate or a Falken tire on an NFS Heat car). Each NFS Heat car's report says so.
- **What NFS Heat needs exported now:** its shader textures only (`AnsGarage_Heat_ShaderTextures`). Export shared parts with NFS Heat loaded offers nothing else; the other parts are marked "(from NFS Unbound, for both games)".
- **Tires and rims** on an NFS Heat car are built by NFS Unbound's shaders, as on an NFS Unbound car, and read the car's own rim colours. The two games key their shader parameters differently (GUIDs, 32-bit handles), so a car's runtime values reach a part of the other game by parameter name (`profiles.runtime_for`).
- **Plates and frames** go on the car's own plate, drawn by NFS Heat's plate shader: the same picture and text parameters as NFS Unbound's. One difference: NFS Unbound's shader reads the text colour from the plate's picture (the texel at uv 0, 0), NFS Heat's takes it as a parameter (`TextColor`), which a library plate sets to that texel. The plate text is encoded the same way (checked in a render of the same plate and text on both games' Audi S5).
- **The plate a car is sold with** is found by its picture: exports since 1.6.0 record it (`StockPlate` in `assembly.json`). NFS Heat numbers its plate items; its cars are sold with item 12, the Florida plate, and the text "HEAT". An NFS Heat car exported before 1.6.0 keeps the mesh's placeholder plate until it is exported again.
- **What the two games have in common** (measured):
  - rims: 108 of NFS Heat's 110 rim meshes exist in NFS Unbound under the same name; 93 have the same geometry; 345 of 371 textures are identical. Only one NFS Heat rim model isn't in NFS Unbound's library (Fifteen52 Mullet 2pc);
  - plates: NFS Heat has 23 plate items; 10 show a plate that is also in the library (three with another design there: Florida, Deluxe, Palmont City). The 13 only NFS Heat has aren't in the library (Xbox, Origin, Rivals, NFS16, Dog Tag, NFS Insider, Newsletter, Cop, Payback, Origin Premier, Most Wanted, Underground, Underground 2);
  - tires: nothing in common (NFS Heat's own tire models aren't in the library);
  - shader textures: 27 of NFS Heat's 92 are identical to NFS Unbound's; each game keeps its own.
- **Still not read for NFS Heat:** liveries, paint finishes, dirt, dust and wet.
- **Tests:** the tires, rims and plates tests run on a car of either game with the one library (`tires:heat`, `rims:heat`, `plates:heat`: 22, 16 and 19 checks, the same as for NFS Unbound).

## 1.5.0

Rims for NFS Heat cars: the rim library that NFS Unbound cars have, switched on for NFS Heat. No second rim code.

- **Rim library for NFS Heat.** Export shared parts in Frosty (1.5.0) with NFS Heat loaded writes `AnsGarage_Heat_RimLibrary`: 210 rim items, 104 models of 15 real brands (NFS Unbound's 16 without Loma), found by the same rules (the brand folders under `sharedcustomizedparts/wheels`; the NFS-made drag and "ghost" wheels left out).
- **A Heat car's Wheels section has Front rims, Rear rims and All four**, as an Unbound car's. A library rim is resized to the car's factory rim with the wheel formula (the rim rule is the same in both games' wheel shaders: `wheel_fit_check.py`), the brakes follow its `BrakeDiscRatio`, and it reads the car's live rim colours. Stock brings the car's own wheel set back.
- **Each game keeps its own rim library in a scene** ("An's Garage rim library" and "An's Garage rim library (NFS Heat)"), so a car of each game can carry library rims at once.
- **A car's runtime control groups carry its game's name** ("Heat | Runtime ..."; they were named "Unbound | ..." on a Heat car).
- **Node groups both games share have a neutral name:** "An's Garage | Wheel fit", "An's Garage | Brake size" and "An's Garage | <family> | source inputs" (they were "Unbound | ..."). A car saved before keeps its old groups, which work as before.
- **Unchecked in NFS Heat**, as for its own wheels and stated in each Heat car's report: the sizes the game feeds the wheel and brake formulas. That a library rim is resized to the factory rim's diameter and width is how NFS Unbound does it (frame capture); for NFS Heat it is taken over.
- **Still not read for NFS Heat:** tires, license plates and frames, liveries, paint finishes, dirt, dust and wet.
- **Tests:** the rims test runs on either game (`rims:heat`: the Heat Audi S5 with Heat's library, the same 16 checks as `rims`).

## 1.4.1

Housekeeping after NFS Heat: one name and one test for what both games share. Nothing changes in what is built.

- **Add-on modules renamed.** The modules that serve both games lose their `unbound_` prefix: `profiles.py`, `assembly.py`, `surfaces.py`, `materials.py`, `wheels.py`, `tires.py`, `rims.py`, `plates.py`, `liveries.py`, `stance.py`, `animation.py`. Data of one game keeps its game's name (`unbound_shader_profiles.json.gz`, `heat_shader_profiles.json.gz`). The `unbound_*` properties stored in .blend files are unchanged: saved cars keep working. Older entries below name the modules as they were.
- **One vehicle test for both games.** The six NFS Heat cars run the same vehicle test as the eleven NFS Unbound cars (`vehicle:heat/<car>`), 37 checks each.
  - Moved into it from the `heat` test, as checks for a car of either game: the car's game on the car and its collection, the assembly without issues, materials from the game's own shader database, readable moving-part names, and which sidewall a tire moves.
  - Two checks that only reported now fail when wrong: every visible surface built, and no visible surface left with a reason. All 17 cars pass them.
  - The test knows what differs: NFS Heat's tire items without size thresholds, its other-sidewall rule, and which tints are live.
- **The `heat` test keeps what only NFS Heat has or lacks** (16 checks; 23 before): runtime values by handle, the grilles, the unchecked marks, and the features that are still off.
- **Found by running the vehicle test on NFS Heat:** a fitted NFS Heat tire is 3.5 mm larger at the tread and 9.1 mm smaller at the bead than the car's tire size (NFS Unbound: 0.7 mm and 2.1 mm). The formula is applied exactly; the difference is between the tire mesh and the size its item records. Whether the game feeds the fit other offsets there is unchecked, like the other wheel sizes in NFS Heat.

## 1.4.0

Grilles of NFS Heat cars. NFS Unbound is unchanged: its profiles, recompiled with this compiler, are byte-identical.

- **NFS Heat grilles are built.** Heat lights its Max and High grilles in their own pixel programs (blended, no G-buffer outputs), so there was no surface formula to read. The surface values are still in those programs, as the inputs of the engine's material conversion, which each of them computes before its lighting:
  - diffuse = base colour × (1 − metallic);
  - f0 = lerp(0.16 × reflectance², base colour, metallic), f90 = saturate(50 × dot(f0, 0.33));
  - diffuse energy = lerp(1, 1/1.51, 1 − smoothness).
- **`tools/shader-compiler/lit_surface.py`** finds the nodes that satisfy these equations, numerically, in the program's own formula graph: base colour, metallic, the dielectric f0, smoothness, the shading normal (the one normalized product with the tangent frame) and the opacity (target 0's alpha). Each has to be found exactly once; then they go through the usual simplification and proof (`compile_lit`, kind `forward_lit`). Only the full program of each pair is read (state bit 9 clear, as for glass); the reduced ones leave the conversion out.
- **Six shaders compile this way:** `CS_PBR_Grille_Max`, `CS_PBR_GrilleA_Max`, `CS_PBR_GrilleB_Max`, `CS_PBR_GrilleC_Max`, `CS_PBR_GrilleA_High`, `CS_PBR_GrilleB_High`: 14 entries, none with unresolved inputs. Heat's profiles are now 218 of 278 shaders and 681 entries (212 and 667 before; those 212 are unchanged).
- **A Heat grille, as its program computes it:**
  - opacity = saturate(normal map blue + `Darkening`) × the fog fade of transparent surfaces (built as 1, as for glass);
  - base colour = normal map blue × `DiffuseColor` (mixed to the dirt and dust colours);
  - metallic = `Metalmask`, lowered by dirt and scaled by an engine constant;
  - reflectance = 0.5 × `Brightness` × normal map blue; smoothness = `Smoothness`, lowered by dirt.
- **In Blender** a grille is a Principled material like the others, with two more inputs: Alpha (the opacity) and Specular IOR Level (the dielectric f0 / 0.08, so that Principled's f0 is the program's).
- **Unchecked in NFS Heat** (no frame capture of it yet):
  - the engine constant that scales the grilles' metalness (`cb0[1].x`): the value captured in NFS Unbound (1) is taken, and the material's evidence and the car's report say so;
  - that the game draws the full program of each pair in its main view, as NFS Unbound does for glass;
  - the blend state of the grilles.
- **Every visible surface of the six NFS Heat test cars is built:** Audi S5 128 of 128, Ford GT 137 of 137, McLaren P1 113 of 113, Diablo SV 122 of 122, Murciélago SV 105 of 105, BMW M3 E46 103 of 103.
- **Still not built, on hidden parts only:** as in 1.3.1 (the Diablo SV neons, the M3 E46 spoiler options, one skinned M3 E46 mesh, a prop mesh every car has).
- **Not recognized:** 55 other Heat shaders have lit programs without this material conversion (effects, flares, particles; of the vehicle shaders `CS_PBR_SoftPlastic_Max`, `CS_PBR_PlasticWrap_Max` and `HS_PBR_Rotor_Max`). They stay without a profile; none of the six cars uses one.
- **Tests:** the `heat` test wants every visible surface built, the grilles built from their lit programs, and the unchecked engine constant marked (23 checks).

## 1.3.1

NFS Heat light lenses, found by importing the other five cars both games have. NFS Unbound is unchanged.

- **Light lenses of NFS Heat cars are built.** Heat has two full versions of each lens program: the same formulas, but one also reads five engine 3D textures and so finds its own textures ten slots higher. The add-on compared the two by slot number, took the same texture for two different ones and refused the slot ("Permutations disagree"). It now compares by the texture each slot holds (`unbound_profiles.texture_numbers`). The main headlight covers of the Ford GT and the BMW M3 E46 were among those slots and rendered black.
- **Six NFS Heat cars imported** (Audi S5, Ford GT, McLaren P1, Lamborghini Diablo SV, Lamborghini Murciélago SV, BMW M3 E46): each exports without errors and assembles without issues. Visible surfaces built: 126 of 128, 112 of 137, 110 of 113, 115 of 122, 95 of 105 and 97 of 103. Every visible surface still missing is a grille (lit in one forward pass; see 1.3.0).
- **Still not built, on hidden parts only:**
  - the Diablo SV neons (`CS_PBR_Neons_Max`: normal encoding not recognized);
  - the M3 E46 spoiler options (`Vehicles/Shaders/Roboto/CS_Generics` is not in the vehicle shader database);
  - one hidden skinned M3 E46 mesh (no compiled program for its vertex layout);
  - a prop mesh every car has (`SH_MeshP_Tintable`: two programs that really differ, one samples a smoothness texture).
- **Tests:** the `heat` test now fails on a light lens tie.

## 1.3.0

NFS Heat, first version: a Heat car imports with its parts, part options, moving parts, stance, stock paint and materials built from Heat's own shaders. NFS Unbound works as before.

- **Each export names its game** (`Game` in `manifest.json`, `materials.json`, `assembly.json` and every shared part's index, written by An's Garage for Frosty 1.3.0). The add-on takes the game's shader profiles and rules from it. Exports, shared parts and saved cars from before 1.3.0 name none: they are NFS Unbound, the only game then, and keep working.
- **Two profile files:** `unbound_shader_profiles.json.gz` (unchanged, the old `shader_profiles.json.gz`) and `heat_shader_profiles.json.gz`, compiled from Heat's vehicle shader database (format 271, D3D11 programs): 212 of its 278 shaders, 667 entries (365 opaque, 302 glass) serving 739 vertex declarations. The other 66 have no program a surface can be read from (65) or failed to compile (1).
- **A car's collection and its shader groups start with the game's name** ("Heat | ..."); a Heat and an Unbound car can share a scene.
- **Shared parts are per game.** One shared parts folder holds both games' parts; the add-on finds each library by the game its index names. For Heat that is the shader textures (93 listed, 92 exported; the black default fails the exact-payload check as in Unbound).
- **Heat's runtime values are read by their 32-bit handles** (Unbound: GUIDs): the stock paint colour and rim colours stay live, as in Unbound; the window tint (one number in Heat) is applied as the car has it.
- **Heat's tires are fitted by Heat's own rule.** Its wheel shaders are Unbound's formula with one more case: a tire whose `g_facingParam.y` is not above 0 moves its other sidewall. Read in both games' vertex programs and checked numerically (`tools/shader-compiler/wheel_fit_check.py`); the brake size formula is the same in both.
- **Not read for Heat yet, so not offered on a Heat car:** tires, rims, license plates and frames, liveries, paint finishes, dirt, dust and wet. Their rules were read in Unbound's shaders and data only; the car keeps its own tires, rims, plate and finish, and its section says so.
- **Unchecked in Heat** (no frame capture of it yet; stated in each Heat car's report): the sizes the game feeds the wheel and brake formulas, which wheels count as right-side, the tire's sidewall size (Heat's tire items have no size thresholds: the size whose bead is nearest the rim is taken), the camera and clock registers of the view buffer, and the fog fade of glass (taken as no fog, as in Unbound).
- **Heat's windows are dark by its own shader:** the window glass is at least two-thirds opaque before the tint (Unbound's is clear), so interiors barely show.
- **Audi S5 Sportback (the test car both games have):** 122 parts, 650 of 686 material slots built, 126 of 128 visible ones. Not built: 30 grille slots (Heat's Max and High grilles are lit in one forward pass, with no surface formula to read), 4 slots whose shader permutations disagree (a tintable prop shader and one light lens), 2 hidden source wheels (their four mounted copies are built).
- **Moving-part names are read whatever the letter case of the asset name** (Heat keeps capitals: the sliders were named `sharedvehiclerigpropertyinfo_hoodopen`).
- **Fixed for both games:** an engine constant's effect on a glass formula was measured with the fog fade at random values instead of the value the material is built with; the constants read in the capture were listed under "per-wheel inputs" in a material's evidence.
- **Shader compiler** (`tools/shader-compiler`), now for either game (`--game unbound|heat`, data in `<shader_data_dir>/<game>/`):
  - `parse_database.py` reads the game's shader database resource (formats 293 and 271) into `parsed.json`; Unbound's output is byte-identical to the file used so far.
  - `dxbc_eval.py` reads D3D11 assembly into the same formula graph as `dxil_eval.py`; `disassemble_dxbc.py` makes the assembly. `crosscheck.py` compiles nine test shaders to both bytecodes and compares the two readers' formulas: they agree exactly.
  - `games.py` holds what differs between the games (database, bytecode, view buffer); `reader.py` picks the reader.
  - Unbound's profiles are byte-identical to 1.2.2's.
- **Tests:** all 22 Unbound tests pass on the unchanged test exports, and a new `heat` test (21 checks on the Heat S5: its own profiles, runtime values, wheel rule, known gaps only).

## 1.2.2

The shader compiler (`tools/shader-compiler`) and the profiles it builds. Nothing changes in the sidebar.

- **The compiler gives the same profiles every time.** Compiling the same shaders twice gave different results: its numeric proof (a value is folded to a constant when it has one value over thousands of random inputs) took part of its random texture values from Python's string hash, which changes with every start. One shader compiled to 2, 1 or 0 formulas depending on the run. It no longer uses that hash, and two compiles from scratch now give the same file, byte for byte.
- **The proof no longer finds constants by chance.** A texture read at fixed coordinates had one value per proof round, so three rounds that happened to agree counted as proof. Every sample now has its own texture contents.
- **Light lenses: "no local lights" is now stated, not found by luck.** The lens shaders' lighting loops walk the local lights around the pixel, and what they find decides between the formulas for the glass's transmittance. The profiles shipped so far held the formulas for no local lights, which the old proof reached about every second compile (the other times a lens program failed with "Transmittance depends on lighting loops", as one of the two programs of `cs_pbr_lightglassnormal_max` and of `cs_pbr_lightglassnormal_low` did in the 1.2.1 profiles). The compiler now compiles those programs for that state on purpose: the engine's light-list buffers read 0. Each such entry says so (`LocalLights`), and so does the surface evidence of every lens material built from it. 66 of the 114 glass entries; window glass doesn't read the loops. Unchecked: what the game shows with a light on a lens.
- **Vertex programs are read correctly.** 195 of the database's 1,679 vertex programs end with a block that writes zeros to every output when the instance is hidden. The compiler read those zeros as the program's outputs, took the programs for "constant stubs" and borrowed their input routing from other layouts seen in exported cars (`known-layouts.json`). Their outputs are now the real ones: no entry is flagged as a stub or uses borrowed routing (53 and 69 entries before), and `known-layouts.json` is no longer read.
- **Profiles:** 403 entries (506 before; the stub and borrowed-routing duplicates are gone) for the same 115 shaders and the same 475 vertex declarations, 451 of them without unresolved inputs, as before. Compile errors: 9 (19 before).
- **`shader_profiles.json.gz` only changes when the profiles do:** no timestamp in the gzip, no compile times in the report, texture lists in name order.
- **Compile cache:** kept per compiler version and inputs (`agnostic-cache/<key>`), so a changed compiler never reuses old results; failed shaders are tried again; results are written whole. Profiles holding a path of this machine are refused.
- **Fixed in the evaluator:** a symbolic value divided by a constant 0 stopped the compile; `icmp eq`/`ne` and unsigned min/max compare 32-bit values (a negative literal and its unsigned form are equal).
- Removed code nothing used (the stub fallback, the per-export compile mode, old helpers).
- **BMW M1: every visible surface is built** (120 of 120; 116 before). The lamp housing, black trim, one lens and one plate layer were left out for "runtime inputs": their vertex programs were among the misread ones.
- Reimport cars to get materials from the new profiles.
- **Tests:** all 22 pass on the new profiles. The other ten test cars build every visible surface, as before, with the same counts; the node test checks 130 formulas against Cycles (126 before), 61 of them with dirt, dust and wet.

## 1.2.1

- **A second car in the scene no longer takes the first car's parts.** Assembly took as source parts every object in the scene with a matching mesh, and cars share meshes (the generic tires and the single-triangle caliper are in all 11 test cars, the Brembo floating disc in 8). Importing the Diablo after the Murciélago doubled the Diablo's shared tires, discs and calipers, and moved the Murciélago's source parts into the Diablo. The same happened with rim library parts (BBS LM, Work S1 share meshes with the M3 E46's rims) and with the parts left by a cancelled import. Assembly now takes only the parts of the import that is running.
- **Each car's materials are built on their own.** The per-wheel pass after assembly rebuilt every object in the scene, so a car's report counted the other cars' material slots, listed the rim library's unbuilt templates, and every import rescanned every car. It now builds only the new car.
- **Paint, tints and rim colours belong to the export, not its folder name.** Two exports with the same folder name in different places (e.g. a re-export into another folder) shared their controls, so repainting one repainted the other. Each part now records the export it was imported from; a moved export folder keeps its controls.
- **Dirt, dust and wet in every scene.** The controls followed the scene they were first made in, so a car imported into a second scene had sliders that did nothing. They now read the sliders of the scene being shown or rendered.
- **An import or a dirt/dust/wet rebuild can't lock the sidebar any more.** A rebuild that hit an error (e.g. a part deleted meanwhile), or either one running when a file was opened or a new one made, left the run marked as busy: **Import car…** stayed hidden and every import was refused until Blender restarted.
- **New libraries show up without restarting Blender.** A library's index was read once per session, so plates or frames exported after the folder was set didn't appear. Indexes are read again when their file changes.
- **Moving parts can't be added twice, and renaming them keeps the sliders.** A build that stopped halfway left a rig that **Add moving parts** didn't see, so a second one was built; and the sliders were found by the controls object's name. The car now records the object itself, as soon as it exists; a body part or item that can't be attached is a line in the report and the rest still move.
- **Stock rims after the export folder moved** are refused with the reason, like the other rims (the car's wheels and factory rim sizes are in its export). It said Stock and changed nothing.
- **The plate's back-to-Stock button** puts the stock plate back; it opened the plate search.
- **One report per car:** tire and rim brands loaded from the libraries wrote a report of their own ("An's Garage report: bbs").
- **Shared parts:** see the Frosty changelog (exporting into the same folder again, Cancel, shader textures).
- Reimport cars to get it.
- **Tests:**
  - New **twocars** test: the Murciélago, a library rim, then the Diablo. It checks the first car and the rim library are left as they were, each car holds only its own source parts and no part is doubled, each report counts only its own car, one report per car, and the moving-parts, plate and rim fixes above.
  - Vehicle tests check each wheel has one tire mesh.
  - `run_all.py` reruns a test when the Blender version changes, when any file in the folders it reads changes (the cars' exports and the shared parts, by name, size and time), or `package_release.py` (fresh); `existing` covers the whole add-on. A test that runs over 20 minutes fails instead of stopping the run.

## 1.2.0

- **Headlight and taillight glass is built again** (broken since 1.1.8). Keeping the light tints live left the game's camera exposure (`cb2[44].w`, set at runtime) in many lens formulas, so those lenses weren't built: 5 or 6 per car on the Evija, Chiron, Integra, M3 E46, Taycan and M1, 26 on the 2021 Countach. A lens that can't take its tint live is now built with the car's stock tint (`TintNotLive` in its surface evidence), like dirt, dust and wet and liveries. On the M1, Chiron, Evija and Integra no lens takes it, so they have no headlight or taillight tint control (1.1.8 said their lens shaders don't take the tints: it was this). On the M3 E46 and Taycan the tints change only some lenses. Live tints on every lens need the exposure the game uses in the garage (a frame capture).
- **The shared parts folder survives updating the add-on.** Blender empties an add-on's preferences when it is turned off (also Remove, then Install), so after an update a car imported without setting the folder again had no shader textures: most of its materials weren't built. The folder is now also remembered in Blender's config folder (`config/ans_garage/settings.json`) and put back.
- **Importing without a shared parts folder asks first:** "No shared parts folder set", with **Import anyway** or **Cancel**; the car's report says so too.
- **Report: the slot count counts every part copy.** Copies whose material was already built weren't counted, so the BMW M1 said 742 slots with the folder set and 1333 without; both now say 1517.
- Reimport cars to get it.
- **Tests:** a vehicle test fails when a visible surface is left unbuilt by the camera exposure alone. 10 of the 11 test cars now build every visible surface (the M1: 116 of 120, as before 1.1.8). Tests run with a Blender config folder of their own.

## 1.1.9

- **BMW M1: pop-up headlights.** Its two light sequences both keep the lights turned 2.5° (they undo the tilt of the lights' hinge), so neither started at the modelled pose, and the rule "the sequence that starts at rest opens the lights" found no opening one. The opening sequence is now the one the light switch's OnTrue starts (CompareBoolEntityData; the other is started by OnFalse); it also plays the game's PopUpHeadlights_Up sound. Checked on all 13 cars with such pairs (12 with pop-up headlights, and the Integra's antenna): the same sequence as before on the other 12.
- **Dirt, dust and wet stay on a computer without the add-on.** The sliders were settings of the add-on, so a car saved dirty opened clean wherever An's Garage for Blender wasn't installed (the drivers lost what they read). They are now custom properties of the scene: the car keeps its condition, and the sliders work from Scene Properties > Custom Properties. The sidebar is unchanged.
- Reimport cars to get both.
- **Tests:** the BMW M1 is the eleventh test car; with the add-on turned off, the scene's sliders still drive the car.

## 1.1.8

- **Window, headlight and taillight tint,** as in the game's garage: colour controls under Paint and livery, with **Stock tints**. The car's tint keys drive the shaders' `Ext_Glass_Color` (windows), `Ext_Headlight_Color` and `Ext_Taillight_Tint` (lenses), matched by the game's parameter keys; stock values are the car's own (window tint from its vehicle item, light tints from its customization defaults). Light tints show only where the car's lens shaders take them (not on the Evija, Integra or Chiron).
- **Ford GT: the wing rests tucked in,** as in the game. Its wing is modelled raised and its sequences start 16-23 cm lower; the rig took the modelled pose for slider 0, so the wing sat up at rest and flew higher when moved. Parts are now attached in their modelled pose, so slider 0 is the game's rest pose.
- **Moving parts on five more cars:** pop-up headlights on the '67 Camaro, '67 Cougar and '69 Charger, the Evija's rear wing, the Pagani Huayra BC's flaps (**Air vents**, **Airbrake**). Their sequences pass through a blend with a fixed full weight, which wasn't read before.
  - **Evija:** the wing's top blade sequence starts at the spoiler's own place in the car, so it carried that position twice (the blade floated 2 m off the car). It is taken out: the blade sits flush at rest and rises on its posts.
  - **Pagani:** the wing and airbrake sequences meet in a hub that passes on whichever changed last. In Blender the flaps take the airbrake's pose once its slider leaves 0, else the wing's.
- **All cars checked:** the moving parts were read from all 187 cars with assembly data. Only the Ford GT rests away from its modelled pose; none rest off the car.
- **Cars with a Cop Edition get their assembly data** (16 cars failed: the car and its Cop Edition share one bundle). See the Frosty changelog.
- Reimport cars to get the tints and moving parts.
- **Tests:** the window tint is live on every test car, light tints where the lenses take them; parts held away from their modelled pose at rest are moved there and stay on the car (under 30 cm).

## 1.1.7

- **Stance, as in the game's garage:** a **Stance** section per car with **Ride height**, **Front camber** and **Rear camber** (0-10, the game's slider steps) and **Stock**.
  - The values are the game's: each car's stock visual-suspension item (its ride-height travel: 7 mm on the Murciélago and Ford GT up to 75 mm on the BMW M3 E46), and the physics changes each slider makes, exported by An's Garage for Frosty into `assembly.json`.
  - Ride height is stock at 10 (the top): lowering moves the body down by the car's travel and, as in the game's data, adds camber (front 0.125, rear 0.1) and pushes the wheels out (front 17.5 mm, rear 12.5 mm). The camber sliders add up to 0.2 and 20 mm.
  - In Blender the wheels rise into the body (the car stays where it is) and lean in at the top, through drivers on each wheel's Suspension empty.
  - Unchecked, to confirm in a game session: camber read as radians (0.2 = 11.5°), its top/bottom pair (equal in every car checked) taken as one angle, and tops in. Caster is not shown (no visible change at rest).
- Re-export cars (or **Add assembly to an existing export**) to get their stance.
- **Tests:** every vehicle test checks the stance: stock leaves the wheels in place, the lowest ride height lifts them by the car's travel and moves them out, front camber 10 leans the fronts in by 0.2 rad.


- **Moving parts listed front to back,** like the body parts (they were grouped by kind: aero, doors, windows, hood and boot). Each slider is placed by where its geometry sits on the car (item meshes, and the body vertices its bone moves), and a left/right pair stays together, left first. Murciélago: Hood, Left door, Right door, Left window, Right window, Air vents, Boot. The order is set when the moving parts are built, so reimport a car to get it.
- **Ford GT: rear wing and airbrake move,** as in the game. Its wing and flap blend between two sequences (wing up, and the airbrake pose) by clamp(3 × airbrake), which the moving parts didn't support ("Transform blend with a non-identity In1"). Now: **Rear wing** raises the wing on its struts, **Airbrake** tilts it up; in Blender a Copy Transforms constraint does the blend, driven by the same clamp. The wing and airbrake are told apart by the animation output that drives them (the same outputs as the P1's and Chiron's). The blend's exact interpolation in the game is unchecked (Blender's: position and rotation interpolated).
- **Tests:** every vehicle test checks the order; the Ford GT is the tenth test car.

## 1.1.5

- **Sidebar text uses the full width:** lines wrapped well before the edge (e.g. a two-word second line with plenty of room left). The wrap now uses the width Blender really gives a label (measured: the panel's width less 40 px at any sub-panel level), plus room only for an icon, a box or the ✕ beside a note.

## 1.1.4

- **Exports into a folder with accented letters work** (e.g. "Lamborghini Murciélago LP 670-4 SV (2009)", the car's own name). Frosty's FBX writer can't open such paths and wrote no meshes at all, so Blender had nothing to import. Each FBX is now written to a plain temporary folder first and moved into place. Re-export cars whose export failed.
- **Shader textures are a shared part.** The textures every car's shaders read (240 MB: swatches, grime, flakes…) were written next to each car folder, so cars exported to different places each carried a copy, and a car folder moved on its own lost them.
  - They now come from **Export shared parts...** (new first checkbox, **Shader textures**) into the shared parts folder (`AnsGarage_ShaderTextures`), where Blender finds them with the other shared parts; the preferences list them too.
  - **Export vehicle** no longer writes them, and **Find moved shared textures…** is gone.
  - Export shared parts once with Shader textures ticked and set that folder in Blender. A car without them imports, but its materials that need them aren't built, and its notes say why.
- The Frosty menu item is now just **Export shared parts...**.

## 1.1.3

- **Sidebar dropdowns fixed:** body parts and presets showed only "-", and Finish, Material, Color shift and Gloss opened a second search window after picking. Every dropdown is now a Blender menu that knows which car (and part) its row is for and runs the choice directly.
- **One report per car:** "An's Garage report: <car>" in the Text Editor replaces the import, material slot, surface and assembly reports. It is written to be read: Import, Materials (slots built, the rest grouped by reason, after every build pass), Assembly (issues, source parts no option uses), Moving parts, License plate, and how the car was built. The car's notes point to it.
- The notes on how the car was built are up to date (tire, rim and brake sizes follow the game's shaders, checked against the frame capture).
- "Set folder…" fits the Tires, Rims and Plate rows.
- **Tests:** the part, preset and paint menus are drawn and run on every test car; the import leaves exactly one report text.

## 1.1.2

Re-export the shared parts in Frosty (**Tools > An's Garage > Export shared parts...**) for the
plate frames and the new plates, and set that folder once in Blender.

### Fixes
- **Parts stay where they belong when you switch options.** On the Aventador S, spoiler set A sat under the middle of the car and its air vents were 1.8 m off.
  - Cause: Blender only updates the position of parts it shows. When the import built the moving parts, it read hidden options at their old position (the car's origin) and pinned them there.
  - Positions are now worked out from each part's own transforms. The vehicle test shows every part option of every test car one by one and checks that each part sits where the assembly placed it.
- **License plate text in each plate's own colour,** as in the game: the plate shader reads the text colour from the plate texture's top-left texel (frame capture: Lakeshore = dark red #7B0429). It was lime green on every plate.
  - Cause, in the shader compiler: its constant prover gave unknown textures the same stand-in value on every check, so a texture read at fixed coordinates looked constant and was folded away. Stand-in textures now differ per check; the plate shader and two others keep their fixed-coordinate reads.
- **The plate the game shows, not the model's placeholder.** A new import gets what the game puts on the car as sold: the plate, frame and text of its vehicle item (`RaceVehicleItemData` sub-items).
  - On all 10 cars checked: **Lakeshore**, **no frame** (no frame item, so the default no-frame textures) and the text **NFS**.
  - Before, the plate showed the model's own textures: a California-style plate, light grey in its top-left corner (so near-white text by the game's rule), with a Speedhunters frame. The game replaces both.
  - **Stock** in the plate and frame pickers means the game's plate and frame. Without the shared parts folder the placeholder stays, and the car's notes say so.
- The sidebar stopped drawing below the dirt controls with dirt/dust/wet on or with two cars in the scene, so parts, paint, wheels and plates couldn't be changed (three places).

### License plates and wheels
- **Plate frames** (picker under License plate): None, Simple; Illest (Fatlace), Mean Streets, Shirts Tucked In, German Automotive; Most Wanted, Underground. They override the plate shader's frame textures (`Ext_T_Frame_Diffuse`, `Ext_T_Frame_Normalmap`), as the game's frame items do.
- **Two more plates:** Simple (the plain plate) and Palifornia (the Palace Edition plate). The vehicle-exclusive plates (BMW i8, Corvette Grand Sport, Polestar 1) are Palm City, already in the library.
- **Plate frame for new imports:** an add-on preference (Stock, Simple or None).
- **Front and rear rims separately,** as the game's Front Rims / Rear Rims; the brakes follow each axle.

### Shared parts
- **One folder for everything every car can use.** Frosty's **Export shared parts...** exports tires, rims, plates and frames, all or one at a time, into one folder (a subfolder per library).
- In Blender, set it once: the add-on preferences' **Shared parts folder**, or **Set shared parts folder…** in a car's Wheels or License plate section. The add-on finds each library by its index file; the preferences show what was found (Tires, Rims, License plates, Plate frames, with counts).
- This replaces the three **Locate … library** buttons and the per-library folder settings.

### Sidebar
- **Blender's own sub-panels:** each car is a sub-panel named after it (the in-game name that fits: long, medium or short). Inside, like the game's garage: **Preset**, **Body parts** (front to back), **Paint and livery**, **Wheels**, **License plate**, **Moving parts**, **Materials**, **Dirt, dust and wet**. Open or closed is kept per car and saved with the file.
- Every choice is a "Name | value" row like Blender's own properties: dropdowns for the preset, each body part, factory rims, tires, finish, material, colour shift and gloss; search fields for livery, rims, plate and frame.
- **Import car…** at the top, under a short welcome line.
- **Moving parts:** **Open all** next to **Close all**.
- **Materials** (per car): the header says how many visible surfaces are built; opened, it shows the selected part's material and whether it's built. It reads the car itself, not a report text (one fresh Diablo import showed no materials box; not reproduced).
- **Dirt, dust and wet:** on and off with the checkbox in its header; it applies to every car in the scene.
- **Notes:** everything the add-on has to tell about a car sits together at the end of its section, each with an **✕** to hide it (it comes back if what it says changes): surfaces not built, assembly issues and source parts no option uses, no shared parts folder, no liveries exported. This replaces the "Limits" line and the selected-object box.
- **Tools** (folded, at the bottom): Build missing materials, Find moved car folder…, Find moved shared textures…, Refresh dirt on unhidden parts; each explained in its hover text.
- Wrapped text is measured with Blender's font at its real interface scale, so it uses the full width without running past the edge.
- Needs Blender 4.1 or later (sub-panels).

### Dirt, dust and wet
- **Faster, without freezing Blender:** turning them on or off rebuilds only the visible parts (Diablo: 116 slots instead of 923, 28 s -> 17 s), in slices with a progress bar like the import. A hidden part option catches up when it is shown (part, preset and tire switches); **Refresh dirt on unhidden parts** for parts shown by hand.

### Tests
- Every part option of every test car is checked for placement; the part and preset dropdowns are checked on every car.
- The plate test checks the game's plate, frame and text at import and finds the shared libraries in one folder.
- The sidebar is drawn with every section open, with the dirt controls on and with two cars; the rim test covers front-only and rear-only rims.

## 1.1.1

- **Caliper badges take dirt and dust,** as in the game. The badge's pixel program reads one value its vertex program computes; it is the surface normal's component along the axle (the spin doesn't change it), verified numerically against a vertex program the compiler already reads (identical to 2e-16), and now recorded in the compiler (`VERIFIED_OUTPUTS`). On the Murciélago 1 of 589 surfaces stays clean under dirt: the badge of a spare caliper that isn't on a wheel (hidden).
- 1.1.0's notes corrected: the surfaces that stayed clean were the caliper badges (brand logos), not calipers.

## 1.1.0

Built from a frame capture of the game itself (NVIDIA Nsight Graphics, the Lotus Evija in the garage): the values the
game's shaders actually receive, where the shader data alone left them open.

- **Every surface builds on all nine test cars.** The last light-glass pieces (McLaren P1 3, Diablo SV 3, BMW M3 E46 1, Integra 2, Taycan 2) and the 22 window slots that couldn't take a livery now build:
  - the game draws its light lenses with the **full** program of each full/reduced pair (state bit 9 clear). The shader compiler records the bit; the add-on picks the full one;
  - the glass shaders' engine constant (`cb0[1].x`, metal reflection strength) is **1.0** in the game.
- **Dirt and dust on lenses and calipers:** the 36 Murciélago lenses that stayed clean now take dirt and dust colour (full program). Calipers and discs get the game's per-wheel flags (front/rear, left/right), so the calipers that stayed clean take dirt now. Still clean (reason recorded): the 5 caliper badges (the brand logos on the calipers; one input their vertex program computes isn't reproduced yet). On the Murciélago 5 of 589 surfaces stay clean, down from 47; 77 others have no dirt, dust or wet in their game shaders (lamp bulbs and reflectors, small detail parts, brake discs, tiled interior).
- **Brake size:** discs and calipers are scaled like the game does it: rim diameter × the rim's BrakeDiscRatio ÷ 0.4 m, about the wheel centre (a **Brake size** modifier). Before, they kept their modelled size. A library rim brings its own ratio; Stock puts the car's back.
- **Paint finishes with the game's names:** the 13 materials of the game's paint menu (Non-Metallic, Chrome, Metallic, Fine Metalflake, Brushed Metal, Black Carbon, Carbon, Chequered Carbon, Broad Carbon, Forged Carbon, Damascus, Large Metalflake, Honey-Comb Carbon), with the game's exact values.
  - New **Color shift** (Single, Near, Opposite, Spectrum, Iridescent) and the game's Gloss / Satin / Matte values.
  - **Finish** now lists the game's 13 preset finishes (Gloss, Metallic, Chrome, Satin Metallic, Carbon, Matte Carbon, Forged Carbon, Chameleon Flake, Color Shift, Iridescent, Color Shift Carbon, Damascus, Honey-Comb Carbon); **Material** and **Color shift** set each part as in the game's PRO tab.
- **Tire width as the game does it:** a tire widens by the rim's width minus the tire mesh's width, one sidewall only (the tire shader branches on a per-wheel flag; rims use the two-sided formula). 1.0.9 used half the section-width difference on each side. Tread, bead, sidewall size and factory rims were already exact.
- **Frosty:** the rim library index records each rim's BrakeDiscRatio (re-export the rim library; older ones keep the brakes' size on a library rim).
- **Tests:** the Lotus Evija joins the vehicle tests; checks that the Wheel fit and brake size reproduce the captured values; every vehicle test checks the brake size; rim test checks the brakes follow the rim; paint test checks the preset finishes decode like the game's menu.

## 1.0.9

- **Exact tire fit:** tires are reshaped per vertex the way the game's tire shader does it, instead of scaling the whole tire.
  - The tread goes to the car's tire diameter, the bead to the rim and the sidewalls to the section width; the sidewall in between stretches. Before, the bead grew with the tire and could end up outside the rim lip (5 mm on the Murciélago's rear).
  - The game has three sidewall sizes per tire (small, medium, large) and picks one from the rim-to-tire diameter ratio. The car export now includes all three and the right one is placed (the Murciélago: small at the front, medium at the rear). Exports from before 1.0.9 hold only the small one and still import.
  - In Blender this is a **Wheel fit** geometry-nodes modifier on each tire. Its three offsets are the shader's (`g_wheelCustomizeParam` W.y, W.x + W.z, W.w), worked out from the car's tire configuration and the part sizes; the game capture will confirm the game's own values.
- **Library rims** are resized the same way: the barrel and lip to the factory rim's diameter, the back lip to its width, the hub and spokes following each rim's own vertex weights. Before, the whole rim was scaled.
- **Library tires** pick their sidewall size with their own thresholds (off-road tires use lower ones) and are fitted per vertex. Re-export the tire library to record the thresholds; older ones use the stock tire's.
- **Export options:** a **Moving parts** tick box (ticked by default). Untick it for a static model; **Add moving parts** in Blender still builds them later.
- **Export folder named after the car** (its in-game name, " (2)" etc. if it exists), instead of `Unbound_<date>_<id>`.
- **Faster import:** about twice as fast (the Murciélago: 76 s → 36 s). FBX files load into a staging scene through the FBX reader directly, mesh signatures use numpy, compiled shader checks and textures are cached. The rim library imports a brand the first time one of its rims is chosen.
- **Tests:** 12 at a time by default; `static` (static export); every vehicle test checks the scene keeps its frame rate and the stock tire fit (formula, size, sidewall choice); `tires` and `rims` check the library fit.

## 1.0.8

- **The car's own wheel sets:** a **Wheels** choice in the car's parts. 31 of the 200 cars have more than one factory set (the Aventador S has four; the BMW M3 E46 has Stock, Custom and RZR). Body kits that come with their own wheels switch them too. The game names every set "Stock", so the others show their set code.
- **Rim library:** 122 aftermarket rims from 16 real brands: 3SDM, BBS, Cosmis, Fifteen52, HRE, Loma, Nismo, Rotiform, RTR, SSR, Vorsteiner, Vossen, Watanabe, Weds, Weld Racing (incl. Rekon) and Work.
  - Exported once in Frosty (**Tools → An's Garage → Export rim library…**, about 115 MB).
  - Chosen per car in the sidebar (**Rims → Choose rim…**, Stock = the car's own wheel set).
  - NFS-made wheels are left out: turbofans, LED and "ghost" wheels, drag and off-road wheels, the generic ones. Another car's factory wheels never come from the library, as in the game.
  - A library rim is scaled from its declared size to the car's factory rim on that axle (object scale; the game resizes rims in the wheel shader).
- **Rim colors**, live per car on factory and library rims: primary and secondary, front and rear, with **Stock rim colors**.
- Library parts placed on a car (rims) are built against that car: its wheel inputs, rim paint and shared shader default textures.
- Tire and rim libraries share one import and placement helper.
- **Tests:** `rims` (library, placement, sizing, rim colors, stock); every vehicle test checks each wheel set mounts on all four wheels.

## 1.0.7

- **Paint finishes**, per car in the sidebar's new **Paint** section: the paint colour, a **Finish** list and **Stock / Gloss / Satin / Matte**.
  - The game's paint shader knows 14 finish types (`Ext_Carpaint_Material.x`); types 3–13 each use a layer of the flake/carbon texture array.
  - Names come from each layer's texture and the stock cars that use the type: Metallic flake (69 cars), Brushed metal (the DeLorean), Forged carbon, Damascus, Honeycomb carbon, four carbon weaves, two fine flakes. The game keeps its own name table in code, so the descriptive names get checked in the game capture (1.0.9).
  - Gloss levels (`.z`) are measured from the shader: Gloss = full clear coat, Satin = softer coat, Matte = no coat.
  - **Stock** is the car's own value. There's no "factory colour" list: the game has none per car (every manufacturer swatch is empty).
- **Each car has its own paint:** paint colour and finish controls are per car. Before, a second car in the scene took the first car's paint.
- **Stock liveries:** the game's own designs for a car (AI racers, rivals, story, delivery and police cars).
  - Frosty's export dialog lists the car's liveries with a tick box each (all ticked); untick the ones you don't want.
  - **Tools → An's Garage → Add liveries to an existing export…** adds skipped ones later without exporting the car again.
  - Blender: a **Livery** picker per car (None = stock paint). A livery overrides the paint shader's livery textures on every paint slot.
  - Most liveries belong to a car template in the game (the AI racer's, rival's or story car's setup). **Use its paint and plate text** gives the car that paint, finish and plate text, e.g. Rival: Medusa is gold metallic with an M3DUSA plate.
  - Window glass also reads the livery in the game, but with one on it needs an unknown lighting constant (the same as the P1/Diablo lenses): windows keep their stock look, with the reason in their evidence.
- **Fixes:**
  - texture lookups are cached per car *and* per extra texture folder, so a whole-car rebuild can't give one part another part's plate or tire textures;
  - texture overrides merge, so a plate and a livery on the same part keep each other;
  - adding liveries later merges the texture index instead of replacing it.
- **Headless tool:** `liveries` (list or add a car's liveries) and `textures` (export named textures, for research).
- **Tests:** `paint` (two cars, separate paint, finishes) and `liveries` (apply, switch, none, windows stay stock, plate kept).

## 1.0.6

- **Dirt, dust and wet:** a car still imports clean and dry. **Add dirt, dust and wet** in the sidebar rebuilds its surfaces with three 0–1 sliders (**Remove** goes back).
  - The sliders drive the game's own formulas, which the game sets while driving.
  - The paint and body shaders have their own dirt and dust colours built in (dirt 0.0331, dust 0.139). The light lenses read the colour at runtime and get the same values, so lens and body match.
  - **Wet** follows the rising edge of the shaders' rain cycle: rain phase 0.6 + 0.1 × Wet, and 0 when dry.
  - The sliders can be keyframed: each one drives its node group through a driver, so keyframed values play back and render.
  - Surfaces that can't take the controls stay built clean, with the reason in their evidence. On the Murciélago that is 47 of 589:
    - 36 light-glass slots: every light-glass shader has a full program (dirt and dust tint the lens) and a reduced one (amount only). They agree when clean but not when dirty, and the data doesn't say which one the game draws;
    - 11 calipers: the dust mask is read at a per-wheel coordinate (`g_brakeAndCaliperCustomizeParam.y/.z`), and the engine sets `.z` at runtime.
- **Object-space normal:** the shader compiler recognises the normal the vertex program passes before the instance transform. The dirt and dust layers use it; 36 profiles changed, and the Murciélago builds 589 slots (was 585).
- **Faster material building:** Blender updates a whole node tree after every edit, so large formulas are now built in nested groups of at most 120 nodes. Renderers flatten groups, so the result is the same.
  - The node test went from 200 s to 158 s, with twice as many cases.
  - Enabling dirt on a whole car went from 113 s to about 40 s.
- **Node test:** now fails when Blender and the Python evaluation disagree beyond 1e-3 on more than 1% of samples. It also covers every shader again with the dirt, dust and wet controls live.

## 1.0.5

- **Exports are about 85% smaller:** the Murciélago went from 443 MB to 60 MB.
  - The shared shader default textures (about 240 MB, the same for every car) are written once into a `shader-defaults` folder next to the car folders and reused by every later export. The Blender add-on already looks there.
  - Textures are no longer stored twice: the raw payload is kept only for texture arrays, cube maps and formats the DDS writer can't hold. Every DDS is still checked against it.
  - Exports already on disk keep working.
- **Exports are faster:** a second car skips the shared textures (Integra Type-R: 44 s → 38 s).
- **Imports do less repeated work:**
  - the add-on's modules and the 1.3 MB shader profiles load once instead of on every build;
  - texture paths are resolved once instead of thousands of times;
  - the assembly step no longer parses the whole `materials.json`.
- **Stock tires use the compiled tire shader**, like every other material. The separate hand-written 0.5 tire material and `tire_shader_evidence.json` are gone.
- **Removed legacy parts:**
  - Blender: the **File → Import** entries "assemble imported meshes" and "restore material slots" (the import does both), the raw "Source material variants" row switcher, and pre-Blender-4 fallbacks.
  - Frosty: the undocumented **Refresh materials of existing export...** menu.
  - Tools: old command-line entry points of the shader compiler.
- **Less duplication:**
  - the version is written once per part (`bl_info`, `Core.Version`);
  - the tire and plate libraries share one folder/index helper and one export menu helper.
- **Docs** describe the current pipeline (`docs/development-notes.md`).

## 1.0.4

- **Moving parts on more cars**, found by scanning all 200 cars' blueprints:
  - **Rear doors and rear windows** have proper slider names (Audi S5 Sportback, Charger SRT8, Crown Victoria, Explorer);
  - the **Porsche Taycan's rear wing** moves (its stage logic comes through a spoiler prefab);
  - the **Integra Type-R's radio antenna** gets an **Antenna** slider (the game's tracks call it "arial").
- **Pop-up headlights work on all 12 cars that have them:** BMW M1, Camaro SS '67, Charger R/T '69, F40, Testarossa, NSX-R, Countach 25th, Diablo SV, MX-5 '96, RX-7 Spirit R, Cougar '67, 180SX. (On the '67 Camaro, '69 Charger and Cougar these are hidden headlight covers.)
- **Tests:** the Taycan, Integra Type-R and Audi S5 Sportback are in the default suite.
- **Headless exporter:** a `scan <out.json>` mode reads every vehicle's animation graph (about a minute for 200 cars).

## 1.0.3

- **License plate library:** put a real plate on any car.
  - **Plates:** all 50 US states (plus classic Idaho), Washington DC, American Samoa, three Japanese plates, and NFS places (Lakeshore, Palm City, Rockport, Fortune Valley, Bayview, Olympic City, Palmont City, Fairhaven, Redview, Tri-City Bay, Canyon State, Sunshine Country, Merica City). No game logos, animated or themed plates.
  - **Export once in Frosty:** **Tools → An's Garage → Export license plate library...**
  - **In Blender:** use the sidebar's **License plate** section. **Choose plate…** searches the library (type "cal", "japan"...); **Stock** brings the car's own plate back. It applies to every plate on the car, in every bumper option.
- **Plate text:** **Plate text…** in the same section. Up to 7 letters, digits or spaces, drawn with the game's own embossed plate font.
  - The game packs the characters into `Ext_LicensePlateText1`/`2`: seven font cells, 0–9 then A–Z, 36 = empty.
  - Plates now default to blank. 1.0.2 showed "0000000", because the game fills the text in at runtime and its default is 0 in every cell.

## 1.0.2

- **License plates build on every car.** The plate shader comes in two versions that differ only in one texture: the printed plate font or an LED mask (`license_plate/licenseplate_ledmask_a`), a player customization. The printed plate is built, and the material records the LED version as skipped.
- **BMW-style light glass (`cs_lglass`) builds.** Its formula reads the camera exposure (`cb2[44].w`), which the renderer sets live. With the car's own material values no output changes for any exposure from 0.00001 to 100 (checked per material), so none is needed. The check is recorded on the material (`ViewConstantIndependence`); a material whose output did change would stay unbuilt.
- **Results:** Murciélago 104/104 visible surfaces built (was 103), BMW M3 E46 106/107 (was 100). The BMW's last lens has two shader versions that disagree in transmittance by up to 0.47, and nothing says which one the game uses, so it stays unbuilt.
- **Switching part options and presets is instant:** about 2 s → 0.01 s per click on the BMW M3 E46. Every switch used to rewrite the visibility of every object in the car (about 1,500), and each write made Blender re-evaluate the scene; now only changed values are written.
- **Tests:** `tests/run_all.py` runs tests in parallel (`--jobs`, default 4) and skips tests whose inputs are unchanged since they last passed. `full` forces all; `quick` runs nodes + Murciélago. The whole suite takes about 3 minutes instead of 40.

## 1.0.1

- **Item meshes are placed at their own customization component**, not only spoilers. The Diablo SV's pop-up headlights, modelled around their own origin, used to sit at the car's origin (0, 0, 0); they now sit in the nose. Geometry already in car space keeps its place, as before.
- **Pop-up headlights slider** (group *Lights*), from the game's opening sequence. The game plays an opening and a closing sequence on light events; the closing one is its reverse and is listed as skipped.
- **The file browsers for tires.json, manifest.json and textures.json show those files.** The exact-name filters hid them.
- **Sidebar:** the panel is titled **An's Garage 1.0.1**, and long text wraps to the sidebar's width instead of being cut off.
- **Kit brands read like brands:**
  - kit parts without an in-game name show "Spoiler · APR" instead of "Spoiler · apr logo";
  - the exporter finds the brand name in the game's own text: Alchemist, APR, BMW, Carbon, Chidori, Lamborghini, NexTech, Pandem;
  - Big Country Labs, missing from the game's text, is spelled by hand; any other brand the text lacks keeps its logo key, title-cased;
  - re-run the export's assembly step to get the names.
- **Frosty car picker:** a two-column table (car and folder), sortable by clicking a header; the full folder path shows on hover.

## 1.0.0

- **Moving parts:** each car gets a 0–1 slider per moving part in the An's Garage sidebar: 0 closed, 1 fully open, 0.5 halfway, keyframable like any property. **Close all** sets them back to 0.
  - **Active aero:** rear wings, their airbrake stage, and the Murciélago's shoulder air vents.
  - **Doors** (scissor, butterfly or conventional), **windows**, **hood** and **boot**.
- **The motion is the game's own:**
  - the hinge points, angles, travel and ease curves come from the vehicle blueprint's animation graph;
  - parts mounted on a moving part follow it, such as the Murciélago's door mirrors on its doors;
  - only the stock spoiler moves; aftermarket spoilers stay still, as in the game.
- **Not reproduced:** the game's speed logic (the wing rising above a set speed), body roll and exhaust shake.
- **Sliders at 0 leave the car exactly as imported.**
- **Cars imported with an earlier version:** use **Add moving parts** in the sidebar. Wings and vents also need the export re-run with An's Garage for Frosty 1.0.0, which writes their keyframes into `assembly.json` (`TrackData`).
- Results: Murciélago 7 sliders, P1 7, Chiron Sport 6, each moving its parts as in the game data.

## 0.9.0

- **Tire library:** swap a car's tires for Falken or Toyo tires at the car's own tire size, with a plain or brand-lettered sidewall.
  - Export the library once in Frosty: **Tools → An's Garage → Export tire library...**
  - Then choose the tires in the sidebar's Tires section. **Stock** brings the car's own tires back.
- **Light glass:** more headlight and taillight lenses build, including the Murciélago's orange taillight glass, which used to render as a black block.
  - A constant the game sets while running is taken as 0 when it changes the result by at most 0.1 (was 0.05).
  - Light-glass shader versions may differ by up to 0.12 in transmittance and reflectance.
  - Each material records the value it assumed and the difference it measured.
  - Lights render switched off (no glow).
- **A moved .blend file** finds its export textures again instead of failing on a broken relative path.

## 0.8.1

- **Blender stays usable while a car imports:**
  - the import runs in short steps, so the viewport keeps drawing and parts appear as they come in;
  - a progress bar in the status bar shows the stage, percent, elapsed time and a Cancel button (Esc also cancels);
  - the An's Garage sidebar tab shows the same with the vehicle name.
- **Undo is blocked until the import finishes**, because the scene is still being built.
- **Spoilers on cars with a spoiler mount** (Countach LPI 800-4, Chiron Sport, P1 and similar) are placed at the mount's position. Before, they sat inside the car at its origin, so the Countach's stock active spoiler looked missing. Geometry that is already in car space keeps its place.
- **Scripts and background mode** still import in one go.
- **Frosty plugin:** no changes; the version is kept in step at 0.8.1.

## 0.8.0

- **Faster import in Blender:**
  - Murciélago: about 5.5 min → **55 s**; BMW M3 E46: about 25 min → **1 min 47 s**. The built materials are unchanged.
  - Each texture is checked for a single flat colour once, and the answer is stored on the image. It used to be re-read for every slot: about 5,500 full pixel reads for 150 images.
  - Simplified shader formulas are shared between materials whose inputs are identical.
  - Progress shows as a percentage on the mouse cursor and as stage lines in the system console (Window → Toggle System Console).
- **Faster export in Frosty:** BMW M3 E46 export 153 s → **73 s** (identical output). Progress files are rewritten at most every 10 seconds instead of after every part, and `manifest.json` now records the seconds spent in each export stage (`Timings`).
- **New names:**
  - **An's Garage for Frosty** (was UnboundBatchExport): **Tools → An's Garage → Export vehicle...**; `AnsGarage.dll`.
  - **An's Garage for Blender** (was Unbound Batch Manifest): **File → Import → An's Garage vehicle (.json)**; sidebar tab **An's Garage**.
- **One shared version** for both parts from 0.8.0 on.
- **Upgrading:** remove the old `UnboundBatchExport.dll` from Frosty's `Plugins` folder, and uninstall the old "Unbound Batch Manifest" add-on. Existing .blend files keep working: their stored data is unchanged.

## Blender add-on 0.7.0 (with Frosty plugin 0.5.1)

- **Any vehicle:** shader profiles cover the whole vehicle shader database (112 shaders), keyed by the game's shader hash. Each one is specialized to the car's own materials and mesh layout.
- **In-game names** for the car, part categories, options and kit brands. Kit parts without a localized name show category + brand logo key + set code.
- Texture arrays (paint flakes) are decoded from raw export data. Uniform textures are folded at build time.
- Parts with repeated identical faces now match their material slots (Blender removes those faces on import).
- Results: Murciélago 102/104 visible surfaces built; BMW M3 E46 100/107.

## 0.6.1

- Rims, brake calipers and caliper badges use the stock wheel items' values; front and rear wheels each get their own.

## 0.6.0

- Car paint, opaque body, chassis, glass and lights from compiled source shaders.

## 0.5.0

- Static tire material.
