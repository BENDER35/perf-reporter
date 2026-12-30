@echo off
set SCRIPT_DIR=%~dp0
set ROOT_DIR=%SCRIPT_DIR%..
if "%PYTHON%"=="" set PYTHON=python
"%PYTHON%" "%ROOT_DIR%\src\perf_reporter.py" %*
