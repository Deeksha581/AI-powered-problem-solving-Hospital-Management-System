#!/usr/bin/env python3
import subprocess
import sys
import os

def run_tests():
    """Run only the failing tests"""
    os.chdir('frontend')
    
    env = os.environ.copy()
    env['CI'] = 'true'
    env['NODE_ENV'] = 'test'
    
    # Run tests one by one to see which ones fail
    test_files = [
        'src/pages/__tests__/LoginPage.test.tsx',
        'src/pages/admin/__tests__/UserManagementPage.test.tsx',
        'src/pages/billing/__tests__/InvoiceManagementPage.test.tsx',
        'src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx',
    ]
    
    for test_file in test_files:
        print(f"\n{'='*80}")
        print(f"Running: {test_file}")
        print('='*80)
        
        cmd = [
            'npx', 'vitest', 'run',
            '--no-watch',
            '--reporter=verbose',
            test_file
        ]
        
        try:
            result = subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            print(result.stdout)
            if result.stderr:
                print("STDERR:", result.stderr)
                
            if result.returncode != 0:
                print(f"\n❌ {test_file} FAILED")
            else:
                print(f"\n✅ {test_file} PASSED")
                
        except subprocess.TimeoutExpired:
            print(f"\n❌ {test_file} TIMED OUT")
        except Exception as e:
            print(f"\n❌ Error running {test_file}: {e}")

if __name__ == '__main__':
    run_tests()
