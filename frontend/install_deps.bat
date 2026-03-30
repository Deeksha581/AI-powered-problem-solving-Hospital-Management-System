@echo off
REM Batch script to install npm dependencies without PowerShell restrictions
cd /d "%~dp0"
node "%ProgramFiles%\nodejs\node_modules\npm\bin\npm-cli.js" install
