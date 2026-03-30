#!/usr/bin/env python3
"""Fix indentation in handler.py"""

with open('lambda/functions/ai/handler.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Fix indentation for lines starting with 'elif' that should have 4 spaces
new_lines = []
for i, line in enumerate(lines):
    # Check if this is an elif at the start of the line (no indentation)
    if line.startswith('elif "/ai/'):
        # Add 4 spaces
        new_lines.append('    ' + line)
    else:
        new_lines.append(line)

# Write back
with open('lambda/functions/ai/handler.py', 'w', encoding='utf-8', newline='') as f:
    f.writelines(new_lines)

print('Indentation fixed successfully')
