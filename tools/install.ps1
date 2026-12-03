param([switch]$FrostyOnly, [switch]$BlenderOnly, [switch]$Link)
# Installs both parts of An's Garage from this repository, for testing (paths from settings.json: frosty_dir,
# blender_exe, python_exe). Run it again after any change; nothing is uninstalled or copied by hand.
#   An's Garage for Frosty: builds the plugin and replaces AnsGarage.dll and the shader texture lists in Frosty's
#     Plugins folder. Frosty must be closed (it holds the DLL open).
#   An's Garage for Blender: builds the install ZIP (not into the release folder) and replaces the installed add-on
#     with it, enabled, preferences saved (tools\install_addon.py, run by Blender itself). A Blender that is open
#     keeps running the old code until it is restarted.
#   -Link         no ZIP: Blender's add-on folder becomes a link to blender\ans_garage, so restarting Blender runs
#                 the current source. Install without -Link again to test what a user gets.
#   -FrostyOnly, -BlenderOnly   one part.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'settings.ps1')
$repo = Split-Path -Parent $PSScriptRoot

function Running([string]$folder) {
    # Processes started from a folder (Frosty's, Blender's).
    @(Get-Process | Where-Object { try { $_.Path -and $_.Path.StartsWith($folder, [System.StringComparison]::OrdinalIgnoreCase) } catch { $false } })
}

function Same([string]$a, [string]$b) {
    # Two files with the same bytes (.NET only: a Windows PowerShell started from PowerShell 7 can lack Get-FileHash).
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { [System.BitConverter]::ToString($sha.ComputeHash([System.IO.File]::ReadAllBytes($a))) -eq [System.BitConverter]::ToString($sha.ComputeHash([System.IO.File]::ReadAllBytes($b))) }
    finally { $sha.Dispose() }
}

if (-not $BlenderOnly) {
    $frosty = $Settings.frosty_dir
    $plugins = Join-Path $frosty 'Plugins'
    if (!(Test-Path -LiteralPath $plugins)) { throw "Frosty's Plugins folder not found: $plugins (setting frosty_dir)" }
    if ((Running $frosty).Count) { throw 'Frosty is open: close it first (it holds AnsGarage.dll open). Nothing was changed.' }
    & (Join-Path $repo 'frosty\AnsGarage\build.ps1') | Out-Null
    $bin = Join-Path $repo 'frosty\AnsGarage\bin'
    $files = @(Get-Item (Join-Path $bin 'AnsGarage.dll')) + @(Get-ChildItem $bin -Filter '*ShaderDefaults.json')
    # The plugin under its first name would load next to this one.
    Remove-Item -LiteralPath (Join-Path $plugins 'UnboundBatchExport.dll') -ErrorAction SilentlyContinue
    foreach ($file in $files) {
        Copy-Item -LiteralPath $file.FullName -Destination $plugins -Force
        $copy = Join-Path $plugins $file.Name
        if (!(Same $copy $file.FullName)) { throw "Copy differs from the build: $copy" }
    }
    $version = [regex]::Match((Get-Content -Raw (Join-Path $repo 'frosty\AnsGarage\src\Core.cs')), 'const string Version = "([\d.]+)"').Groups[1].Value
    Write-Output ("INSTALLED An's Garage for Frosty {0}: {1} ({2})" -f $version, $plugins, (($files | ForEach-Object { $_.Name }) -join ', '))
}

if (-not $FrostyOnly) {
    $blender = $Settings.blender_exe
    if (!(Test-Path -LiteralPath $blender)) { throw "Blender not found: $blender (setting blender_exe)" }
    $script = Join-Path $PSScriptRoot 'install_addon.py'
    if ($Link) {
        $arguments = @('--link', (Join-Path $repo 'blender\ans_garage'))
    } else {
        $out = Join-Path ([System.IO.Path]::GetTempPath()) 'ans-garage-install'
        & $Settings.python_exe -I (Join-Path $PSScriptRoot 'package_release.py') --out $out | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Packaging failed (tools\package_release.py)' }
        $arguments = @((Get-ChildItem $out -Filter 'AnsGarage-Blender-*.zip' | Sort-Object LastWriteTime | Select-Object -Last 1).FullName)
    }
    $output = & $blender --background --python-exit-code 1 --python $script -- @arguments 2>&1 | ForEach-Object { "$_" }
    $done = $output | Where-Object { $_ -like 'INSTALLED *' }
    if ($LASTEXITCODE -ne 0 -or -not $done) { throw ("Blender did not install the add-on:`n" + (($output | Select-Object -Last 12) -join "`n")) }
    Write-Output $done
    if ((Running (Split-Path -Parent $blender)).Count) { Write-Output 'Blender is open: restart it to load the new add-on.' }
}
