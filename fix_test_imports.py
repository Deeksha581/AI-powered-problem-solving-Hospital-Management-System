import re

with open('tests/test_subscription_handler.py', 'r') as f:
    content = f.read()

content = content.replace('lambda.functions.subscription.handler.', 'handler.')

with open('tests/test_subscription_handler.py', 'w') as f:
    f.write(content)

print("Fixed imports in test file")
