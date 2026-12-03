# An's Garage review, 2026-12-03

Version 1.2.0 (68d3e11). The review covers the whole repository: the Blender add-on, the Frosty plugin, the shader compiler, the headless tools and the tests. It ends with a first look at NFS Heat.

"Checked" means the code was read at the lines given and, where noted, measured against the export or shader data. "Not checked yet" items were reported but not read back. Nothing was reproduced in Blender or Frosty; every scenario below comes from the code and the data.

## Status after 1.2.1 (55f1ef2, pushed 2026-12-03)

- **Fixed in 1.2.1:** findings 1–9, 13 and 14; the six doc lines; the dead code in the add-on and the Frosty plugin.
- **Not checked yet, now checked and fixed:**
  - Frosty: the shader-texture skip, Add liveries, the add-assembly messages, Cancel.
  - Blender: dirt/dust/wet in a second scene, duplicate or renamed moving-parts rigs.
  - Tests: the tire check now counts tire meshes per wheel.
- **New `twocars` test.** On 1.2.0 it fails where expected: the first car loses its shared parts, the second car's report counts 1698 slots against its own 1075, and a stray "3sdm" report appears. On 1.2.1 it passes 15 of 15.
- **Full run on 1.2.1:** all 22 tests passed (Blender 5.2.5, 190 s). The 1.2.1 ZIPs match the tested code.
- **Done in 1.2.2:** findings 10–12 (shader compiler) and the shader compiler's dead code; see the next section.
- **Left, not planned:**
  - per-polygon loops on import;
  - `package_release.py` not checking the DLL;
  - test gaps: rim width, the preferences path, the Blender 4.1–4.3 branch.

## 1.2.2: the shader compiler (b4d10f5, pushed 2026-12-03)

Findings 10–12, and what turned up while fixing them. The review had under-read this part: the compiler was not only misreading vertex programs, it gave different profiles on every run.

- [x] **10. Vertex programs misread as constant stubs.** Fixed: the early-out block's stores are left out (`dxil_eval.early_out_blocks`).
  - Measured over the whole database: 195 of 1,679 vertex programs have that block, each exactly one, and every pixel program stores each output once.
  - After the fix no vertex program is all-constant, so the stub fallback, `known-layouts.json` and the per-export compile mode were removed (compiler and add-on).
- [x] **11. `shader_profiles.json.gz` churn.** Fixed: no gzip timestamp, no compile seconds, sorted texture list.
- [x] **12. Compile cache.** Fixed: one folder per key (compiler source + inputs), failures retried, whole-file writes, error text without paths, and a final check that refuses profiles holding a path of this machine.
- [x] **New: the compiler was not deterministic.** `dag_tools.random_leaf_factory` used Python's `hash()` of a string in the proof's texture values, and string hashes change per process.
  - Measured: one shader compiled 6 times gave 4 different outputs; with 8 different salts it gave 2, 1 or 0 entries.
  - Fixed with a fixed checksum (`zlib.crc32`).
- [x] **New: the proof could prove false things.** Texture contents were one function per proof round, so a texel at fixed coordinates had 3 values in all. Now each of the 6,000 samples has its own texture contents.
- [x] **New: the shipped lens formulas rested on that.**
  - The lens programs' lighting loops walk the local lights of the pixel's cluster (engine buffers: cluster lookup, light list, count). Their results feed the conditions that choose between the transmittance's formulas, so the transmittance really depends on local lights.
  - The old proof folded 186 values that depend on those buffers, all as "integer read = 0" (count 0, flags 0, offsets 0). That is the game's formula with no local lights, reached by luck about half the time per program.
  - Now explicit: a forward program whose transmittance reads the loops is compiled with those buffers reading 0, and says so (`LocalLights`, `FoldedSlots`). 66 of 114 forward entries: `cs_pbr_lightglass*` and three unnamed shaders. Window glass doesn't need it.
  - Unchecked against the game: what a lens looks like with a local light on it. That needs a frame capture.
