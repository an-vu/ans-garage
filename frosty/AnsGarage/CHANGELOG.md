# 1.6.0

- **One part library for both games:** with NFS Heat loaded, Export shared parts offers the shader textures only again. Tires, rims, plates and frames are marked "(from NFS Unbound, for both games)": An's Garage for Blender 1.6.0 takes them from NFS Unbound's export for a car of either game. `AnsGarage_Heat_RimLibrary` (1.5.0) is no longer written or read.
- **The plate a car is sold with is recorded by its picture** (`StockPlate` in `assembly.json`: the plate item and the texture its `DiffuseMapIndex` names in the plate texture collection). NFS Heat numbers its plate items, so the picture is what tells the add-on which library plate it is.

# 1.5.0

- **Export shared parts offers Rims with NFS Heat loaded** (`AnsGarage_Heat_RimLibrary`: 210 rim items of 15 real brands). Tires, License plates and Plate frames stay "(NFS Unbound only)".
- **Fixed:** with NFS Heat loaded, the parts shown as not offered were exported all the same when their tick was left from before (rims, plates and frames since 1.3.0; only tires were held back). A part that isn't offered is no longer exported.

# 1.4.1

- No changes; version kept in step with An's Garage for Blender 1.4.1.

# 1.4.0

- No changes; version kept in step with An's Garage for Blender 1.4.0.

# 1.3.1

- No changes; version kept in step with An's Garage for Blender 1.3.1.

# 1.3.0

- **NFS Heat.** With Heat loaded in Frosty, **Export vehicle...** lists Heat's vehicles (162) and exports one like an Unbound car. Any other game is refused with "Load NFS Unbound or NFS Heat first".
  - Heat's vehicle body mesh is the asset `<blueprint>_mesh` (its rendering component has no mesh field); its part bundles are found by their `_Bundle` name or the blueprint's GUID.
  - Heat's tire items have no sidewall size thresholds: written as null.
  - The vehicle list is cached per game (`vehicle-catalog-<game>.json`).
- **Every exported file names its game** (`"Game": "unbound"` or `"heat"`): the manifest, materials, assembly, liveries and every shared part's index. An's Garage for Blender 1.3.0 reads it.
- **Shared part folders carry the game's name:** `AnsGarage_Unbound_ShaderTextures`, `AnsGarage_Unbound_TireLibrary`, ... and `AnsGarage_Heat_ShaderTextures`, so one shared parts folder serves both games. Folders exported before (`AnsGarage_ShaderTextures`, ...) are still found by the add-on.
- **Export shared parts with Heat loaded** offers the shader textures only (`HeatShaderDefaults.json`, next to the plugin); tires, rims and plates are greyed out, since the add-on doesn't read Heat's yet.
- Unbound exports are unchanged: the Audi S5 exported with 1.3.0 has the same `materials.json` and `assembly.json` as before (apart from the game name, version and time) and the same 232 part and texture files.

# 1.2.2

- No changes; version kept in step with An's Garage for Blender 1.2.2.

# 1.2.1

- **Export shared parts into the same folder again works for tires and rims.** A part already there stopped the move into place, so every tire and rim failed and `tires.json` / `rims.json` weren't rewritten. Parts already there are replaced.
- **Cancel in Export shared parts works:** the library being exported stops after the part it is writing and keeps its previous index; the libraries after it aren't started. The summary says which were cancelled.
- **Shader textures that failed for a passing reason are tried again.** Any failed texture counted as done, so a locked file or a full disk once meant the folder was skipped from then on. Only the failures that come from the game data (the two black default textures fail the exact-payload check) count as done. The summary counts exported textures and lists failures apart.
- **Add liveries** shows the export's own error when it fails (it showed "Object reference not set to an instance of an object").
- **Add assembly to an existing export** says when it failed or was cancelled (it always said "Assembly data saved"), and keeps the errors of the parts it exported in `manifest.json`. A folder with several vehicles now points to **Export vehicle…** and **Choose vehicle…**.

# 1.2.0

- No changes; version kept in step with An's Garage for Blender 1.2.0.

# 1.1.9

- No changes; version kept in step with An's Garage for Blender 1.1.9.

