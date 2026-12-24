@echo off
cd /d "%~dp0"
rem Makes 3 unique videos, no clicks. Double-click, or schedule it in Windows Task Scheduler.
call vstudio.bat daily --count 3
pause