- [x] **New: `dxil_eval.div` crashed** on a symbolic value over a constant 0. The latent sign bug (`icmp eq`/`ne`, unsigned min/max) is fixed too.
- [x] **Dead code** in the compiler removed (the list under "Dead code" below, plus `RUNTIME_KEYS`, and `make_profiles.py` reduced to the two rules the compiler uses).

Results:

- **Profiles:** 403 entries (506 before) for the same 115 shaders. 364 formulas are identical to the shipped ones; 109 old ones are gone (stub and borrowed-routing duplicates, lucky folds) and 39 are new.
- **Coverage:** 475 vertex declarations served before and after, 451 without unresolved inputs both times. Same 53 default textures.
- **Compile errors:** 9 (19 before). Left: the plate shader's loop (7), one other loop, one unrecognized normal encoding.
- **Determinism:** two compiles from scratch, cache moved aside in between: byte-identical. The `.gz` packed twice: identical.
- **Tests:** all 22 pass on the new profiles (Blender 5.2.5, 178 s). `nodes` checks 130 formulas (126 before).
- **Cars:** the ten cars that built every visible surface still do, with the same counts. The BMW M1 now builds 120 of 120 visible surfaces (116 before): the lamp housing, black trim, one lens and one plate layer were unbuilt because their vertex programs were among the misread ones. Slots: 1516 of 1517 (1508 before); Murciélago 589 of 595, unchanged.
- [ ] **For An:** look at the M1's four newly built surfaces in Blender; no test has an eye on how they look.
- **Scratch scripts** (private scratch folder): `compare_profiles.py` (old vs new profiles), `salt_test.py`, `loop_dep.py`, `loop_left.py`, `lucky_facts.py` (what the old proof folded), `compile_twice.ps1`.
- **Left in `<shader_data_dir>`:** `profiles-agnostic-1.2.1.json` (the shipped profiles, for comparison) and the 225 old flat files in `agnostic-cache/` (no longer read).

## State

- Working tree clean; `main` = `origin/main`; nothing unpushed.
- Both parts are at 1.2.0 (`bl_info`, `Core.Version`).
- `release/1.2.0/AnsGarage-Blender-1.2.0.zip` is byte-identical to the committed add-on.
- All 21 tests passed in one run (2026-10-27 04:33–04:35), just before the 1.2.0 commit.
- Repo rules hold in files and in every commit message on any branch: one author, no personal paths. The only tracked binary is `shader_profiles.json.gz`.
- The 38 Python files parse; no unused imports.

## Findings, checked

### Blender add-on

- [x] **1. A second car picks up the first car's parts.**
  - **Where:** `unbound_assembly.py:236-239` collects as templates every object in `scene.objects` with a matching `unbound_mesh_id` and no `unbound_assembled` flag. The first car's preserved source objects match both, even inside the excluded "Source geometry (preserved)" collection.
  - **Data:** 11 mesh Ids are exported by more than one car. The generic tires (small, medium, large) and `shared_caliper_singletriangle_01_f` are in all 11 test cars, the Brembo floating disc in 8, and the six-piston Brembo caliper in 6.
  - **Result:** import the Murciélago, then the Diablo (as `test_paint` does). Each shared Diablo part is cloned from both cars' sources, so it is doubled. The Murciélago's sources are moved into the Diablo's "Source geometry" (`:287-294`).
  - **Same with the rim library:** the BBS LM and Work S1 meshes share Ids with the M3 E46's own rims, so importing the M3 after using BBS rims pulls them out of "An's Garage rim library".
  - **Same after a cancelled import:** importing the same car again clones every part left over (not checked).
  - **Tests:** none checks geometry on a second car.
- [x] **2. The per-wheel material pass rebuilds the whole scene, not just the new car.**
  - **Where:** `__init__.py:627` calls `surface_steps(None, path)`; `unbound_surfaces.py:138` turns `None` into `bpy.context.scene.objects`.
  - **Result:** car B's report counts car A's slots in "N of M built". Car A is rescanned on every import.
  - **Rim library:** its templates are never built, so they are listed as not built (message not checked).
