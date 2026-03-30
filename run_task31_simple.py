#!/usr/bin/env python3
import subprocess
import os

os.chdir('frontend')
result = subprocess.run(['npm.cmd', 'test', '--', '--run', 'src/pages/doctor/__tests__/'], capture_output=False, text=True)
exit(result.returncode)
