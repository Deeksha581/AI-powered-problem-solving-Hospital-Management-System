"""Natural Language Query processing functions for AI Service"""
import json
import boto3
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from decimal import Decimal
from utils.dynamodb_helper import DynamoDBHelper

# Initialize Bedrock client
try:
    bedrock_runtime = boto3.client("bedrock-runtime", region_name="us-east-1")
except Exception:
    bedrock_runtime = None

# Initialize DynamoDB helper
db_helper = None


def set_db_helper(helper: DynamoDBHelper):
    """Set the DynamoDB helper instance"""
    global db_helper
    db_helper = helper


def process_natural_language_query(
    tenant_id: str, 
    query: str, 
    user_id: str
) -> Dict[str, Any]:
    """
    Process a natural language query and return relevant data
    
    Args:
        tenant_id: The tenant identifier
        query: The natural language query from the user
        user_id: The user making the query
        
    Returns:
        Dictionary containing response, data, and metadata
    """
    try:
        start_time = time.time()
        
        # Step 1: Interpret the query using Bedrock
        query_interpretation = interpret_query_with_bedrock(query)
        
        if not query_interpretation.get("success"):
            # Query is ambiguous, return clarification questions
            return {
                "success": False,
                "needs_clarification": True,
                "clarification_questions": query_interpretation.get("clarification_questions", []),
                "original_query": query,
                "processing_time": time.time() - start_time,
            }
        
        # Step 2: Extract query intent and parameters
        intent = query_interpretation.get("intent")
        parameters = query_interpretation.get("parameters", {})
        
        # Step 3: Retrieve relevant data based on intent
        data_result = retrieve_data_for_intent(tenant_id, intent, parameters)
        
        # Step 4: Generate natural language response
        response_text = generate_response_with_bedrock(
            query=query,
            intent=intent,
            data=data_result,
        )
        
        # Step 5: Log query and response for audit
        log_query_audit(tenant_id, user_id, query, intent, response_text)
        
        processing_time = time.time() - start_time
        
        return {
            "success": True,
            "query": query,
            "intent": intent,
            "response": response_text,
            "data": data_result.get("data"),
            "visualizations": data_result.get("visualizations", []),
            "processing_time": processing_time,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
        
    except Exception as e:
        print(f"Error processing natural language query: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "query": query,
        }


def interpret_query_with_bedrock(query: str) -> Dict[str, Any]:
    """
    Use Amazon Bedrock to interpret the natural language query
    
    Args:
        query: The natural language query
        
    Returns:
        Dictionary with intent, parameters, and clarification needs
    """
    try:
        if not bedrock_runtime:
            # Fallback to rule-based interpretation for testing
            return interpret_query_rule_based(query)
        
        # Prepare the prompt for Bedrock
        system_prompt = """You are a hospital management system query interpreter. 
Your task is to analyze natural language queries and extract:
1. The intent (what the user wants to know)
2. Parameters (time ranges, filters, specific entities)
3. Whether clarification is needed

Supported query types:
- Patient statistics (count, demographics, admissions)
- Revenue metrics (total, by period, by department)
- Inventory status (stock levels, expiring items, low stock)
- Operational metrics (bed occupancy, waiting times, staff utilization)

Respond in JSON format with:
{
  "success": true/false,
  "intent": "patient_statistics|revenue_metrics|inventory_status|operational_metrics",
  "parameters": {
    "date_range": {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"},
    "filters": {},
    "metric_type": "specific metric requested"
  },
  "clarification_questions": ["question1", "question2"] (if ambiguous)
}"""

        user_prompt = f"Query: {query}\n\nInterpret this query and extract the intent and parameters."
        
        # Call Bedrock Claude 3
        request_body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 1000,
            "temperature": 0.1,
            "messages": [
                {
                    "role": "user",
                    "content": f"{system_prompt}\n\n{user_prompt}"
                }
            ]
        }
        
        response = bedrock_runtime.invoke_model(
            modelId="anthropic.claude-3-sonnet-20240229-v1:0",
            body=json.dumps(request_body),
        )
        
        response_body = json.loads(response["body"].read())
        content = response_body.get("content", [{}])[0].get("text", "{}")
        
        # Parse the JSON response
        interpretation = json.loads(content)
        
        return interpretation
        
    except Exception as e:
        print(f"Error interpreting query with Bedrock: {str(e)}")
        # Fallback to rule-based interpretation
        return interpret_query_rule_based(query)


