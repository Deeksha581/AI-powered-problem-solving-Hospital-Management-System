import subprocess
import sys
import os

os.chdir('frontend')
result = subprocess.run(
    'npx vitest run src/pages/admin/__tests__/AdminDashboardPage.test.tsx',
    capture_output=True,
    text=True,
    shell=True
)

print(result.stdout)
print(result.stderr, file=sys.stderr)

# Write to file as well
with open('../test_admin_dashboard_output.txt', 'w', encoding='utf-8') as f:
    f.write(result.stdout)
    f.write('\n--- STDERR ---\n')
    f.write(result.stderr)

sys.exit(result.returncode)
