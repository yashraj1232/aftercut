@echo off
setlocal
curl.exe --silent --fail --noproxy "*" --max-time 2 "http://127.0.0.1:8766/api/health" | findstr /c:"Aftercut Studio" >nul
if not errorlevel 1 (
  start "" "http://127.0.0.1:8766/"
  exit /b 0
)
pushd "%~dp0"
python -B server.py --open
set "AFTERCUT_EXIT=%ERRORLEVEL%"
popd
if not "%AFTERCUT_EXIT%"=="0" pause
exit /b %AFTERCUT_EXIT%
