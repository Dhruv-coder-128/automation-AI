@echo off
title Video Studio
cd /d "%~dp0"
set "PY=%~dp0..\_repos\claude-animation-skills\kit\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
echo Starting Video Studio ...
"%PY%" -m vstudio.server --open
if errorlevel 1 pause
