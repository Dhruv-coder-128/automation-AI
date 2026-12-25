@echo off
title Video Studio: take the last change back
cd /d "%~dp0"
set "PY=%~dp0..\_repos\claude-animation-skills\kit\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -I "%~dp0vstudio\rescue.py"
pause