- [x] **3. An import or a dirt/dust/wet rebuild can get stuck until Blender restarts.**
  - **Where:** the rebuild's `modal()` (`__init__.py:1430-1447`) catches only `StopIteration`, so any other error leaves `RUN` set and the timer running. Neither modal defines `cancel()`, so File > New or Open mid-run leaves `RUN` set too.
  - **Result:** "Import car…" stays hidden and new imports are refused as "already running".
- [x] **4. Cars are told apart only by their export folder's name.**
  - **Where:** `car_scope()` (`__init__.py:267-269`) returns `Path(...).parent.name`.
  - **Result:** two exports with the same folder name in different places (e.g. a re-export to another `murcielago` folder) share paint, finish, tint and rim groups. Repainting one repaints the other. This goes against "Paint, per car" in `development-notes.md`.
- [x] **5. Library indexes are read once per session.**
  - **Where:** `library_index()` (`__init__.py:235-242`) caches per folder, and no caller passes `reload=True`. "Set folder…" reloads `shared_parts` (`:941`) but not the index.
  - **Result:** export plates, set the folder, then export frames into it. The new frames don't show until Blender restarts. A `None` cached from a half-written index also sticks.
- [x] **6. Stock rims after the export folder moved does nothing but says Stock.**
  - **Where:** `unbound_rims.py:115-137`. With `assembly.json` missing, `data` is `{"Wheels": []}`, so `targets` is empty. No library rim is removed and no factory rim is shown again, yet `ans_garage_rim*` is set to "Stock" with no note.
- [x] **7. The plate's back-to-Stock button opens the plate search instead.**
  - **Where:** the button (`__init__.py:1756-1758`) sets `plate = "Stock"`, but `invoke()` (`:1049-1051`) always opens the search popup. The rim, frame and livery operators don't have this problem.
- [x] **8. Every tire or rim brand import leaves its own report text.**
  - **Where:** `import_library_parts()` (`__init__.py:370-378`) runs the whole `import_steps`, which always ends in `report.write()` (`:641`, where `"root" in locals()` is always true).
  - **Result:** "An's Garage report: bbs", "…: falken", "…: toyo" appear next to the car's report, which goes against 1.1.3's one report per car.

### Frosty plugin

- [x] **9. Exporting shared parts again into the same folder fails for tires and rims.**
  - **Where:** `Plugin.cs:552` calls `File.Move(partial, file)`, which doesn't overwrite on .NET Framework. Nothing removes or skips an existing `LOD0.fbx`.
  - **Result:** every mesh fails, `Tires.cs:139` / `Rims.cs:106` throw on the first error, and `tires.json` / `rims.json` aren't rewritten. Plates and frames merge correctly.

### Shader compiler

- [x] **10. Real vertex programs are misread as constant stubs.**
  - **Where:** `vs_listing()` (`profile_compiler.py:56-57`) keeps the last `storeOutput` in the text for each output and ignores control flow. Many programs end with an early-out block that writes zeros. `:254` then skips the program as a "degenerate variant" and routing falls back to `known-layouts.json`.
  - **Measured:** in `vehicle-shader-programs.json`, 60 of 278 vertex programs look all-constant to the parser, and all 60 have real outputs; none is truly constant. A count over the whole database gave 195 of 1,679 (not checked).
  - **Impact:** the 11 test cars build because of the fallback. It's a risk for other cars and for Heat. The "constant-stub vertex programs" explanation in `development-notes.md` §2 comes from this bug.
- [x] **11. `shader_profiles.json.gz` changes on every rebuild even when nothing changed.**
  - `package_release.py:22`: `gzip.compress` writes the current time into the header.
  - `compile_all.py:138`: each shader's compile `Seconds` ends up in `Report`, which the add-on never reads.
  - `compile_all.py:72-73`: a set feeds `BoundAtProfileBuild`, so its key order changes between runs (not checked).
