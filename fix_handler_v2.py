#!/usr/bin/env python3
"""Fix the handler.py file properly"""

with open('lambda/functions/ai/handler.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the concatenated line by adding a newline
content = content.replace(
    'return handle_accept_staff_recommendation(event, context)    elif "/ai/readmission-metrics/calculate" in path:',
    'return handle_accept_staff_recommendation(event, context)\n    elif "/ai/readmission-metrics/calculate" in path:'
)

# Remove any duplicate route sections
lines = content.split('\n')
new_lines = []
seen_readmission_calc = False

for line in lines:
    # Skip duplicate readmission routes
    if 'elif "/ai/readmission-metrics/calculate" in path:' in line:
        if seen_readmission_calc:
            # Skip this and the next 2 lines (the if and return)
            continue
        seen_readmission_calc = True
    
    new_lines.append(line)

# Write back
with open('lambda/functions/ai/handler.py', 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(new_lines))

print('Handler fixed successfully')
