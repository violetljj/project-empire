@echo off
setlocal
cd /d "%~dp0..\..\.." || exit /b 1
set "BEVY_ASSET_ROOT=%CD%\dist\hearthford\game"
if /i "%~1"=="original" set "BEVY_ASSET_ROOT=%CD%\crates\empire-client"
set "EMPIRE_MATCH_CONFIG=%CD%\dist\hearthford\ford.json"
set "EMPIRE_CONTENT_REGISTRY=%CD%\crates\empire-client\src\host\registry.generated.json"
set "EMPIRE_WEBVIEW2_HUD=1"
set "EMPIRE_ASSET_WATCH=0"
set "EMPIRE_AI=off"
set "EMPIRE_AUDIO=1"
set "EMPIRE_LAB_FOCUS=26.8,28.5"
set "EMPIRE_LAB_ZOOM=17"
if /i "%~1"=="harvest" (
    set "BEVY_ASSET_ROOT=%CD%\dist\hearthford\harbour"
    set "EMPIRE_MATCH_CONFIG=%CD%\dist\hearthford\reach.json"
    set "EMPIRE_LOOK=harvest"
    set "EMPIRE_LAB_FOCUS=44.8,46.5"
    set "EMPIRE_WEBVIEW2_HUD=0"
    if /i "%~2"=="play" (
        set "EMPIRE_MATCH_CONFIG=%CD%\dist\hearthford\reach-play.json"
        set "EMPIRE_WEBVIEW2_HUD=1"
    )
)
if /i "%~1"=="ward" (
    set "BEVY_ASSET_ROOT=%CD%\dist\hearthford\harbour"
    set "EMPIRE_MATCH_CONFIG=%CD%\dist\hearthford\ward-build.json"
    if /i "%~2"=="row" set "EMPIRE_MATCH_CONFIG=%CD%\dist\hearthford\ward-row.json"
    if /i "%~2"=="court" set "EMPIRE_MATCH_CONFIG=%CD%\dist\hearthford\ward-court.json"
    set "EMPIRE_LOOK=harvest"
    set "EMPIRE_WARDS=1"
    set "EMPIRE_FORD="
    set "EMPIRE_FORD_MARKET="
    set "EMPIRE_LAB_FOCUS=43,45"
    set "EMPIRE_LAB_ZOOM=14"
    if /i "%~2"=="row" set "EMPIRE_LAB_ZOOM=16.5"
    if /i "%~2"=="court" set "EMPIRE_LAB_ZOOM=16.5"
)
if /i "%~1"=="oaths" (
    set "BEVY_ASSET_ROOT=%CD%\dist\hearthford\harbour"
    set "EMPIRE_MATCH_CONFIG=%CD%\dist\hearthford\oaths.json"
    set "EMPIRE_LOOK=harvest"
    set "EMPIRE_LAB_FOCUS=46.46,46.46"
    set "EMPIRE_LAB_ZOOM=19.0"
    set "EMPIRE_TILTSHIFT=0.5,0.368,0.227,3.3"
    set "EMPIRE_WEBVIEW2_HUD=0"
    set "EMPIRE_FORD=5"
    set "EMPIRE_FORD_MARKET=1"
    if /i "%~2"=="old" (
        set "EMPIRE_FORD_MARKET="
    ) else (
        if not "%~2"=="" set "EMPIRE_FORD=%~2"
    )
)
if /i "%~1"=="patrol" (
    set "EMPIRE_MATCH_CONFIG=%CD%\dist\hearthford\patrol.json"
    set "EMPIRE_LAB_FOCUS=27.32,32.8"
    set "EMPIRE_LAB_ZOOM=2.35"
    set "EMPIRE_WEBVIEW2_HUD=0"
)
if /i "%~1"=="east" (
    set "BEVY_ASSET_ROOT=%CD%\crates\empire-client"
    set "EMPIRE_MATCH_CONFIG=%CD%\dist\hearthford\east.json"
    set "EMPIRE_WEBVIEW2_HUD=0"
)
set "PATH=E:\codex-tools\tools\rust\rustup\toolchains\stable-x86_64-pc-windows-msvc\lib\rustlib\x86_64-pc-windows-msvc\lib;%CD%\target\debug\deps;%PATH%"
if /i "%BEVY_ASSET_ROOT%"=="%CD%\dist\hearthford\game" goto :game
if /i "%BEVY_ASSET_ROOT%"=="%CD%\dist\hearthford\harbour" goto :harbour
if not exist "%BEVY_ASSET_ROOT%\assets\manifest.json" goto :missing
if not exist "%EMPIRE_MATCH_CONFIG%" goto :missing
if not exist "target\debug\empire-client.exe" goto :missing
"target\debug\empire-client.exe"
exit /b %ERRORLEVEL%
:game
pwsh.exe -NoProfile -File "%~dp0editions.ps1" -Action Play -Edition game
exit /b %ERRORLEVEL%
:harbour
pwsh.exe -NoProfile -File "%~dp0editions.ps1" -Action Play -Edition harbour
exit /b %ERRORLEVEL%
:missing
echo Requires the local desktop build and the Hearthford preview from stage.py.
pause
exit /b 1
