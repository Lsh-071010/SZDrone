@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "PY=.venv\Scripts\python.exe"
if exist "runtime\python.exe" (
    set "PY=runtime\python.exe"
    goto model
)
if exist "%PY%" goto dependencies
for %%V in (3.12 3.11 3.13) do (
    py -%%V -c "import struct, sys; sys.exit(struct.calcsize('P') != 8)" >nul 2>&1
    if not errorlevel 1 (
        py -%%V -m venv .venv
        if errorlevel 1 goto fail
        goto dependencies
    )
)
python -c "import struct,sys; sys.exit(not (struct.calcsize('P') == 8 and (3,11) <= sys.version_info[:2] <= (3,13)))" >nul 2>&1
if errorlevel 1 (
    echo Please install Python 3.12 x64 with pip and add it to PATH.
    goto fail
)
python -m venv .venv
if errorlevel 1 goto fail
:dependencies
"%PY%" -c "import cv2,numpy,importlib.util;assert importlib.util.find_spec('onnxruntime')" >nul 2>&1
if not errorlevel 1 goto model
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fail
:model
"%PY%" assets.py
if errorlevel 1 goto fail
"%PY%" app.py
if errorlevel 1 goto fail
popd
exit /b 0
:fail
echo See README.md for setup and troubleshooting.
popd
pause
exit /b 1
