#!/usr/bin/env python3
"""Fix the handler.py file by removing duplicate routes and fixing newlines"""

with open('lambda/functions/ai/handler.py', 'r') as f:
    content = f.read()

# Find and remove the malformed routes
lines = content.split('\n')

# Find the staffing route and the return statement
new_lines = []
skip_until_return = False
found_staffing = False
added_routes = False

for i, line in enumerate(lines):
    # Check if we're at the staffing route end
    if 'return handle_accept_staff_recommendation(event, context)' in line and not added_routes:
        # Add this line properly
        new_lines.append(line)
        # Add the new routes
        new_lines.append('    elif "/ai/readmission-metrics/calculate" in path:')
        new_lines.append('        if http_method == "POST":')
        new_lines.append('            return handle_calculate_readmission_metrics(event, context)')
        new_lines.append('    elif "/ai/readmission-metrics" in path:')
        new_lines.append('        if http_method == "GET":')
        new_lines.append('            return handle_get_readmission_metrics(event, context)')
        new_lines.append('    elif "/ai/query" in path:')
        new_lines.append('        if http_method == "POST":')
        new_lines.append('            return handle_natural_language_query(event, context)')
        new_lines.append('')
        added_routes = True
        skip_until_return = True
        continue
    
    # Skip duplicate routes until we hit the return statement
    if skip_until_return:
        if 'return ResponseFormatter.error(' in line:
            skip_until_return = False
            new_lines.append(line)
        continue
    
    new_lines.append(line)

# Write back
with open('lambda/functions/ai/handler.py', 'w') as f:
    f.write('\n'.join(new_lines))

print('Handler fixed successfully')
