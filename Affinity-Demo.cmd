@echo off
setlocal
cd /d "%~dp0"
python -m eval.affinity_demo --open
if errorlevel 1 pause
