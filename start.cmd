@echo off
cd /d "%~dp0"
if exist runtime\pythonw.exe (
 start "" "%~dp0runtime\pythonw.exe" "%~dp0oc.py"
) else (
 python oc.py
)
