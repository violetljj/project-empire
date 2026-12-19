@echo off
setlocal
cd /d "%~dp0..\..\.." || exit /b 1
set "BEVY_ASSET_ROOT=%CD%\dist\hearthford\casting"
set "EMPIRE_MATCH_CONFIG=%CD%\dist\hearthford\casting.json"
set "EMPIRE_CONTENT_REGISTRY=%CD%\crates\empire-client\src\host\registry.generated.json"
if /i "%~1"=="harvest" set "EMPIRE_MATCH_CONFIG=%CD%\dist\hearthford\harvest.json"
set "EMPIRE_WEBVIEW2_HUD=0"
set "EMPIRE_ASSET_WATCH=0"
set "EMPIRE_AI=off"
set "EMPIRE_AUDIO=1"
set "EMPIRE_LAB_FOCUS=29.56,28.56"
set "EMPIRE_LAB_ZOOM=2.8"
set "PATH=E:\codex-tools\tools\rust\rustup\toolchains\stable-x86_64-pc-windows-msvc\lib\rustlib\x86_64-pc-windows-msvc\lib;%CD%\target\debug\deps;%PATH%"
pwsh.exe -NoProfile -File "%~dp0editions.ps1" -Action Play -Edition casting
exit /b %ERRORLEVEL%
