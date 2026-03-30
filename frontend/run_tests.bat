@echo off
set CI=true
set NODE_ENV=test
npx vitest run --reporter=verbose --no-coverage