- [x] **12. The compile cache never expires** (`compile_all.py:166-174`; partly checked).
  - It is keyed by shader hash only, not by compiler source, and `error`/`timeout` results are never retried.
  - Worker writes aren't atomic, so an interrupted run can leave a truncated file.
  - An `error` result stores the worker's traceback, which holds absolute paths, and that could flow into the committed `.gz`. The current file is clean.

### Tests

- [x] **13. `run_all.py` can skip a test whose real inputs changed** (`fingerprint()`, `:116-122`; `USES`, `:44-47`).
  - The Blender executable/version isn't hashed, so after a Blender upgrade every test is skipped as unchanged.
  - `tools/package_release.py` isn't hashed for `fresh`.
  - Shader textures, library meshes and plate textures aren't hashed, only some index files, which carry only `PluginVersion`.
  - `existing` leaves out `unbound_wheels.py`, which `unbound_assembly.py` imports.
  - Add-on `.txt` files are packaged but not hashed.
- [x] **14. `run_all.py:138`: `subprocess.run` has no timeout.** A hung Blender blocks the whole run.

## Not checked yet

### Blender add-on

- `unbound_profiles.py:1220-1240`: the Dirt/Dust/Wet groups are shared by name, but their drivers target the scene that was active when they were first made. A car in a second scene gets sliders that drive nothing.
- `unbound_animation.py:549-555, 669, 753`: the rig is created before steps that can fail, and `ans_garage_controls` is written last. "Add moving parts" after a failure builds a second rig. Renaming the "| Moving parts" object hides the sliders.
- Per-polygon Python loops on import (`unbound_surfaces.py:151`, `unbound_materials.py:491-492`); `foreach_get`/`foreach_set` would be faster.

### Frosty plugin

- **Shader textures:** `Plugin.cs:513` counts a failed texture as present, so a one-off failure makes every later shared-parts run skip the folder.
- **Add liveries:** `Liveries.cs:208` has no try/catch inside its task, unlike the other menus.
- **Add assembly to an existing export:**
  - it tells the user to "Choose vehicle…", which that flow doesn't offer (`Assembly.cs:190`);
  - it shows "saved" even when the run failed (`:51`);
  - it loses `ExportAdditional` errors (`:39`, `:47`).
- **Cancel:** shared parts shows a Cancel button that does nothing (`Tires.cs:65`).

### Tools

- `package_release.py` zips `bin/AnsGarage.dll` without checking that it is newer than `src` or that the two versions match. It also skips add-on subfolders.
- Latent sign bug in `dxil_eval.py:194-195, 551-552`: negative i32 literals aren't masked. No current `.asm` has the pattern.

### Tests

- `test_vehicle.py:160-168` measures only the last mesh of each wheel, so doubled tires pass.
- `test_rims.py` checks the fitted radius, not the width.
- The tests call `register()` directly, so the remembered shared-parts folder path in preferences never runs.
- Only Blender 5.2's slotted-action branch runs, never the 4.1-4.3 one.

## Checked and fine

- The plates-only / frames-only merge, including the texture index.
- Export folder uniqueness (" (2)").
- Atomic JSON index writes.
- The FBX staging for accented paths.
- The headless harness loads only a config copy and never prints keys.
- `settings.py` and `settings.ps1` resolve relative paths the same way.
- C# 5: no violations.
- Matrix order, wheel-fit maths and `world_matrix` use are consistent.
- Every one of the 51 formula ops in the shipped profiles has a node translation and a numeric evaluation.
- No Blender 4.1 vs 5.x API problems.
- **Vehicle list cache key:** it is fixed at `"0.5.0|<EBX count>"` (`Names.cs:213`), so a cache from before 1.1.8 would lack `Item`. The cache on this machine (2026-10-21) has `Item` for all 200 vehicles, so nothing breaks today.

