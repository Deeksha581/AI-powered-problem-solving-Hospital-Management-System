import re

with open('tests/test_subscription_handler.py', 'r') as f:
    content = f.read()

# Replace function calls to use subscription_handler fixture
replacements = [
    ('handle_get_subscription_plans(event, mock_context)', 'subscription_handler.handle_get_subscription_plans(event, mock_context)'),
    ('handle_create_subscription(event, mock_context)', 'subscription_handler.handle_create_subscription(event, mock_context)'),
    ('handle_update_subscription(event, mock_context)', 'subscription_handler.handle_update_subscription(event, mock_context)'),
    ('handle_get_subscription_status(event, mock_context)', 'subscription_handler.handle_get_subscription_status(event, mock_context)'),
    ('handle_check_feature_access(event, mock_context)', 'subscription_handler.handle_check_feature_access(event, mock_context)'),
    ('handle_calculate_billing(event, mock_context)', 'subscription_handler.handle_calculate_billing(event, mock_context)'),
    ('handle_get_usage_report(event, mock_context)', 'subscription_handler.handle_get_usage_report(event, mock_context)'),
    ('handle_scheduled_renewal_reminders(event, mock_context)', 'subscription_handler.handle_scheduled_renewal_reminders(event, mock_context)'),
    ('_get_current_subscription("test-tenant-123")', 'subscription_handler._get_current_subscription("test-tenant-123")'),
    ('_expire_subscription("test-tenant-123", mock_subscription)', 'subscription_handler._expire_subscription("test-tenant-123", mock_subscription)'),
    ('handler(event, mock_context)', 'subscription_handler.handler(event, mock_context)'),
]

for old, new in replacements:
    content = content.replace(old, new)

# Add subscription_handler to test method signatures
content = re.sub(r'def test_(\w+)\(self, (mock_\w+)', r'def test_\1(self, subscription_handler, \2', content)

with open('tests/test_subscription_handler.py', 'w') as f:
    f.write(content)

print("Fixed test methods")
