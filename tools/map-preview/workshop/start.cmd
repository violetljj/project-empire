@echo off
setlocal
cd /d "%~dp0..\..\.."
call node tools/job-lock/cli.mjs run --name blackwood-workshop --resource compile -- node tools/build-cache/cargo.mjs build --release --jobs 8 --locked --manifest-path tools/map-preview/Cargo.toml
if errorlevel 1 (pause & exit /b 1)
node --experimental-strip-types tools/map-preview/workshop/server.mjs --open
if errorlevel 1 pause