def interpret_query_rule_based(query: str) -> Dict[str, Any]:
    """
    Fallback rule-based query interpretation
    
    Args:
        query: The natural language query
        
    Returns:
        Dictionary with intent and parameters
    """
    query_lower = query.lower()
    
    # Patient statistics keywords
    if any(word in query_lower for word in ["patient", "admission", "discharge", "count"]):
        return {
            "success": True,
            "intent": "patient_statistics",
            "parameters": {
                "date_range": get_default_date_range(query_lower),
                "metric_type": "count",
            }
        }
    
    # Revenue keywords
    elif any(word in query_lower for word in ["revenue", "income", "payment", "billing"]):
        return {
            "success": True,
            "intent": "revenue_metrics",
            "parameters": {
                "date_range": get_default_date_range(query_lower),
                "metric_type": "total_revenue",
            }
        }
    
    # Inventory keywords
    elif any(word in query_lower for word in ["inventory", "stock", "medicine", "supply"]):
        return {
            "success": True,
            "intent": "inventory_status",
            "parameters": {
                "metric_type": "current_levels",
            }
        }
    
    # Operational metrics keywords
    elif any(word in query_lower for word in ["bed", "occupancy", "waiting", "operational"]):
        return {
            "success": True,
            "intent": "operational_metrics",
            "parameters": {
                "date_range": get_default_date_range(query_lower),
                "metric_type": "bed_occupancy",
            }
        }
    
    # Ambiguous query
    else:
        return {
            "success": False,
            "needs_clarification": True,
            "clarification_questions": [
                "Are you asking about patient statistics, revenue, inventory, or operational metrics?",
                "What time period are you interested in?",
            ]
        }


def get_default_date_range(query: str) -> Dict[str, str]:
    """Extract or infer date range from query"""
    today = datetime.utcnow().date()
    
    if "today" in query:
        return {
            "start": today.isoformat(),
            "end": today.isoformat(),
        }
    elif "week" in query or "7 days" in query:
        return {
            "start": (today - timedelta(days=7)).isoformat(),
            "end": today.isoformat(),
        }
    elif "month" in query or "30 days" in query:
        return {
            "start": (today - timedelta(days=30)).isoformat(),
            "end": today.isoformat(),
        }
    elif "year" in query:
        return {
            "start": (today - timedelta(days=365)).isoformat(),
            "end": today.isoformat(),
        }
    else:
        # Default to last 30 days
        return {
            "start": (today - timedelta(days=30)).isoformat(),
            "end": today.isoformat(),
        }


def retrieve_data_for_intent(
    tenant_id: str, 
    intent: str, 
    parameters: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Retrieve relevant data based on query intent
    
    Args:
        tenant_id: The tenant identifier
        intent: The query intent
        parameters: Query parameters
        
    Returns:
        Dictionary with data and visualization suggestions
    """
    try:
        if intent == "patient_statistics":
            return get_patient_statistics(tenant_id, parameters)
        elif intent == "revenue_metrics":
            return get_revenue_metrics(tenant_id, parameters)
        elif intent == "inventory_status":
            return get_inventory_status(tenant_id, parameters)
        elif intent == "operational_metrics":
            return get_operational_metrics(tenant_id, parameters)
        else:
            return {
                "success": False,
                "error": f"Unknown intent: {intent}",
            }
            
    except Exception as e:
        print(f"Error retrieving data for intent {intent}: {str(e)}")
        return {
            "success": False,
            "error": str(e),
        }


def get_patient_statistics(tenant_id: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Get patient statistics based on parameters"""
    try:
        date_range = parameters.get("date_range", {})
        start_date = date_range.get("start")
        end_date = date_range.get("end")
        
        # Query patients
        patients = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#PATIENTS",
        )
        
        # Filter by date range if provided
        filtered_patients = []
        for patient in patients:
            admission_date_str = patient.get("admission_date", "")
            if admission_date_str:
                try:
                    admission_date = datetime.fromisoformat(admission_date_str.replace("Z", "")).date()
                    if start_date and end_date:
                        start = datetime.fromisoformat(start_date).date()
                        end = datetime.fromisoformat(end_date).date()
                        if start <= admission_date <= end:
                            filtered_patients.append(patient)
                    else:
                        filtered_patients.append(patient)
                except ValueError:
                    continue
        
        # Calculate statistics
        total_patients = len(filtered_patients)
        admitted_patients = len([p for p in filtered_patients if not p.get("discharge_date")])
        discharged_patients = len([p for p in filtered_patients if p.get("discharge_date")])
        
        # Demographics
        gender_distribution = {}
        for patient in filtered_patients:
            gender = patient.get("gender", "Unknown")
            gender_distribution[gender] = gender_distribution.get(gender, 0) + 1
        
        return {
            "success": True,
            "data": {
                "total_patients": total_patients,
                "admitted_patients": admitted_patients,
                "discharged_patients": discharged_patients,
                "gender_distribution": gender_distribution,
                "date_range": date_range,
            },
            "visualizations": [
                {
                    "type": "bar_chart",
                    "title": "Patient Admissions vs Discharges",
                    "data": {
                        "Admitted": admitted_patients,
                        "Discharged": discharged_patients,
                    }
                },
                {
                    "type": "pie_chart",
                    "title": "Gender Distribution",
                    "data": gender_distribution,
                }
            ]
        }
        
    except Exception as e:
        print(f"Error getting patient statistics: {str(e)}")
        return {"success": False, "error": str(e)}


