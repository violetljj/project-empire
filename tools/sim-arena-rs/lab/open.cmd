@echo off
setlocal
pushd "%~dp0..\..\.." || exit /b 1
node tools\sim-arena-rs\lab\menu.mjs
set "result=%errorlevel%"
popd
if not "%result%"=="0" pause
exit /b %result%
