# An's Garage for Frosty

C# x64 plugin for Frosty Editor 1.0.7 (v1.0.7_26.10.12) and NFS Unbound or NFS Heat. It exports one vehicle for An's Garage for Blender (`blender/ans_garage`).

## Install

1. Build it with `build.ps1` (see below), or take the plugin ZIP from a release build.
2. Close Frosty. Copy `AnsGarage.dll`, `UnboundShaderDefaults.json` and `HeatShaderDefaults.json` into Frosty's `Plugins` folder. Remove an older `UnboundBatchExport.dll` if present.
3. Keep Frosty's own `MeshSetPlugin.dll` and `TexturePlugin.dll`: the plugin reuses their exporters.

From the repository, `powershell -File tools\install.ps1` does steps 1 and 2 (and installs An's Garage for Blender): it builds the plugin and replaces the three files in the `Plugins` folder of the Frosty named in `settings.json`. It stops when Frosty is open.

## Use

**Tools → An's Garage → Export vehicle...** → **Choose vehicle...** (search by in-game name) → **Export...** → choose an output folder. One run writes:

| Stage | Output |
|---|---|
| Assembly: blueprint, wheels, parts, presets, shared tires/brakes, in-game names, moving-part keyframes | `assembly.json` |
| Geometry: LOD0 binary FBX per mesh, meters, hierarchy kept | `parts/*.fbx`, `manifest.json` |
| Materials: source material graph, original DDS textures | `materials.json`, `textures/` |

Import `manifest.json` in Blender with **File → Import → An's Garage vehicle (.json)**.

The vehicle list is read once (about 3.5 minutes) and cached in `%LOCALAPPDATA%\AnsGarage\vehicle-catalog-<game>.json`. **Refresh list** re-reads it. Click a column header (Car, Year, Folder) to sort by it, again to reverse.

**Tools → An's Garage → Add assembly to an existing export...** adds or refreshes assembly data in an older export folder.

**Tools → An's Garage → Export shared parts...** exports what every car can use, once, into one folder:
- tick what to export: Shader textures (every car's materials need them), Tires (Falken, Toyo), Rims (real brands), License plates, Plate frames, or all of them;
- each gets its own subfolder, named after the game (`AnsGarage_Unbound_ShaderTextures`, `AnsGarage_Unbound_TireLibrary`, `AnsGarage_Unbound_RimLibrary`, `AnsGarage_Unbound_PlateLibrary`; `AnsGarage_Heat_ShaderTextures`), so both games can use one folder;
- plates and frames share one library: exporting only one of them keeps the other;
- with NFS Heat loaded only the shader textures are offered: the Blender add-on takes the tires, rims, plates and frames of every car from NFS Unbound's export (one library for both games).

In Blender, set that folder once (the add-on's preferences, **Shared parts folder**); it finds each library by itself.

## Build

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1            # Frosty folder from settings.json
powershell -ExecutionPolicy Bypass -File .\build.ps1 -FrostyDir 'C:\Tools\FrostyEditor'
```

The Windows .NET Framework compiler (C# 5), x64, no NuGet. The output goes to `bin\`. The SDK-style `.csproj` is untested.

## Limits

- Runtime suspension is not reproduced; wheel placement uses the authored rest transforms. Tire, rim and brake sizes are applied in Blender with the game's shader formulas.
- Item restrictions and permutation offsets are recorded, not evaluated.
- Kit parts without a localized name keep only their category and brand logo key.
- NFS Heat: liveries are untested; its own tires, its one rim model and its 13 plates that NFS Unbound's library doesn't have aren't exported.

Data formats: `docs/assembly-data.md`, `docs/material-data.md`.