def get_revenue_metrics(tenant_id: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Get revenue metrics based on parameters"""
    try:
        date_range = parameters.get("date_range", {})
        start_date = date_range.get("start")
        end_date = date_range.get("end")
        
        # Query payments
        payments = db_helper.query_gsi2(
            tenant_id=tenant_id,
            gsi2pk=f"TENANT#{tenant_id}#PAYMENTS",
        )
        
        # Filter by date range
        filtered_payments = []
        total_revenue = Decimal("0")
        payment_methods = {}
        
        for payment in payments:
            timestamp_str = payment.get("timestamp", "")
            if timestamp_str:
                try:
                    payment_date = datetime.fromisoformat(timestamp_str.replace("Z", "")).date()
                    if start_date and end_date:
                        start = datetime.fromisoformat(start_date).date()
                        end = datetime.fromisoformat(end_date).date()
                        if start <= payment_date <= end:
                            filtered_payments.append(payment)
                            amount = payment.get("amount", Decimal("0"))
                            total_revenue += amount
                            
                            method = payment.get("payment_method", "Unknown")
                            payment_methods[method] = payment_methods.get(method, Decimal("0")) + amount
                except ValueError:
                    continue
        
        return {
            "success": True,
            "data": {
                "total_revenue": float(total_revenue),
                "total_transactions": len(filtered_payments),
                "payment_methods": {k: float(v) for k, v in payment_methods.items()},
                "date_range": date_range,
            },
            "visualizations": [
                {
                    "type": "line_chart",
                    "title": "Revenue Over Time",
                    "data": {"Total Revenue": float(total_revenue)}
                },
                {
                    "type": "pie_chart",
                    "title": "Revenue by Payment Method",
                    "data": {k: float(v) for k, v in payment_methods.items()},
                }
            ]
        }
        
    except Exception as e:
        print(f"Error getting revenue metrics: {str(e)}")
        return {"success": False, "error": str(e)}


def get_inventory_status(tenant_id: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Get inventory status based on parameters"""
    try:
        # Query inventory items
        items = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#INVENTORY",
        )
        
        total_items = len(items)
        low_stock_items = []
        categories = {}
        
        for item in items:
            current_qty = item.get("current_quantity", 0)
            reorder_level = item.get("reorder_level", 0)
            category = item.get("category", "Unknown")
            
            if current_qty <= reorder_level:
                low_stock_items.append({
                    "item_name": item.get("item_name"),
                    "current_quantity": current_qty,
                    "reorder_level": reorder_level,
                })
            
            categories[category] = categories.get(category, 0) + 1
        
        return {
            "success": True,
            "data": {
                "total_items": total_items,
                "low_stock_count": len(low_stock_items),
                "low_stock_items": low_stock_items[:10],  # Top 10
                "categories": categories,
            },
            "visualizations": [
                {
                    "type": "bar_chart",
                    "title": "Inventory by Category",
                    "data": categories,
                },
                {
                    "type": "gauge",
                    "title": "Low Stock Alert",
                    "data": {
                        "value": len(low_stock_items),
                        "max": total_items,
                    }
                }
            ]
        }
        
    except Exception as e:
        print(f"Error getting inventory status: {str(e)}")
        return {"success": False, "error": str(e)}


def get_operational_metrics(tenant_id: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    """Get operational metrics based on parameters"""
    try:
        # Get bed occupancy
        config = db_helper.get_item(
            tenant_id=tenant_id,
            pk=f"TENANT#{tenant_id}#CONFIG",
            sk="CURRENT",
        )
        
        total_beds = config.get("bed_count", 100) if config else 100
        
        # Count currently admitted patients
        patients = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#PATIENTS",
        )
        
        occupied_beds = len([p for p in patients if not p.get("discharge_date")])
        occupancy_percentage = (occupied_beds / total_beds * 100) if total_beds > 0 else 0
        
        return {
            "success": True,
            "data": {
                "bed_occupancy": {
                    "total_beds": total_beds,
                    "occupied_beds": occupied_beds,
                    "occupancy_percentage": round(occupancy_percentage, 2),
                },
                "current_patients": occupied_beds,
            },
            "visualizations": [
                {
                    "type": "gauge",
                    "title": "Bed Occupancy",
                    "data": {
                        "value": occupancy_percentage,
                        "max": 100,
                    }
                },
                {
                    "type": "bar_chart",
                    "title": "Bed Status",
                    "data": {
                        "Occupied": occupied_beds,
                        "Available": total_beds - occupied_beds,
                    }
                }
            ]
        }
        
    except Exception as e:
        print(f"Error getting operational metrics: {str(e)}")
        return {"success": False, "error": str(e)}