## Dead code

- **Add-on, `__init__.py`:** `library_index(reload=…)` (never passed); the `else None` of `"root" in locals()` (`:641`).
- **Add-on, other modules:**
  - `unbound_plates.plate_on`;
  - the `Matrix.Identity(4)` branch at `unbound_animation.py:175`;
  - `visible_surfaces(root=None)`'s scene branch;
  - `full_forward_program` returning None (all 138 forward entries have `StateBit9`);
  - the legacy `uv_bindings` branch (`unbound_materials.py:57-72`);
  - the pre-4.0 `principled_group` fallbacks (`unbound_materials.py:321-331`).
- **Frosty:** `MaterialRun.Summary()` (`Materials.cs:262`).
- **Shader compiler:**
  - `build_profile.py`: `serialize`, `leaf_name`, `semantic`, `find_normal`, `axis_order`.
  - `make_profiles.py`: `vehicle_states`, `runtime_keys`.
  - `profile_compiler.py`: `layouts_from`, `engine_constants`, `engine_effect`, `equivalent`, `CONNECTED`, `ENGINE_ZERO_MAX_EFFECT`. `RUNTIME_KEYS` is never filled, so `:517` is always false.
  - `dxil_eval.py`: `render`, `reach_of_block`, and the `inputs_named` parameter.
  - `analyze_ps.py`: `texture_names` and `ASM` are unused, and it has no `__main__` despite its "usage:" line.
- **Settings:** `settings.example.json` `python_exe` is read nowhere, and its example `"python"` would resolve to `<settings dir>/python`.

## Docs out of date

