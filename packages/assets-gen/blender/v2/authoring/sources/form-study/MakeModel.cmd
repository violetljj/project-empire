@echo off
setlocal
if "%~1"=="" (
  echo Drag a JSON file saved from Studio.html onto MakeModel.cmd.
  pause
  exit /b 1
)
if not defined BLENDER_BIN if exist "F:\SteamLibrary\steamapps\common\Blender\blender.exe" set "BLENDER_BIN=F:\SteamLibrary\steamapps\common\Blender\blender.exe"
if not defined BLENDER_BIN if exist "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" set "BLENDER_BIN=C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
if not defined BLENDER_BIN set "BLENDER_BIN=blender"
"%BLENDER_BIN%" -b --factory-startup -t 4 --python-exit-code 1 -P "%~dp0derive.py" -- --recipe "%~f1"
if errorlevel 1 (
  pause
  exit /b 1
)
echo Saved next to the recipe.
