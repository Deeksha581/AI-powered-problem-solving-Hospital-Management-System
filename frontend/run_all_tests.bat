@echo off
set CI=true
npx vitest run --reporter=verbose --no-coverage