- [x] `development-notes.md:56`: "14 types" → 13 (`FINISHES` has 13; line 63 already says 13). Checked.
- [x] `development-notes.md` §2 "Constant-stub vertex programs": see finding 10.
- [x] `development-notes.md:57`: the rim library "hides that group". The code keeps the group and hides only the factory rims on the chosen axles.
- [x] `assembly-data.md:60`: "ten cars" → eleven.
- [x] `assembly-data.md:46`: the pop-up slider is "the sequence that starts at rest". The code (since 1.1.9) uses the one the switch's OnTrue starts.
- [x] `README.md` Development: the Python commands lack `-I` (the project's working rules use it).

## Housekeeping

- **Local branch `backup-before-message-rewrite`:** 9 commits from before the message rewrite (0.8.0 era). It isn't on GitHub, so it can be deleted once it's no longer wanted.
- **Public history on `main`:** it still holds the early ZIPs (`UnboundBlender-0.4.0.zip` from e326d4d, `UnboundBlender-0.6.1.zip` and `-source.zip` from fcabd51) and `plugin/UnboundBatchExport.dll` (022eb06).
  - The 0.6.1 source ZIP has four ~1 MB Blender renders of a game car (`validation/v06*.png`). No textures, meshes or bytecode.
  - Removing them would mean rewriting public history.
- **The private work folder is 7.7 GB:** `scratch` 3.4 GB, `exports` 1.8 GB, `validation` 1.2 GB, `captures` 513 MB, `frosty-work` 497 MB, `shader-data` 358 MB. Stray file `scratch$t.json` in it.

## NFS Heat: first look

- **Install:** Steam app 1222680, `steamapps/common/Need for Speed Heat`, build 10351341, fully installed. Hot Pursuit Remastered is installed too.
- **Frosty:** the Frosty 1.0.7 here and the work copy both ship `Profiles/NFSHEATSDK.dll`. No Heat cache yet.
- **SDK comparison** (`sdk-diff.md` in the private scratch folder, by reflection, no game data read): every one of the ~35 game classes the exporter names exists in Heat, mostly identical. Real gaps:
  - [ ] **Body mesh:** `CustomizableVehicleRenderingComponentData` has no `Mesh` field in Heat. It has `PartCount`, `PartTransforms`, `OnVisible` and `OwningBundleReference` instead. `Assembly.cs:336` finds the body mesh through it.
  - [ ] **Tire sidewalls:** `TiresItemData` has no `SmallToMedRatio`/`MedToLargeRatio`. `Tires.cs:188-189` would write 0 without complaining, and the add-on picks the sidewall size from them.
  - [ ] **Skinned bones:** `SkinnedMeshAsset` has no `SkinnedProceduralAnimation` (`Plugin.cs:539`).
  - **Renames the exporter doesn't read:** `RaceVehicleItemData.WindowsTint` → `WindowTint`; `ShaderParameter.ShaderParameterHandle` → `Handle`.
- **Key:** the Heat profile requires a decryption key. Frosty Editor saved `NFSHEAT.key` and built `Caches/NFSHEAT.cache` when Heat was opened in it (2026-12-03). The cache was copied to `<frosty_work_dir>/Caches`.
- **Scout run** (`HeatScout.cs` in the private scratch folder, report `scout.json`; read-only, 26 s with the cache):
  - **Size:** 221,657 EBX, 108,268 RES, 206,998 chunks.
  - **Vehicle list:** the exporter's own `VehicleCatalog.Build()`, unchanged, finds **162 vehicles** (163 `RaceVehicleItemData`, 187 `RaceVehicleBlueprint`). The list includes a bike (BMW S1000RR), a cop helicopter and traffic cars.
  - [ ] **In-game names:** the game-text lookup fails ("The given key was not present in the dictionary"), so names fall back to asset paths such as `Items/Car_Audi_S5_2017/Car_Audi_S5_2017`.
  - **Moving parts:** every blueprint object type the assembly and moving-part code reads exists in Heat's vehicle blueprints:
    - sequences: 61 `SequenceEntityData`, 781 `CompareBoolEntityData`;
    - transforms: 708 `TransformAnimationEntityData`, 62 `TransformBlendEntityData`, 24 `TransformHubEntityData`;
    - 36 `AnimationComponentData`;
    - normalised translation/rotation: 119 and 128.
  - **Libraries:** 96 `TiresItemData` (`Items/Shared_Tires/…`, Falken among them), 490 `RimsItemData`, 140 `StaticLiveryTexturesAsset`, no `MeshShaderOverrideAsset`.
  - **Shader database:** one vehicle shader database, `vehicles/globalvehiclesharedbundle/shaderdb` (`IShaderDatabase`, 3.0 MB). This is what the missing extractor (below) has to read.
  - **Test cars also in Heat (6 of 11):** Audi S5 2017, Ford GT 2017, McLaren P1 2014, Lamborghini Diablo SV 1995, Lamborghini Murciélago SV 2010, BMW M3 E46 2003. Not in Heat: Chiron, Taycan, Integra, Evija, M1. These six allow a side-by-side check of the same car in both games.
- [x] **Old plugin in the work copy:** `<frosty_work_dir>/Plugins/UnboundBatchExport.dll` (0.4.0, 2026-10-20) still loads on every headless run. It's private and never committed; the plugin DLLs in git history are fine. Delete it from the work copy.
- **Order (An, 2026-12-03):** Heat compatibility before 2.0.0, as 1.3.0. An does not have the extractor: it is rebuilt.
- **Found when starting it** (raw databases dumped to `<shader_data_dir>/raw/<game>/`):
  - Unbound's vehicle database is the exact file `parsed.json` was made from (its SHA-256 is the compiler's `DB_SHA256`), and `parsed.json` records byte offsets, so the rebuilt extractor can be checked field by field.
  - The database formats differ: Unbound is version 293, Heat version 271, with a different layout after the header.
  - The databases hold no shader code; programs are separate `CompiledBytecode` resources found by GUID (Unbound 24,170, Heat 18,388).
  - **Heat's shader code is D3D11 bytecode (203 of 203 sampled); Unbound's is DXIL (202 of 202).** The compiler reads only DXIL disassembly, so Heat needs a second front end that turns D3D11 disassembly into the same formula graph. The proof, the profile compiler and the add-on carry over. This is the biggest piece of Heat.
