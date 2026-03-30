#!/usr/bin/env python3
"""Add missing readmission and query routes to AI handler"""

with open('lambda/functions/ai/handler.py', 'r') as f:
    lines = f.readlines()

# Find the line with 'return ResponseFormatter.error(' after staffing route
insert_index = None
for i, line in enumerate(lines):
    if 'return ResponseFormatter.error(' in line and i > 70:
        insert_index = i
        break

if insert_index:
    new_routes = [
        '    elif "/ai/readmission-metrics/calculate" in path:\n',
        '        if http_method == "POST":\n',
        '            return handle_calculate_readmission_metrics(event, context)\n',
        '    elif "/ai/readmission-metrics" in path:\n',
        '        if http_method == "GET":\n',
        '            return handle_get_readmission_metrics(event, context)\n',
        '    elif "/ai/query" in path:\n',
        '        if http_method == "POST":\n',
        '            return handle_natural_language_query(event, context)\n',
        '\n',
    ]
    lines = lines[:insert_index] + new_routes + lines[insert_index:]
    
    with open('lambda/functions/ai/handler.py', 'w') as f:
        f.writelines(lines)
    print(f'Routes added successfully at line {insert_index}')
else:
    print('Could not find insertion point')
