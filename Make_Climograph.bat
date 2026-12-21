@echo off
setlocal
pushd "%~dp0" || exit /b 1
title City Climograph Maker

if not exist "make_climograph.py" (
    echo Extract all files from the ZIP into the same folder, then run this launcher.
    goto failed
)

if not exist "terraclimate.py" (
    echo Extract all files from the ZIP into the same folder, then run this launcher.
    goto failed
)
if not exist "requirements.txt" (
    echo The requirements.txt file is missing. Extract the entire ZIP.
    goto failed
)

if exist ".venv\Scripts\python.exe" goto use_venv

py -3 -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_COMMAND=py -3"
    goto check_packages
)
python -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_COMMAND=python"
    goto check_packages
)
echo Python 3.10 or newer is required. Install it from https://www.python.org/downloads/windows/
echo Enable the Python launcher or Add Python to PATH during installation.
goto failed

:check_packages
%PYTHON_COMMAND% -c "import matplotlib, numpy, scipy" >nul 2>&1
if not errorlevel 1 goto run
echo Creating a local Python environment for this tool...
%PYTHON_COMMAND% -m venv ".venv"
if errorlevel 1 goto failed

:use_venv
set PYTHON_COMMAND=".venv\Scripts\python.exe"
%PYTHON_COMMAND% -c "import matplotlib, numpy, scipy" >nul 2>&1
if not errorlevel 1 goto run
echo Installing missing plotting packages. This is usually needed only on the first run.
%PYTHON_COMMAND% -m pip install -r requirements.txt
if errorlevel 1 goto failed

:run
%PYTHON_COMMAND% "make_climograph.py"
if errorlevel 1 goto failed
popd
exit /b 0

:failed
echo.
echo The launcher could not complete. See the message above.
pause
popd
exit /b 1