# 1.1.8

- **Vehicle list: a Year column.** The game writes years in several ways ("Lamborghini Aventador S (2016)", "2019 Ford Mustang GT Convertible", "Aston Martin Vulcan 2016", "Porsche 959 S (1987) - Cop Edition", "MINI ... Countryman '17"); the year goes to its own column and the name keeps the rest. Click a header to sort by it, again to reverse.
- **Cars with a Cop Edition get their assembly data.** A car and its Cop Edition share one vehicle bundle, so 16 cars failed with "Multiple vehicle stock items match bundle; stock selection is ambiguous." The vehicle chosen in the list now brings its own item (`manifest.json` `Item`); without one (an older export), the item that isn't the Cop Edition is used, and `assembly.log` says so.
- Headless `assemblyall` mode: assembly data only, for every vehicle (for checks across all cars).

# 1.1.7

- `assembly.json` has the car's **Stance**: its stock visual-suspension item and that item's tuning sliders (ride height, front and rear camber), in the garage's order (`UISortIndex`), each with its range, stock setting and the physics attributes it changes (`AttributeToModify`, `ModificationType`, Min/Max), read through the item's `TuningConfig` and `PerformanceTuningData`.

# 1.1.6

- No changes; version kept in step with An's Garage for Blender 1.1.6.

# 1.1.5

- No changes; version kept in step with An's Garage for Blender 1.1.5.

# 1.1.4

