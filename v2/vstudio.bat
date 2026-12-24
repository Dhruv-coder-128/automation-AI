@echo off
setlocal
set "PY=%~dp0..\_repos\claude-animation-skills\kit\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
set "PYTHONPATH=%~dp0"
"%PY%" -m vstudio %*