- **Missing tool:** the step that read Unbound's shader database into `<shader_data_dir>/parsed.json` (v293) isn't on this machine. It isn't in the private work folder, the old work folder, or the git history; the 0.6.1 source ZIP's `research/` folder only reads `parsed.json`.
  - Heat needs that step for its own shaders.
  - Without it, Unbound's shader inputs can't be rebuilt if a game patch changes them.
  - [ ] Find it, or write it again.

## NFS Heat: 1.3.0 (committed and pushed 2026-12-03)

All five steps are done as a first version. Both parts say 1.3.0; install ZIPs are in `release/1.3.0/`.

- [x] **1. Shader database extractor:** `tools/shader-compiler/parse_database.py` (formats 293 and 271). Unbound's output is byte-identical to the old `parsed.json`.
- [x] **2. Heat's shader programs:** `dxbc_eval.py` (D3D11 reader), `games.py`, `reader.py`. 212 of Heat's 278 shaders compile to 667 entries. `crosscheck.py`: nine test shaders, both readers agree exactly. Unbound's profiles are byte-identical to 1.2.2's.
- [x] **3. Exporter:** plugin and headless harness run on Heat (`-Game heat`); every exported file names its game; shared folders are per game.
- [x] **4. Blender:** profiles and rules per game; the Heat Audi S5 imports: 122 parts, 650 of 686 material slots, 126 of 128 visible surfaces, assembly without issues, 10 moving-part sliders, stance, stock paint.
- [x] **5. Tests:** `heat` test (21 checks) next to the 22 Unbound tests, which pass on the unchanged test exports.

What the first Heat render showed, and what the data said:
- **Black windows:** Heat's window glass is at least two-thirds opaque by its own shader, and the car's tint (0.9) is applied on top. Not a bug. Worth a look in the game.
- **Grey paint:** Heat stores the paint under a 32-bit handle, not a GUID, so it was never applied. The S5 is dark red.
- **Tires:** Heat's tire shader moves the other sidewall on wheels facing the other way; Unbound's doesn't. Found by checking the formula in both games' vertex programs (`wheel_fit_check.py`).

Not offered on a Heat car yet (rules only read in Unbound): tires, rims, plates, liveries, paint finishes, dirt/dust/wet.

Unchecked in Heat (needs one frame capture): the sizes fed to the wheel and brake formulas, which wheels are right-side, the tire sidewall size, the camera and clock registers, one engine constant of the glass programs.

Not built on the S5: 30 grille slots (lit in one forward pass), 4 permutation ties, 2 hidden source wheels.

One choice, already made the easy way (nothing to do unless An wants the other one):
- From 1.3.0 every exported car says which game it is from. Cars exported before 1.3.0 do not say it.
- **Chosen:** the add-on treats those older exports as NFS Unbound (the only game back then), so they still import and saved .blend cars still work.
- **The other way:** the add-on refuses them, and every car and the shared parts must be exported again with the 1.3.0 plugin. Stricter, no gain today.

Done 2026-12-03: the commands in the project's working rules (`compile_all.py ... --game unbound`, data in `<shader_data_dir>\unbound\`, settings `unbound_game_dir` / `heat_game_dir`, test `heat`).

## NFS Heat: 1.3.1 (2026-12-03)

The other five cars both games have were exported from Heat and imported: Ford GT, McLaren P1, Diablo SV, Murciélago SV, BMW M3 E46.