- **Shader textures** are part of Export shared parts (first checkbox, written to `AnsGarage_ShaderTextures`, skipped when already complete). Export vehicle no longer writes a `shader-defaults` folder next to the car. The headless `defaults` mode writes into the folder it is given.
- The menu item is now **Export shared parts...** (it is more than tires, rims and plates).
- Export folders with accented letters (the Murciélago's own name) export their meshes: the native FBX writer can't open such paths, so each FBX is written to a temporary folder without them first, checked, then moved into place (`Core.FbxStagingPath`). Before, every mesh failed with "Native FBX export returned without a valid binary FBX header".

# 1.1.3

- No changes; version kept in step with An's Garage for Blender 1.1.3.

# 1.1.2

- **Tools > An's Garage > Export shared parts...** replaces the three library menus (tire, rim, license plate):
  - tick what to export (Tires, Rims, License plates, Plate frames; **All / none**), pick one folder; each library gets its own subfolder there;
  - plates and frames share one library: exporting only one of them keeps the other (index and texture list merged).
- The license plate library adds the Simple and Palifornia plates and eight frames (None, Simple, Illest, Mean Streets, Shirts Tucked In, German Automotive, Most Wanted, Underground): each frame item's diffuse and normal map from the shared plate texture collection, and the frame item itself (`Item`), in `plates.json` "Frames".
- Menu order: Export vehicle, Export shared parts, then the two that update an existing export (Add assembly, Add liveries).
- Export vehicle window: the notes wrap at the window's width (a fixed width left a gap on the right on scaled screens).

# 1.1.1

- No changes; version kept in step with An's Garage for Blender 1.1.1.

# 1.1.0

- The rim library index records each rim's `BrakeDiscRatio` (brake disc and caliper size).

# 1.0.9

- Vehicle exports include every size of the car's tires (each `TireMeshInfo` mesh: small, medium and large sidewall), not only the default permutation's.
- The tire library index records each tire's `SmallToMedRatio` and `MedToLargeRatio`.
- The export dialog has a **Moving parts** tick box (`MovingParts` in `manifest.json`; unticked = static model).
- The export folder is named after the car (in-game name when picked with **Choose vehicle…**, else the vehicle folder's name).
- Headless `export`: optional `static`; an empty blueprint argument means none.

# 1.0.8

- **Tools → An's Garage → Export rim library…**: real-brand aftermarket rims (16 brands, 122 models), one export folder per brand folder, indexed in `rims.json` (brand, name, axle, diameter, width, size options, default paint, meshes). Rim items are matched to meshes through their customizable or plain object blueprints; items whose meshes sit outside a real brand's folder (turbofans, LED and NFS-made wheels) are left out.

# 1.0.7

- The export dialog lists the vehicle's stock liveries (its `StaticLiveryTexturesAsset`) with a tick box each, all ticked. The ticked ones are exported into `liveries/` with `liveries.json` (key, label, group, index, diffuse and material texture).
- **Tools → An's Garage → Add liveries to an existing export…** adds the ones left out, without exporting the car again.
- A livery's car template (`TemplateItemData` of the same name) is read for its paint, finish and plate text (`Car` in `liveries.json`).
- `MaterialRun.SaveTextureIndex` can merge into an existing `textures.json` (used when liveries are added later).

# 1.0.6

- No changes; version kept in step with An's Garage for Blender 1.0.6.

# 1.0.5

- Vehicle exports write the shared shader default textures once into `shader-defaults` next to the car folders and skip them when it is complete. A car's own folder drops from about 450 MB to about 70 MB.
- A texture's raw payload (`.texture-data.bin`) is written only for texture arrays, cube maps and unsupported formats; every DDS is still checked against the payload's SHA-256.
- Removed **Refresh materials of existing export...** (undocumented; re-export instead).
- `Core.Version` is the single version string; the tire and plate library menus share `LibraryMenu`.

# 1.0.4

- No changes; version kept in step with An's Garage for Blender 1.0.4. (The headless exporter gained a `scan` mode; it is a tool, not part of the plugin.)

# 1.0.3

- **Tools → An's Garage → Export license plate library...** exports the real plate backgrounds once into `AnsGarage_PlateLibrary` (`plates.json` + `textures/`): US states and territories, Japanese plates and NFS places.
  - Labels are written by hand, because plates have no localized names.
  - Two game item keys are misspelled (`neewjersey`, `olimpiccity`); their textures are spelled correctly and are what the library uses.
- Headless exporter: `plates <out dir>` mode.

# 1.0.2

- No changes; version kept in step with An's Garage for Blender 1.0.2.

# 1.0.1

- **Choose vehicle...** shows a two-column table, Car and Folder (the folder's own name; the full path on hover). Click a header to sort.
- `assembly.json` item `UI` gains `BrandTitle` and `BrandTitleSource` for kit parts without a localized name. They hold the brand name found in the game's localized text for the logo key: an equal string, else the leading words of localized names (APR from "APR GT250"). Keys without a match get none.

# 1.0.0 — moving parts

- `assembly.json` gains `TrackData`: the keyframes of the vehicle's sequence tracks (active wings, airbrakes, vents) as plain numbers, 6 per key (time, value, in-tangent x/y, out-tangent x/y). An's Garage for Blender 1.0.0 turns them, together with the blueprint's door, window, hood and boot curves (already in `assembly.json`), into 0–1 sliders.
- Older exports: re-run the export (or **Add assembly to existing export...**) to get `TrackData`.

# 0.9.0 — tire library

- **Tools → An's Garage → Export tire library...** exports the Falken and Toyo tires once (both sizes and plain or brand lettering), for the Blender add-on's Tires section.

# 0.8.1

- No changes; version kept in step with An's Garage for Blender 0.8.1.

# 0.8.0 — renamed to An's Garage for Frosty

- `AnsGarage.dll`, menu **Tools → An's Garage**; version shared with An's Garage for Blender. Remove the old `UnboundBatchExport.dll` from Frosty's `Plugins` folder.
- The vehicle list cache moved to `%LOCALAPPDATA%\AnsGarage\` (read once more after upgrading).
- About twice as fast: `manifest.json` and `materials.json` are rewritten at most every 10 seconds instead of after every part (BMW M3 E46: 153 s → 73 s, identical output).
- `manifest.json` records the seconds spent in each stage (`Timings`).

# 0.5.1 — dialog fixes

- The export dialog and vehicle picker use auto-sizing layouts, so text and buttons are not clipped at Windows display scaling above 100%.
- **Choose vehicle...** no longer freezes Frosty: it reads the game data in the background with progress (about 3.5 minutes the first time) and caches the list in `%LOCALAPPDATA%\UnboundBatchExport\vehicle-catalog.json`; later opens are instant. **Refresh list** re-reads it.
- Export data is unchanged from 0.5.0 (files now record `PluginVersion` 0.5.1).

# 0.5.0 — any vehicle, in-game names, shader default textures

- **Choose vehicle...** button: lists every NFS Unbound vehicle by its in-game name (200 entries), matched to its blueprint folder through the vehicle bundle hash. When one folder holds several vehicles (for example the BMW M3 E46 and the M3 GTR Legends Edition), the chosen vehicle's blueprint is used for assembly.
- **In-game names** in `assembly.json`, read from each item's `ItemUI` metadata and resolved through Frosty's NFS localization plugin:
  - `VehicleName` (long, medium and short), for example "Lamborghini Murciélago LP 670-4 SV (2009)";
  - per item and preset `UI`: `Category` ("Front Bumper"), `DisplayName` ("Stock", "Liberty Walk", "CSL"), `BrandName`, the brand logo key and every raw string id;
  - `DisplayName` is left empty when the localization has neither an item name nor a kit-brand string; ids are never guessed.
- **Shader default textures**: after the material pass, the shared textures that vehicle shaders sample by default are exported to `shader-defaults/` with a `textures.json` index. The list ships next to the DLL (`UnboundShaderDefaults.json`, 53 assets) and is generated from the Blender add-on's compiled shader profiles.
- Atomic JSON/DDS replacement now retries briefly when an indexer or antivirus holds the previous file (an export failed on this before).
- Geometry, texture and material export routines are unchanged.

# 0.4.0 — source slots, UV provenance and assembly

- Extends the existing native FBX export; its geometry export method is unchanged.
- Adds vehicle/item/blueprint relationship extraction, authored wheel centers, shared tire/brake discovery and Blender assembly controls.
- Adds readable part/variant collections and source presets while retaining original mesh datablocks and attributes.
- Restores original material arrays and section-derived face indices using verified native FBX geometry identities.
- Resolves presets and material database rows by source identity; supports explicit material-row selection on selected Blender instances.
- Records exact native FBX UV-layer encounter order, including auxiliary layers. Texture sampling UVs remain unknown where source evidence is absent.
- Preserves named packed tire channel semantics, source color-space evidence, raw values and missing/unsupported diagnostics.
- Adds seven inactive Principled templates and DDS inspection nodes. No finished surface appearance is claimed.
- Filters unrelated material databases using SDK dependency tables with a fallback for unknown tables.
- Explains the rear-fender count difference: six repeated-index zero-area FBX triangles removed by Blender, no nondegenerate surface loss.
- Includes fresh full-batch and Blender regression results. Full Frosty GUI export remains unverified; see `TESTING.md`.

# 0.2.0 — textures and source materials

- Adds automatic material pass after geometry and a materials-only command for existing manifests.
- Captures material/shader/preset/variation graph, raw parameters, LOD0 section-slot mapping and vertex declarations.
- Exports deduplicated original DDS textures through Frosty's native functionality; preserves source payloads and hashes.
- Records unsupported data and unresolved semantics without guessing packed channels or UV selection.
- Leaves the 0.1.2 geometry export routine and Blender geometry importer unchanged.
- Validated actual Murciélago references/textures, 43 C# checks and two real geometry regression exports. See TESTING.md for incomplete tests and the pre-existing rear-fender polygon discrepancy.

# 0.1.2

- Keep `.fbx` as the final extension of the temporary file so the native SDK does not append an unexpected extension.
- Add two filename regression assertions and a standalone native SDK filename smoke test.
- Recover the user's existing 97 FBX files separately, without changing FBX bytes or the original export directory.

# 0.1.1

- Fix mesh resource lookup: Frosty's boxed `ResourceRef` is unboxed and converted through the SDK's UInt64 operator instead of `Convert.ToUInt64(object)`.
- Add six resource-reference regression assertions using the actual Frosty SDK, including high-bit unsigned IDs and the reflection path used during export.
- Record plugin version in each manifest.
- Validated assembly/API/helper tests against the user's installed HarGabt release. Live export retry remains pending.

# 0.1.0

Initial experimental release. User runtime test found 97 meshes, but all failed at resource conversion before FBX export. Superseded by 0.1.1.
