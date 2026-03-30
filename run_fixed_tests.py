#!/usr/bin/env python3
"""
Script to run the fixed frontend tests
"""
import subprocess
import sys

def run_test(test_path, test_name):
    """Run a specific test and return the result"""
    print(f"\n{'='*80}")
    print(f"Running: {test_name}")
    print(f"{'='*80}\n")
    
    cmd = [
        'node',
        'node_modules/vitest/vitest.mjs',
        'run',
        test_path,
        '--reporter=verbose'
    ]
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
            cwd='frontend'
        )
        
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        print(f"❌ Test timed out after 120 seconds")
        return False
    except Exception as e:
        print(f"❌ Error running test: {e}")
        return False

def main():
    print("Testing Fixed Frontend Tests")
    print("="*80)
    
    tests = [
        {
            'path': 'src/pages/ai/__tests__/NLQueryPage.test.tsx',
            'name': 'NLQueryPage Tests (Fixed history click test)'
        },
        {
            'path': 'src/pages/doctor/__tests__/DischargeSummaryPage.test.tsx',
            'name': 'DischargeSummaryPage Tests (Fixed dialog tests)'
        }
    ]
    
    results = {}
    for test in tests:
        results[test['name']] = run_test(test['path'], test['name'])
    
    # Print summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    for name, passed in results.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{status}: {name}")
    
    all_passed = all(results.values())
    
    if all_passed:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print("\n❌ Some tests failed")
        return 1

if __name__ == '__main__':
    sys.exit(main())
