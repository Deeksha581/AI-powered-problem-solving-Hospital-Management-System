#!/usr/bin/env python3
import subprocess
import os
import sys

os.chdir('frontend')
cmd = ['npm.cmd', 'test', '--', '--run', '--reporter=verbose', 'src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx']
result = subprocess.run(cmd)
sys.exit(result.returncode)