def generate_response_with_bedrock(
    query: str, 
    intent: str, 
    data: Dict[str, Any]
) -> str:
    """
    Generate a natural language response using Bedrock
    
    Args:
        query: Original user query
        intent: Interpreted intent
        data: Retrieved data
        
    Returns:
        Natural language response string
    """
    try:
        if not bedrock_runtime:
            # Fallback to template-based response
            return generate_response_template(query, intent, data)
        
        # Prepare prompt for Bedrock
        system_prompt = """You are a helpful hospital management system assistant. 
Generate a clear, concise natural language response to the user's query based on the provided data.
Include key metrics and insights. Keep the response professional and easy to understand."""

        data_summary = json.dumps(data.get("data", {}), indent=2, default=str)
        
        user_prompt = f"""User Query: {query}
Intent: {intent}
Data: {data_summary}

Generate a natural language response that answers the user's question."""

        request_body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 500,
            "temperature": 0.3,
            "messages": [
                {
                    "role": "user",
                    "content": f"{system_prompt}\n\n{user_prompt}"
                }
            ]
        }
        
        response = bedrock_runtime.invoke_model(
            modelId="anthropic.claude-3-sonnet-20240229-v1:0",
            body=json.dumps(request_body),
        )
        
        response_body = json.loads(response["body"].read())
        response_text = response_body.get("content", [{}])[0].get("text", "")
        
        return response_text
        
    except Exception as e:
        print(f"Error generating response with Bedrock: {str(e)}")
        return generate_response_template(query, intent, data)


def generate_response_template(query: str, intent: str, data: Dict[str, Any]) -> str:
    """Generate a template-based response as fallback"""
    data_dict = data.get("data", {})
    
    if intent == "patient_statistics":
        total = data_dict.get("total_patients", 0)
        admitted = data_dict.get("admitted_patients", 0)
        discharged = data_dict.get("discharged_patients", 0)
        return f"Based on your query, here are the patient statistics: There are {total} total patients in the specified period, with {admitted} currently admitted and {discharged} discharged."
    
    elif intent == "revenue_metrics":
        revenue = data_dict.get("total_revenue", 0)
        transactions = data_dict.get("total_transactions", 0)
        return f"The total revenue for the specified period is ${revenue:,.2f} from {transactions} transactions."
    
    elif intent == "inventory_status":
        total = data_dict.get("total_items", 0)
        low_stock = data_dict.get("low_stock_count", 0)
        return f"Your inventory has {total} total items, with {low_stock} items currently below reorder level."
    
    elif intent == "operational_metrics":
        occupancy = data_dict.get("bed_occupancy", {})
        percentage = occupancy.get("occupancy_percentage", 0)
        occupied = occupancy.get("occupied_beds", 0)
        total_beds = occupancy.get("total_beds", 0)
        return f"Current bed occupancy is {percentage:.1f}% with {occupied} of {total_beds} beds occupied."
    
    else:
        return "I've retrieved the requested information. Please see the data section for details."


def log_query_audit(
    tenant_id: str, 
    user_id: str, 
    query: str, 
    intent: str, 
    response: str
):
    """Log the query and response to audit table"""
    try:
        timestamp = datetime.utcnow().isoformat() + "Z"
        year_month = datetime.utcnow().strftime("%Y-%m")
        
        audit_entry = {
            "PK": f"TENANT#{tenant_id}#AUDIT#{year_month}",
            "SK": f"TIMESTAMP#{timestamp}#{user_id}",
            "GSI1PK": f"TENANT#{tenant_id}#AUDIT",
            "GSI1SK": f"USER#{user_id}#TIMESTAMP#{timestamp}",
            "GSI2PK": f"TENANT#{tenant_id}#AUDIT",
            "GSI2SK": f"ACTION#NLQuery#TIMESTAMP#{timestamp}",
            "tenant_id": tenant_id,
            "user_id": user_id,
            "event_type": "NaturalLanguageQuery",
            "action": "Query",
            "resource_type": "AIService",
            "resource_id": "nl_query",
            "timestamp": timestamp,
            "metadata": {
                "query": query,
                "intent": intent,
                "response_preview": response[:200] if len(response) > 200 else response,
            },
            "is_immutable": True,
        }
        
        db_helper.put_item(tenant_id, audit_entry)
        print(f"Logged NL query audit entry for user {user_id}")
        
    except Exception as e:
        print(f"Error logging query audit: {str(e)}")
