@echo off
cd /d "%~dp0"
node node_modules/vitest/vitest.mjs run src/pages/doctor/__tests__/
