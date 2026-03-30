"""Script to add readmission imports to handler.py"""

# Read the handler file
with open('lambda/functions/ai/handler.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Define the imports to add
imports_to_add = '''
# Import readmission monitoring handlers
from readmission_handlers import (
    handle_get_readmission_metrics,
    handle_calculate_readmission_metrics,
)

# Import readmission monitoring functions for tests
from readmission_functions import (
    get_readmission_metrics,
    calculate_readmission_rate,
    fetch_discharged_patients,
    check_patient_readmission,
    is_related_diagnosis,
    identify_high_readmission_categories,
    generate_readmission_alert,
    get_readmission_recommendations,
    send_readmission_alert,
    track_readmission_trends,
)
'''

# Find the position to insert (after DynamoDBHelper import)
insert_marker = "from utils.dynamodb_helper import DynamoDBHelper"
if insert_marker in content:
    # Find the position after this line
    pos = content.find(insert_marker)
    end_of_line = content.find('\n', pos)
    
    # Insert the imports
    new_content = content[:end_of_line+1] + imports_to_add + content[end_of_line+1:]
    
    # Write back
    with open('lambda/functions/ai/handler.py', 'w', encoding='utf-8') as f:
        f.write(new_content)
    
    print("✅ Successfully added readmission imports to handler.py")
else:
    print("❌ Could not find insertion point in handler.py")
