@echo off
rem Double-click: builds An's Garage for Frosty and for Blender and installs both on this machine (tools\install.ps1;
rem paths from settings.json). Close Frosty first. Options pass through: install.cmd -Link, -FrostyOnly, -BlenderOnly.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\install.ps1" %*
echo.
pause
