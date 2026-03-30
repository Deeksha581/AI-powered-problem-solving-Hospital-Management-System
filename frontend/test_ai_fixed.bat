@echo off
cd /d "%~dp0"
echo Running AI Features Tests...
call npm test -- --run src/pages/ai/__tests__/ > ai_test_results_fixed.txt 2>&1
echo Tests complete. Results saved to ai_test_results_fixed.txt
type ai_test_results_fixed.txt