- [x] All five export without errors and assemble without issues; moving parts are named; tires follow the Heat rule.
- [x] **Light lenses:** the main headlight covers of the Ford GT and M3 rendered black. Two versions of the lens program hold the same formulas with their textures in different slots, and the add-on compared them by slot number. Fixed: compared by texture.
- [ ] **Grilles:** every visible surface still missing (Ford GT: 25 of 137). Heat lights its Max grilles in the program itself. Read in the smallest grille program: opacity, colour, normal and smoothness are computed before the lighting; `Metalmask` and `Brightness` are only in the two large programs. Planned as its own version.
- [ ] **Hidden parts not built:** Diablo neons, M3 spoiler options, one skinned M3 mesh, a prop mesh on every car.
- Visible surfaces built: S5 126 of 128, Ford GT 112 of 137, P1 110 of 113, Diablo 115 of 122, Murciélago 95 of 105, M3 97 of 103. Unbound builds all of them on these six cars.
- Working rule from now on: the full test suite runs before a commit, not after each change.

## NFS Heat: 1.4.0, grilles (2026-12-03)

- [x] **Grilles built.** Heat lights its Max and High grilles in their own programs, so there are no surface outputs to read. The surface values are found inside the lit program instead, as the inputs of the engine's material conversion (diffuse, f0, f90 and diffuse energy formulas), each checked numerically and required to be unique (`tools/shader-compiler/lit_surface.py`).
- [x] Six grille shaders compile (14 entries). Heat's profiles: 218 of 278 shaders, 681 entries. Unbound's profiles are byte-identical.
- [x] Every visible surface of the six Heat test cars is built: 128, 137, 113, 122, 105 and 103.
- [ ] **Unchecked in Heat:** the engine constant that scales the grilles' metalness (taken as 1, the value captured in Unbound; marked in the material and in the car's report), which program of a pair the main view draws, the blend state.
- [ ] Still not built, hidden parts only: Diablo neons, M3 spoiler options, one skinned M3 mesh, a prop mesh on every car.
- Correction to the first reading: the grille's opacity is multiplied by the fog fade of transparent surfaces (built as 1), not by a vertex alpha.

## 1.4.1 and 1.5.0 (2026-12-03)

- [x] **1.4.1, housekeeping:** the add-on modules that serve both games lost their `unbound_` prefix; the six Heat cars run the same vehicle test as the Unbound cars (37 checks); the Heat test keeps only what Heat alone has or lacks.
- [x] **1.5.0, rims for Heat:** the existing rim library switched on for Heat (210 rim items, 104 models, 15 brands). No second rim code: one line in the plugin, one table entry in the add-on, one library collection per game.
- [x] Fixed in the plugin: with Heat loaded, parts shown as not offered were still exported when their tick was left on.
- [ ] Left for Heat: tires, plates and frames, liveries, paint finishes, dirt/dust/wet; the frame capture items.
- Rule for finishing Heat: switch the existing feature on; a table entry only where Heat's data differs; new code only where its shader does something Unbound's doesn't.

## 1.6.0: one part library for both games (2026-12-03)

- [x] **Decision (An):** parts shared between the games are an exception to "only what the game does". A Heat car takes tires, rims, plates and frames from Unbound's library; nothing is exported or kept twice.
- [x] Heat needs only its shader textures exported. The separate Heat rim library of 1.5.0 is gone.
- [x] Tires and rims on a Heat car: built by Unbound's shaders, reading the car's own rim colours (values matched by parameter name).
- [x] Plates on a Heat car: Heat's own plate shader with the library picture; the text colour is taken from the picture's corner texel, as Unbound's shader does. Checked in a render: same plate and text on both games' Audi S5.
- [x] The stock plate is found by its picture. Heat cars are sold with the Florida plate and the text "HEAT".
- **Correction:** Heat has 23 plates, not 13. 10 are in the library; 13 are Heat-only and not available (Xbox, Origin, Rivals, NFS16, Dog Tag, NFS Insider, Newsletter, Cop, Payback, Origin Premier, Most Wanted, Underground, Underground 2).
- [ ] Not in the library: Heat's own tire models, one Heat rim model (Fifteen52 Mullet 2pc), the 13 Heat-only plates. A small "Heat extras" library would cover them.
- [ ] Left for Heat: liveries, paint finishes, dirt/dust/wet; the frame capture items.
