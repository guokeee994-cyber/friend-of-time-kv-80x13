@echo off
setlocal
pushd "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
py -3.12 -V >nul 2>&1
if not errorlevel 1 goto pylauncher
python -c "import sys; sys.exit(sys.version_info[:2]!=(3,12))" >nul 2>&1
if not errorlevel 1 goto normal
where uv >nul 2>&1
if not errorlevel 1 goto uvlauncher
echo Install 64-bit Python 3.12 from https://www.python.org/downloads/windows/ and retry.
set result=1
goto done
:pylauncher
py -3.12 -B -X utf8 start.py %*
goto save
:normal
python -B -X utf8 start.py %*
goto save
:uvlauncher
uv run --no-project --python 3.12 python -B -X utf8 start.py %*
:save
set result=%errorlevel%
:done
popd
if "%~1"=="" pause
exit /b %result%
