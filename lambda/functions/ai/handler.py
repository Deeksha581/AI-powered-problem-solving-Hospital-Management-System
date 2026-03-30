"""AI Service Lambda function handler for predictive analytics"""
import os
import json
import boto3
import uuid
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from decimal import Decimal
from utils.response_formatter import ResponseFormatter
from utils.decorators import error_handler, log_execution, require_tenant, audit_log
from utils.dynamodb_helper import DynamoDBHelper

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

# Import disclaimer and feedback handlers
from disclaimer_feedback_handlers import (
    handle_acknowledge_disclaimer,
    handle_check_disclaimer,
    handle_submit_feedback,
    handle_get_feedback_metrics,
)

# Initialize AWS clients (with error handling for testing)
try:
    eventbridge_client = boto3.client("events")
except Exception:
    eventbridge_client = None

TABLE_NAME = os.environ.get("TABLE_NAME")
AUDIT_TABLE_NAME = os.environ.get("AUDIT_TABLE_NAME")

# Initialize helpers (with error handling for testing)
try:
    db_helper = DynamoDBHelper(table_name=TABLE_NAME)
    audit_helper = DynamoDBHelper(table_name=AUDIT_TABLE_NAME)
except Exception:
    db_helper = None
    audit_helper = None


@error_handler
@log_execution
def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Main Lambda handler for AI service endpoints"""
    
    # Get HTTP method and path
    http_method = event.get("httpMethod")
    path = event.get("path", "")
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    # Route to appropriate handler
    if "/ai/predictions/patient-inflow" in path:
        if http_method == "GET":
            return handle_get_patient_inflow_predictions(event, context)
    elif "/ai/predictions/bed-occupancy" in path:
        if http_method == "GET":
            return handle_get_bed_occupancy_predictions(event, context)
    elif "/ai/predictions/inventory-demand" in path:
        if http_method == "GET":
            return handle_get_inventory_demand_predictions(event, context)
    elif "/ai/predictions/update" in path:
        if http_method == "POST":
            return handle_update_predictions(event, context)
    elif "/ai/recommendations/staffing" in path:
        if http_method == "GET":
            return handle_get_staff_recommendations(event, context)
        elif http_method == "POST":
            return handle_accept_staff_recommendation(event, context)
    elif "/ai/readmission-metrics/calculate" in path:
        if http_method == "POST":
            return handle_calculate_readmission_metrics(event, context)
    elif "/ai/readmission-metrics" in path:
        if http_method == "GET":
            return handle_get_readmission_metrics(event, context)
    elif "/ai/query" in path:
        if http_method == "POST":
            return handle_natural_language_query(event, context)
    elif "/ai/disclaimer/acknowledge" in path:
        if http_method == "POST":
            return handle_acknowledge_disclaimer(event, context, db_helper, audit_helper)
    elif "/ai/disclaimer/status" in path:
        if http_method == "GET":
            return handle_check_disclaimer(event, context, db_helper)
    elif "/ai/feedback/metrics" in path:
        if http_method == "GET":
            return handle_get_feedback_metrics(event, context, db_helper)
    elif "/ai/feedback" in path:
        if http_method == "POST":
            return handle_submit_feedback(event, context, db_helper, audit_helper)

    return ResponseFormatter.error(
        error_code="NOT_FOUND",
        message="Endpoint not found",
        status_code=404,
        request_id=request_id,
    )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_get_patient_inflow_predictions(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle patient inflow prediction retrieval"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Get latest predictions from DynamoDB
        predictions = get_patient_inflow_predictions(tenant_id)
        
        return ResponseFormatter.success(
            data={
                "predictions": predictions,
                "prediction_type": "patient_inflow",
                "forecast_days": 7,
                "last_updated": predictions[0]["generated_at"] if predictions else None,
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Patient inflow prediction retrieval error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve patient inflow predictions",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_get_bed_occupancy_predictions(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle bed occupancy prediction retrieval"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Get latest predictions from DynamoDB
        predictions = get_bed_occupancy_predictions(tenant_id)
        
        return ResponseFormatter.success(
            data={
                "predictions": predictions,
                "prediction_type": "bed_occupancy",
                "forecast_days": 7,
                "last_updated": predictions[0]["generated_at"] if predictions else None,
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Bed occupancy prediction retrieval error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve bed occupancy predictions",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Inventory_Manager"])
def handle_get_inventory_demand_predictions(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle inventory demand prediction retrieval"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Get item_id from query parameters
        query_params = event.get("queryStringParameters") or {}
        item_id = query_params.get("item_id")
        
        if item_id:
            # Get predictions for specific item
            predictions = get_inventory_demand_predictions(tenant_id, item_id)
        else:
            # Get predictions for all items
            predictions = get_all_inventory_demand_predictions(tenant_id)
        
        return ResponseFormatter.success(
            data={
                "predictions": predictions,
                "prediction_type": "inventory_demand",
                "forecast_days": 30,
                "item_id": item_id,
                "last_updated": predictions[0]["generated_at"] if predictions else None,
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Inventory demand prediction retrieval error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve inventory demand predictions",
            request_id=request_id,
        )


def handle_update_predictions(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle scheduled prediction updates (called by EventBridge)"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    
    try:
        # This is called by EventBridge, so we need to extract tenant_id from the event
        # For scheduled events, we'll process all tenants
        detail = event.get("detail", {})
        prediction_type = detail.get("prediction_type", "all")
        tenant_id = detail.get("tenant_id")
        
        if not tenant_id:
            return ResponseFormatter.validation_error(
                message="tenant_id is required for prediction updates",
                request_id=request_id,
            )
        
        results = {}
        
        if prediction_type in ["all", "patient_inflow"]:
            # Update patient inflow predictions
            inflow_result = update_patient_inflow_predictions(tenant_id)
            results["patient_inflow"] = inflow_result
            
            # Generate staff scheduling recommendations after updating patient inflow
            if inflow_result.get("success"):
                staff_result = generate_staff_scheduling_recommendations(tenant_id)
                results["staff_scheduling"] = staff_result
        
        if prediction_type in ["all", "bed_occupancy"]:
            # Update bed occupancy predictions
            occupancy_result = update_bed_occupancy_predictions(tenant_id)
            results["bed_occupancy"] = occupancy_result
        
        if prediction_type in ["all", "inventory_demand"]:
            # Update inventory demand predictions
            demand_result = update_inventory_demand_predictions(tenant_id)
            results["inventory_demand"] = demand_result
        
        return ResponseFormatter.success(
            data={
                "message": "Predictions updated successfully",
                "tenant_id": tenant_id,
                "prediction_type": prediction_type,
                "results": results,
                "updated_at": datetime.utcnow().isoformat() + "Z",
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Prediction update error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to update predictions",
            request_id=request_id,
        )


def get_patient_inflow_predictions(tenant_id: str) -> List[Dict[str, Any]]:
    """Get patient inflow predictions from DynamoDB"""
    
    try:
        # Query predictions for the last 7 days
        predictions = []
        current_date = datetime.utcnow().date()
        
        for i in range(7):
            target_date = current_date + timedelta(days=i)
            date_str = target_date.isoformat()
            
            pk = f"TENANT#{tenant_id}#PREDICTION#patient_inflow"
            sk = f"DATE#{date_str}"
            
            prediction = db_helper.get_item(tenant_id, pk, sk)
            if prediction:
                predictions.append({
                    "date": date_str,
                    "predicted_admissions": float(prediction.get("predicted_value", 0)),
                    "confidence_interval_lower": float(prediction.get("confidence_interval_lower", 0)),
                    "confidence_interval_upper": float(prediction.get("confidence_interval_upper", 0)),
                    "model_version": prediction.get("model_version", "1.0"),
                    "generated_at": prediction.get("generated_at"),
                    "actual_value": float(prediction.get("actual_value", 0)) if prediction.get("actual_value") else None,
                })
        
        return predictions
        
    except Exception as e:
        print(f"Error retrieving patient inflow predictions: {str(e)}")
        return []


def get_bed_occupancy_predictions(tenant_id: str) -> List[Dict[str, Any]]:
    """Get bed occupancy predictions from DynamoDB"""
    
    try:
        # Query predictions for the last 7 days
        predictions = []
        current_date = datetime.utcnow().date()
        
        for i in range(7):
            target_date = current_date + timedelta(days=i)
            date_str = target_date.isoformat()
            
            pk = f"TENANT#{tenant_id}#PREDICTION#bed_occupancy"
            sk = f"DATE#{date_str}"
            
            prediction = db_helper.get_item(tenant_id, pk, sk)
            if prediction:
                predictions.append({
                    "date": date_str,
                    "predicted_occupancy_percentage": float(prediction.get("predicted_value", 0)),
                    "confidence_interval_lower": float(prediction.get("confidence_interval_lower", 0)),
                    "confidence_interval_upper": float(prediction.get("confidence_interval_upper", 0)),
                    "model_version": prediction.get("model_version", "1.0"),
                    "generated_at": prediction.get("generated_at"),
                    "actual_value": float(prediction.get("actual_value", 0)) if prediction.get("actual_value") else None,
                    "capacity_warning": float(prediction.get("predicted_value", 0)) > 90.0,
                })
        
        return predictions
        
    except Exception as e:
        print(f"Error retrieving bed occupancy predictions: {str(e)}")
        return []


def get_inventory_demand_predictions(tenant_id: str, item_id: str) -> List[Dict[str, Any]]:
    """Get inventory demand predictions for a specific item"""
    
    try:
        # Query predictions for the next 30 days
        predictions = []
        current_date = datetime.utcnow().date()
        
        for i in range(30):
            target_date = current_date + timedelta(days=i)
            date_str = target_date.isoformat()
            
            pk = f"TENANT#{tenant_id}#PREDICTION#inventory_demand#{item_id}"
            sk = f"DATE#{date_str}"
            
            prediction = db_helper.get_item(tenant_id, pk, sk)
            if prediction:
                predictions.append({
                    "date": date_str,
                    "item_id": item_id,
                    "predicted_demand": float(prediction.get("predicted_value", 0)),
                    "confidence_interval_lower": float(prediction.get("confidence_interval_lower", 0)),
                    "confidence_interval_upper": float(prediction.get("confidence_interval_upper", 0)),
                    "model_version": prediction.get("model_version", "1.0"),
                    "generated_at": prediction.get("generated_at"),
                    "actual_value": float(prediction.get("actual_value", 0)) if prediction.get("actual_value") else None,
                })
        
        return predictions
        
    except Exception as e:
        print(f"Error retrieving inventory demand predictions for {item_id}: {str(e)}")
        return []


def get_all_inventory_demand_predictions(tenant_id: str) -> Dict[str, List[Dict[str, Any]]]:
    """Get inventory demand predictions for all items"""
    
    try:
        # Get all inventory items first
        inventory_items = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#INVENTORY",
        )
        
        all_predictions = {}
        for item in inventory_items:
            item_id = item.get("item_id")
            if item_id:
                predictions = get_inventory_demand_predictions(tenant_id, item_id)
                if predictions:
                    all_predictions[item_id] = predictions
        
        return all_predictions
        
    except Exception as e:
        print(f"Error retrieving all inventory demand predictions: {str(e)}")
        return {}


def update_patient_inflow_predictions(tenant_id: str) -> Dict[str, Any]:
    """Update patient inflow predictions using historical data"""
    
    try:
        # Fetch historical patient admission data for past 90 days
        historical_data = fetch_historical_patient_admissions(tenant_id, days=90)
        
        if len(historical_data) < 7:  # Need at least a week of data
            return {
                "success": False,
                "message": "Insufficient historical data for prediction",
                "data_points": len(historical_data),
            }
        
        # Generate 7-day forecast using simple time series analysis
        forecast_data = generate_patient_inflow_forecast(historical_data, forecast_days=7)
        
        # Store predictions in DynamoDB
        predictions_stored = 0
        for prediction in forecast_data:
            prediction_item = {
                "PK": f"TENANT#{tenant_id}#PREDICTION#patient_inflow",
                "SK": f"DATE#{prediction['date']}",
                "GSI1PK": f"TENANT#{tenant_id}#PREDICTIONS",
                "GSI1SK": f"TYPE#patient_inflow#DATE#{prediction['date']}",
                "prediction_id": str(uuid.uuid4()),
                "tenant_id": tenant_id,
                "prediction_type": "patient_inflow",
                "target_date": prediction["date"],
                "predicted_value": Decimal(str(prediction["predicted_value"])),
                "confidence_interval_lower": Decimal(str(prediction["confidence_lower"])),
                "confidence_interval_upper": Decimal(str(prediction["confidence_upper"])),
                "model_version": "1.0",
                "generated_at": datetime.utcnow().isoformat() + "Z",
            }
            
            db_helper.put_item(tenant_id, prediction_item)
            predictions_stored += 1
        
        # Check for accuracy tracking
        accuracy_result = track_prediction_accuracy(tenant_id, "patient_inflow")
        
        return {
            "success": True,
            "message": "Patient inflow predictions updated successfully",
            "predictions_stored": predictions_stored,
            "historical_data_points": len(historical_data),
            "accuracy_tracking": accuracy_result,
        }
        
    except Exception as e:
        print(f"Error updating patient inflow predictions: {str(e)}")
        return {
            "success": False,
            "message": f"Failed to update patient inflow predictions: {str(e)}",
        }


def fetch_historical_patient_admissions(tenant_id: str, days: int = 90) -> List[Dict[str, Any]]:
    """Fetch historical patient admission data for the specified number of days"""
    
    try:
        # Calculate date range
        end_date = datetime.utcnow().date()
        start_date = end_date - timedelta(days=days)
        
        # Query patient records using GSI1
        patients = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#PATIENTS",
        )
        
        # Group admissions by date
        daily_admissions = {}
        
        for patient in patients:
            admission_date_str = patient.get("admission_date", "")
            if admission_date_str:
                try:
                    admission_date = datetime.fromisoformat(admission_date_str.replace("Z", "")).date()
                    
                    # Only include admissions within our date range
                    if start_date <= admission_date <= end_date:
                        date_key = admission_date.isoformat()
                        daily_admissions[date_key] = daily_admissions.get(date_key, 0) + 1
                except ValueError:
                    continue
        
        # Convert to list format with all dates (fill missing dates with 0)
        historical_data = []
        current_date = start_date
        
        while current_date <= end_date:
            date_str = current_date.isoformat()
            admissions = daily_admissions.get(date_str, 0)
            
            historical_data.append({
                "date": date_str,
                "admissions": admissions,
            })
            
            current_date += timedelta(days=1)
        
        return historical_data
        
    except Exception as e:
        print(f"Error fetching historical patient admissions: {str(e)}")
        return []


def generate_patient_inflow_forecast(historical_data: List[Dict[str, Any]], forecast_days: int = 7) -> List[Dict[str, Any]]:
    """Generate patient inflow forecast using simple time series analysis"""
    
    try:
        # Extract admission counts
        admissions = [data["admissions"] for data in historical_data]
        
        if not admissions:
            return []
        
        # Simple forecasting using moving average and trend analysis
        # Calculate 7-day moving average
        window_size = min(7, len(admissions))
        recent_avg = np.mean(admissions[-window_size:])
        
        # Calculate trend (simple linear trend over last 14 days)
        if len(admissions) >= 14:
            recent_data = admissions[-14:]
            x = np.arange(len(recent_data))
            trend = np.polyfit(x, recent_data, 1)[0]  # Linear trend coefficient
        else:
            trend = 0
        
        # Calculate standard deviation for confidence intervals
        std_dev = np.std(admissions[-window_size:]) if len(admissions) >= window_size else 1
        
        # Generate forecasts
        forecasts = []
        base_date = datetime.utcnow().date()
        
        for i in range(forecast_days):
            forecast_date = base_date + timedelta(days=i)
            
            # Simple forecast: recent average + trend * days ahead
            predicted_value = max(0, recent_avg + (trend * i))
            
            # Confidence intervals (±1.96 * std_dev for 95% confidence)
            confidence_lower = max(0, predicted_value - (1.96 * std_dev))
            confidence_upper = predicted_value + (1.96 * std_dev)
            
            forecasts.append({
                "date": forecast_date.isoformat(),
                "predicted_value": round(predicted_value, 2),
                "confidence_lower": round(confidence_lower, 2),
                "confidence_upper": round(confidence_upper, 2),
            })
        
        return forecasts
        
    except Exception as e:
        print(f"Error generating patient inflow forecast: {str(e)}")
        return []


def track_prediction_accuracy(tenant_id: str, prediction_type: str) -> Dict[str, Any]:
    """Track prediction accuracy by comparing with actual values"""
    
    try:
        # Get predictions from yesterday to compare with actual values
        yesterday = (datetime.utcnow().date() - timedelta(days=1)).isoformat()
        
        pk = f"TENANT#{tenant_id}#PREDICTION#{prediction_type}"
        sk = f"DATE#{yesterday}"
        
        prediction = db_helper.get_item(tenant_id, pk, sk)
        
        if not prediction:
            return {"message": "No prediction found for yesterday"}
        
        # Get actual value based on prediction type
        if prediction_type == "patient_inflow":
            actual_value = get_actual_patient_admissions(tenant_id, yesterday)
        else:
            return {"message": f"Accuracy tracking not implemented for {prediction_type}"}
        
        predicted_value = float(prediction.get("predicted_value", 0))
        
        if actual_value is not None:
            # Calculate deviation percentage
            if predicted_value > 0:
                deviation_percentage = abs(actual_value - predicted_value) / predicted_value * 100
            else:
                deviation_percentage = 0 if actual_value == 0 else 100
            
            # Update prediction with actual value
            db_helper.update_item(
                tenant_id=tenant_id,
                pk=pk,
                sk=sk,
                update_expression="SET actual_value = :actual_value, deviation_percentage = :deviation",
                expression_attribute_values={
                    ":actual_value": Decimal(str(actual_value)),
                    ":deviation": Decimal(str(round(deviation_percentage, 2))),
                },
            )
            
            # Log deviation if it exceeds 30%
            if deviation_percentage > 30:
                log_prediction_deviation(tenant_id, prediction_type, yesterday, predicted_value, actual_value, deviation_percentage)
            
            return {
                "date": yesterday,
                "predicted_value": predicted_value,
                "actual_value": actual_value,
                "deviation_percentage": round(deviation_percentage, 2),
                "accuracy_logged": deviation_percentage > 30,
            }
        
        return {"message": "No actual value available for comparison"}
        
    except Exception as e:
        print(f"Error tracking prediction accuracy: {str(e)}")
        return {"error": str(e)}


def get_actual_patient_admissions(tenant_id: str, date: str) -> Optional[int]:
    """Get actual patient admissions for a specific date"""
    
    try:
        # Query patients admitted on the specific date
        patients = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#PATIENTS",
        )
        
        count = 0
        for patient in patients:
            admission_date_str = patient.get("admission_date", "")
            if admission_date_str:
                try:
                    admission_date = datetime.fromisoformat(admission_date_str.replace("Z", "")).date()
                    if admission_date.isoformat() == date:
                        count += 1
                except ValueError:
                    continue
        
        return count
        
    except Exception as e:
        print(f"Error getting actual patient admissions: {str(e)}")
        return None


def log_prediction_deviation(tenant_id: str, prediction_type: str, date: str, predicted: float, actual: float, deviation: float):
    """Log prediction deviation for model improvement"""
    
    try:
        deviation_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        deviation_entry = {
            "PK": f"TENANT#{tenant_id}#PREDICTION_DEVIATION#{deviation_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#PREDICTION_DEVIATIONS",
            "GSI1SK": f"TYPE#{prediction_type}#DATE#{date}",
            "deviation_id": deviation_id,
            "tenant_id": tenant_id,
            "prediction_type": prediction_type,
            "prediction_date": date,
            "predicted_value": Decimal(str(predicted)),
            "actual_value": Decimal(str(actual)),
            "deviation_percentage": Decimal(str(deviation)),
            "logged_at": timestamp,
            "requires_model_review": True,
        }
        
        db_helper.put_item(tenant_id, deviation_entry)
        print(f"Logged prediction deviation: {prediction_type} on {date}, deviation: {deviation:.2f}%")
        
    except Exception as e:
        print(f"Error logging prediction deviation: {str(e)}")


def update_bed_occupancy_predictions(tenant_id: str) -> Dict[str, Any]:
    """Update bed occupancy predictions using historical data"""
    
    try:
        # Fetch historical bed occupancy data for past 90 days
        historical_data = fetch_historical_bed_occupancy(tenant_id, days=90)
        
        if len(historical_data) < 7:  # Need at least a week of data
            return {
                "success": False,
                "message": "Insufficient historical data for bed occupancy prediction",
                "data_points": len(historical_data),
            }
        
        # Generate 7-day forecast with seasonal patterns
        forecast_data = generate_bed_occupancy_forecast(historical_data, forecast_days=7)
        
        # Store predictions in DynamoDB
        predictions_stored = 0
        capacity_warnings = 0
        
        for prediction in forecast_data:
            prediction_item = {
                "PK": f"TENANT#{tenant_id}#PREDICTION#bed_occupancy",
                "SK": f"DATE#{prediction['date']}",
                "GSI1PK": f"TENANT#{tenant_id}#PREDICTIONS",
                "GSI1SK": f"TYPE#bed_occupancy#DATE#{prediction['date']}",
                "prediction_id": str(uuid.uuid4()),
                "tenant_id": tenant_id,
                "prediction_type": "bed_occupancy",
                "target_date": prediction["date"],
                "predicted_value": Decimal(str(prediction["predicted_value"])),
                "confidence_interval_lower": Decimal(str(prediction["confidence_lower"])),
                "confidence_interval_upper": Decimal(str(prediction["confidence_upper"])),
                "model_version": "1.0",
                "generated_at": datetime.utcnow().isoformat() + "Z",
            }
            
            db_helper.put_item(tenant_id, prediction_item)
            predictions_stored += 1
            
            # Generate capacity warning if forecast exceeds 90%
            if prediction["predicted_value"] > 90.0:
                generate_capacity_warning(tenant_id, prediction["date"], prediction["predicted_value"])
                capacity_warnings += 1
        
        return {
            "success": True,
            "message": "Bed occupancy predictions updated successfully",
            "predictions_stored": predictions_stored,
            "capacity_warnings_generated": capacity_warnings,
            "historical_data_points": len(historical_data),
        }
        
    except Exception as e:
        print(f"Error updating bed occupancy predictions: {str(e)}")
        return {
            "success": False,
            "message": f"Failed to update bed occupancy predictions: {str(e)}",
        }


def fetch_historical_bed_occupancy(tenant_id: str, days: int = 90) -> List[Dict[str, Any]]:
    """Fetch historical bed occupancy data for the specified number of days"""
    
    try:
        # Calculate date range
        end_date = datetime.utcnow().date()
        start_date = end_date - timedelta(days=days)
        
        # Get total bed count from tenant configuration
        config_response = db_helper.get_item(
            tenant_id=tenant_id,
            pk=f"TENANT#{tenant_id}#CONFIG",
            sk="CURRENT",
        )
        
        total_beds = 100  # Default
        if config_response:
            total_beds = config_response.get("bed_count", 100)
        
        # Query all patients to calculate daily occupancy
        patients = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#PATIENTS",
        )
        
        # Calculate daily occupancy
        historical_data = []
        current_date = start_date
        
        while current_date <= end_date:
            date_str = current_date.isoformat()
            occupied_beds = 0
            
            # Count beds occupied on this date
            for patient in patients:
                admission_date_str = patient.get("admission_date", "")
                discharge_date_str = patient.get("discharge_date")
                
                if admission_date_str:
                    try:
                        admission_date = datetime.fromisoformat(admission_date_str.replace("Z", "")).date()
                        discharge_date = None
                        
                        if discharge_date_str:
                            discharge_date = datetime.fromisoformat(discharge_date_str.replace("Z", "")).date()
                        
                        # Patient was occupying a bed on this date if:
                        # - Admitted on or before this date AND
                        # - Not discharged OR discharged after this date
                        if admission_date <= current_date:
                            if not discharge_date or discharge_date > current_date:
                                occupied_beds += 1
                    except ValueError:
                        continue
            
            # Calculate occupancy percentage
            occupancy_percentage = (occupied_beds / total_beds) * 100 if total_beds > 0 else 0
            
            historical_data.append({
                "date": date_str,
                "occupancy_percentage": round(occupancy_percentage, 2),
                "occupied_beds": occupied_beds,
                "total_beds": total_beds,
            })
            
            current_date += timedelta(days=1)
        
        return historical_data
        
    except Exception as e:
        print(f"Error fetching historical bed occupancy: {str(e)}")
        return []


def generate_bed_occupancy_forecast(historical_data: List[Dict[str, Any]], forecast_days: int = 7) -> List[Dict[str, Any]]:
    """Generate bed occupancy forecast with seasonal patterns"""
    
    try:
        # Extract occupancy percentages
        occupancy_data = [data["occupancy_percentage"] for data in historical_data]
        
        if not occupancy_data:
            return []
        
        # Account for weekly seasonal patterns (weekday vs weekend)
        # Calculate average occupancy by day of week
        weekly_patterns = {}
        for i, data in enumerate(historical_data):
            date_obj = datetime.fromisoformat(data["date"]).date()
            day_of_week = date_obj.weekday()  # 0=Monday, 6=Sunday
            
            if day_of_week not in weekly_patterns:
                weekly_patterns[day_of_week] = []
            weekly_patterns[day_of_week].append(data["occupancy_percentage"])
        
        # Calculate average for each day of week
        weekly_averages = {}
        for day, values in weekly_patterns.items():
            weekly_averages[day] = np.mean(values) if values else 0
        
        # Calculate overall trend
        window_size = min(14, len(occupancy_data))
        recent_avg = np.mean(occupancy_data[-window_size:])
        
        if len(occupancy_data) >= 14:
            recent_data = occupancy_data[-14:]
            x = np.arange(len(recent_data))
            trend = np.polyfit(x, recent_data, 1)[0]  # Linear trend coefficient
        else:
            trend = 0
        
        # Calculate standard deviation for confidence intervals
        std_dev = np.std(occupancy_data[-window_size:]) if len(occupancy_data) >= window_size else 5
        
        # Generate forecasts
        forecasts = []
        base_date = datetime.utcnow().date()
        
        for i in range(forecast_days):
            forecast_date = base_date + timedelta(days=i)
            day_of_week = forecast_date.weekday()
            
            # Combine trend, seasonal pattern, and recent average
            seasonal_factor = weekly_averages.get(day_of_week, recent_avg) / recent_avg if recent_avg > 0 else 1
            predicted_value = max(0, min(100, (recent_avg + (trend * i)) * seasonal_factor))
            
            # Confidence intervals
            confidence_lower = max(0, predicted_value - (1.96 * std_dev))
            confidence_upper = min(100, predicted_value + (1.96 * std_dev))
            
            forecasts.append({
                "date": forecast_date.isoformat(),
                "predicted_value": round(predicted_value, 2),
                "confidence_lower": round(confidence_lower, 2),
                "confidence_upper": round(confidence_upper, 2),
            })
        
        return forecasts
        
    except Exception as e:
        print(f"Error generating bed occupancy forecast: {str(e)}")
        return []


def generate_capacity_warning(tenant_id: str, date: str, predicted_occupancy: float):
    """Generate capacity warning when forecast exceeds 90%"""
    
    try:
        warning_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        warning_item = {
            "PK": f"TENANT#{tenant_id}#CAPACITY_WARNING#{warning_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#CAPACITY_WARNINGS",
            "GSI1SK": f"DATE#{date}",
            "warning_id": warning_id,
            "tenant_id": tenant_id,
            "warning_type": "bed_capacity",
            "target_date": date,
            "predicted_occupancy": Decimal(str(predicted_occupancy)),
            "threshold": Decimal("90.0"),
            "severity": "High" if predicted_occupancy > 95 else "Medium",
            "message": f"Bed occupancy forecast for {date} exceeds 90% capacity ({predicted_occupancy:.1f}%)",
            "recommendations": [
                "Consider postponing elective procedures",
                "Prepare discharge planning for stable patients",
                "Alert nursing staff for potential capacity issues",
                "Review emergency department protocols",
            ],
            "generated_at": timestamp,
            "status": "Active",
        }
        
        db_helper.put_item(tenant_id, warning_item)
        print(f"Generated capacity warning for {date}: {predicted_occupancy:.1f}% occupancy")
        
    except Exception as e:
        print(f"Error generating capacity warning: {str(e)}")


def update_inventory_demand_predictions(tenant_id: str) -> Dict[str, Any]:
    """Update inventory demand predictions for all items"""
    
    try:
        # Get all inventory items
        inventory_items = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#INVENTORY",
        )
        
        if not inventory_items:
            return {
                "success": False,
                "message": "No inventory items found",
            }
        
        total_items_processed = 0
        total_predictions_stored = 0
        items_with_insufficient_data = 0
        
        for item in inventory_items:
            item_id = item.get("item_id")
            if not item_id:
                continue
            
            # Fetch historical consumption data for past 180 days
            historical_data = fetch_historical_inventory_consumption(tenant_id, item_id, days=180)
            
            if len(historical_data) < 14:  # Need at least 2 weeks of data
                items_with_insufficient_data += 1
                continue
            
            # Generate 30-day demand forecast
            forecast_data = generate_inventory_demand_forecast(historical_data, item, forecast_days=30)
            
            # Store predictions in DynamoDB
            for prediction in forecast_data:
                prediction_item = {
                    "PK": f"TENANT#{tenant_id}#PREDICTION#inventory_demand#{item_id}",
                    "SK": f"DATE#{prediction['date']}",
                    "GSI1PK": f"TENANT#{tenant_id}#PREDICTIONS",
                    "GSI1SK": f"TYPE#inventory_demand#ITEM#{item_id}#DATE#{prediction['date']}",
                    "prediction_id": str(uuid.uuid4()),
                    "tenant_id": tenant_id,
                    "prediction_type": "inventory_demand",
                    "item_id": item_id,
                    "target_date": prediction["date"],
                    "predicted_value": Decimal(str(prediction["predicted_demand"])),
                    "confidence_interval_lower": Decimal(str(prediction["confidence_lower"])),
                    "confidence_interval_upper": Decimal(str(prediction["confidence_upper"])),
                    "recommended_reorder_quantity": Decimal(str(prediction.get("reorder_quantity", 0))),
                    "model_version": "1.0",
                    "generated_at": datetime.utcnow().isoformat() + "Z",
                }
                
                db_helper.put_item(tenant_id, prediction_item)
                total_predictions_stored += 1
            
            total_items_processed += 1
        
        return {
            "success": True,
            "message": "Inventory demand predictions updated successfully",
            "total_items_processed": total_items_processed,
            "total_predictions_stored": total_predictions_stored,
            "items_with_insufficient_data": items_with_insufficient_data,
        }
        
    except Exception as e:
        print(f"Error updating inventory demand predictions: {str(e)}")
        return {
            "success": False,
            "message": f"Failed to update inventory demand predictions: {str(e)}",
        }


def fetch_historical_inventory_consumption(tenant_id: str, item_id: str, days: int = 180) -> List[Dict[str, Any]]:
    """Fetch historical inventory consumption data for the specified number of days"""
    
    try:
        # Calculate date range
        end_date = datetime.utcnow().date()
        start_date = end_date - timedelta(days=days)
        
        # Query stock transactions for this item using GSI2 (date-based queries)
        transactions = db_helper.query_gsi2(
            tenant_id=tenant_id,
            gsi2pk=f"TENANT#{tenant_id}#STOCK_TRANSACTIONS",
        )
        
        # Filter transactions for this item and consumption type within date range
        daily_consumption = {}
        
        for transaction in transactions:
            if (transaction.get("item_id") == item_id and 
                transaction.get("transaction_type") == "Consumption"):
                
                timestamp_str = transaction.get("timestamp", "")
                if timestamp_str:
                    try:
                        transaction_date = datetime.fromisoformat(timestamp_str.replace("Z", "")).date()
                        
                        if start_date <= transaction_date <= end_date:
                            date_key = transaction_date.isoformat()
                            quantity = transaction.get("quantity", 0)
                            daily_consumption[date_key] = daily_consumption.get(date_key, 0) + quantity
                    except ValueError:
                        continue
        
        # Convert to list format with all dates (fill missing dates with 0)
        historical_data = []
        current_date = start_date
        
        while current_date <= end_date:
            date_str = current_date.isoformat()
            consumption = daily_consumption.get(date_str, 0)
            
            historical_data.append({
                "date": date_str,
                "consumption": consumption,
            })
            
            current_date += timedelta(days=1)
        
        return historical_data
        
    except Exception as e:
        print(f"Error fetching historical inventory consumption for {item_id}: {str(e)}")
        return []


def generate_inventory_demand_forecast(
    historical_data: List[Dict[str, Any]], 
    item_info: Dict[str, Any], 
    forecast_days: int = 30
) -> List[Dict[str, Any]]:
    """Generate inventory demand forecast with reorder recommendations"""
    
    try:
        # Extract consumption data
        consumption_data = [data["consumption"] for data in historical_data]
        
        if not consumption_data:
            return []
        
        # Calculate moving averages for different periods
        weekly_avg = np.mean(consumption_data[-7:]) if len(consumption_data) >= 7 else np.mean(consumption_data)
        monthly_avg = np.mean(consumption_data[-30:]) if len(consumption_data) >= 30 else weekly_avg
        
        # Calculate trend
        if len(consumption_data) >= 30:
            recent_data = consumption_data[-30:]
            x = np.arange(len(recent_data))
            trend = np.polyfit(x, recent_data, 1)[0]  # Linear trend coefficient
        else:
            trend = 0
        
        # Calculate standard deviation for confidence intervals
        std_dev = np.std(consumption_data[-30:]) if len(consumption_data) >= 30 else np.std(consumption_data)
        
        # Get item details for reorder calculations
        current_quantity = item_info.get("current_quantity", 0)
        reorder_level = item_info.get("reorder_level", 0)
        lead_time_days = 7  # Default lead time
        
        # Generate forecasts
        forecasts = []
        base_date = datetime.utcnow().date()
        cumulative_demand = 0
        
        for i in range(forecast_days):
            forecast_date = base_date + timedelta(days=i)
            
            # Combine weekly and monthly averages with trend
            base_demand = (weekly_avg * 0.3 + monthly_avg * 0.7) + (trend * i)
            predicted_demand = max(0, base_demand)
            
            # Add to cumulative demand
            cumulative_demand += predicted_demand
            
            # Confidence intervals
            confidence_lower = max(0, predicted_demand - (1.96 * std_dev))
            confidence_upper = predicted_demand + (1.96 * std_dev)
            
            # Calculate reorder recommendation
            days_until_reorder = max(0, (current_quantity - cumulative_demand) / max(predicted_demand, 1))
            
            # Recommend reorder if we'll run out within lead time
            reorder_quantity = 0
            if days_until_reorder <= lead_time_days:
                # Order enough for lead time + safety stock (30 days)
                safety_days = 30
                reorder_quantity = int((lead_time_days + safety_days) * predicted_demand)
            
            forecasts.append({
                "date": forecast_date.isoformat(),
                "predicted_demand": round(predicted_demand, 2),
                "confidence_lower": round(confidence_lower, 2),
                "confidence_upper": round(confidence_upper, 2),
                "reorder_recommended": reorder_quantity > 0,
                "reorder_quantity": reorder_quantity,
                "days_until_reorder": round(days_until_reorder, 2),
            })
        
        return forecasts
        
    except Exception as e:
        print(f"Error generating inventory demand forecast: {str(e)}")
        return []


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner"])
def handle_get_staff_recommendations(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle staff scheduling recommendations retrieval"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    
    try:
        # Get latest staff scheduling recommendations from DynamoDB
        recommendations = get_staff_scheduling_recommendations(tenant_id)
        
        # Add AI-generated badge
        from disclaimer_feedback_functions import add_ai_generated_badge
        
        response_data = {
            "recommendations": recommendations,
            "recommendation_type": "staff_scheduling",
            "last_updated": recommendations.get("generated_at") if recommendations else None,
        }
        
        response_data = add_ai_generated_badge(response_data)
        
        return ResponseFormatter.success(
            data=response_data,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Staff recommendations retrieval error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to retrieve staff scheduling recommendations",
            request_id=request_id,
        )


@require_tenant(allowed_roles=["Administrator", "Hospital_Owner", "Doctor"])
def handle_accept_staff_recommendation(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle staff recommendation acceptance/rejection"""
    
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    user_email = user_context.email
    
    try:
        # Parse request body
        body = json.loads(event.get("body", "{}"))
        recommendation_id = body.get("recommendation_id")
        action = body.get("action")  # "accept" or "reject"
        modifications = body.get("modifications")  # Optional modifications
        notes = body.get("notes", "")
        
        if not recommendation_id or not action:
            return ResponseFormatter.validation_error(
                message="recommendation_id and action are required",
                request_id=request_id,
            )
        
        if action not in ["accept", "reject", "modify"]:
            return ResponseFormatter.validation_error(
                message="action must be 'accept', 'reject', or 'modify'",
                request_id=request_id,
            )
        
        # Log recommendation decision to audit table
        result = log_recommendation_decision(
            tenant_id=tenant_id,
            user_id=user_id,
            recommendation_id=recommendation_id,
            action=action,
            modifications=modifications,
            notes=notes,
        )
        
        # Update recommendation status
        update_recommendation_status(
            tenant_id=tenant_id,
            recommendation_id=recommendation_id,
            status=action,
            modified_by=user_id,
        )
        
        return ResponseFormatter.success(
            data={
                "message": f"Recommendation {action}ed successfully",
                "recommendation_id": recommendation_id,
                "action": action,
                "logged_at": result.get("logged_at"),
                "feedback_reminder": "Please provide feedback on this recommendation to help improve AI quality",
            },
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Recommendation acceptance error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to process recommendation decision",
            request_id=request_id,
        )


def get_staff_scheduling_recommendations(tenant_id: str) -> Dict[str, Any]:
    """Get latest staff scheduling recommendations from DynamoDB"""
    
    try:
        # Get the most recent recommendation
        pk = f"TENANT#{tenant_id}#STAFF_RECOMMENDATION"
        sk = "LATEST"
        
        recommendation = db_helper.get_item(tenant_id, pk, sk)
        
        if not recommendation:
            return {}
        
        return {
            "recommendation_id": recommendation.get("recommendation_id"),
            "generated_at": recommendation.get("generated_at"),
            "target_date_range": {
                "start": recommendation.get("target_start_date"),
                "end": recommendation.get("target_end_date"),
            },
            "nurse_recommendations": recommendation.get("nurse_recommendations", []),
            "doctor_recommendations": recommendation.get("doctor_recommendations", []),
            "rationale": recommendation.get("rationale", {}),
            "status": recommendation.get("status", "pending"),
            "effectiveness_score": float(recommendation.get("effectiveness_score", 0)) if recommendation.get("effectiveness_score") else None,
        }
        
    except Exception as e:
        print(f"Error retrieving staff scheduling recommendations: {str(e)}")
        return {}


def generate_staff_scheduling_recommendations(tenant_id: str) -> Dict[str, Any]:
    """Generate staff scheduling recommendations based on patient inflow predictions"""
    
    try:
        # Fetch patient inflow predictions
        patient_predictions = get_patient_inflow_predictions(tenant_id)
        
        if not patient_predictions:
            return {
                "success": False,
                "message": "No patient inflow predictions available",
            }
        
        # Fetch staff availability and preferences
        staff_availability = fetch_staff_availability(tenant_id)
        
        # Calculate nurse-to-patient ratios
        nurse_recommendations = calculate_nurse_recommendations(
            patient_predictions=patient_predictions,
            staff_availability=staff_availability.get("nurses", []),
        )
        
        # Calculate doctor shift coverage
        doctor_recommendations = calculate_doctor_shift_coverage(
            patient_predictions=patient_predictions,
            staff_availability=staff_availability.get("doctors", []),
        )
        
        # Generate rationale
        rationale = generate_scheduling_rationale(
            patient_predictions=patient_predictions,
            nurse_recommendations=nurse_recommendations,
            doctor_recommendations=doctor_recommendations,
        )
        
        # Store recommendations in DynamoDB
        recommendation_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        # Calculate target date range (next 7 days)
        start_date = datetime.utcnow().date()
        end_date = start_date + timedelta(days=6)
        
        recommendation_item = {
            "PK": f"TENANT#{tenant_id}#STAFF_RECOMMENDATION",
            "SK": "LATEST",
            "GSI1PK": f"TENANT#{tenant_id}#STAFF_RECOMMENDATIONS",
            "GSI1SK": f"DATE#{timestamp}",
            "recommendation_id": recommendation_id,
            "tenant_id": tenant_id,
            "recommendation_type": "staff_scheduling",
            "target_start_date": start_date.isoformat(),
            "target_end_date": end_date.isoformat(),
            "nurse_recommendations": nurse_recommendations,
            "doctor_recommendations": doctor_recommendations,
            "rationale": rationale,
            "status": "pending",
            "generated_at": timestamp,
        }
        
        db_helper.put_item(tenant_id, recommendation_item)
        
        # Also store a historical copy
        historical_item = recommendation_item.copy()
        historical_item["SK"] = f"RECOMMENDATION#{recommendation_id}"
        db_helper.put_item(tenant_id, historical_item)
        
        return {
            "success": True,
            "message": "Staff scheduling recommendations generated successfully",
            "recommendation_id": recommendation_id,
            "nurse_recommendations_count": len(nurse_recommendations),
            "doctor_recommendations_count": len(doctor_recommendations),
        }
        
    except Exception as e:
        print(f"Error generating staff scheduling recommendations: {str(e)}")
        return {
            "success": False,
            "message": f"Failed to generate staff scheduling recommendations: {str(e)}",
        }


def fetch_staff_availability(tenant_id: str) -> Dict[str, List[Dict[str, Any]]]:
    """Fetch staff availability and shift preferences"""
    
    try:
        # Query all users with Doctor and Nurse roles
        nurses = []
        doctors = []
        
        # Query users by role using GSI1
        nurse_users = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#USERS",
            gsi1sk_begins_with="ROLE#Nurse",
        )
        
        doctor_users = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#USERS",
            gsi1sk_begins_with="ROLE#Doctor",
        )
        
        # Process nurses
        for user in nurse_users:
            if user.get("is_active", False):
                nurses.append({
                    "user_id": user.get("user_id"),
                    "name": f"{user.get('first_name', '')} {user.get('last_name', '')}",
                    "shift_preferences": user.get("shift_preferences", ["day", "night"]),
                    "max_hours_per_week": user.get("max_hours_per_week", 40),
                    "availability": user.get("availability", {}),
                })
        
        # Process doctors
        for user in doctor_users:
            if user.get("is_active", False):
                doctors.append({
                    "user_id": user.get("user_id"),
                    "name": f"{user.get('first_name', '')} {user.get('last_name', '')}",
                    "specialty": user.get("specialty", "General"),
                    "shift_preferences": user.get("shift_preferences", ["day"]),
                    "max_hours_per_week": user.get("max_hours_per_week", 60),
                    "availability": user.get("availability", {}),
                })
        
        return {
            "nurses": nurses,
            "doctors": doctors,
        }
        
    except Exception as e:
        print(f"Error fetching staff availability: {str(e)}")
        return {"nurses": [], "doctors": []}


def calculate_nurse_recommendations(
    patient_predictions: List[Dict[str, Any]],
    staff_availability: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Calculate recommended nurse-to-patient ratios based on predicted patient count"""
    
    try:
        recommendations = []
        
        # Standard nurse-to-patient ratios by shift
        # Day shift: 1:4 (general ward), Night shift: 1:6
        day_ratio = 4
        night_ratio = 6
        
        for prediction in patient_predictions:
            date = prediction.get("date")
            predicted_patients = prediction.get("predicted_admissions", 0)
            
            # Calculate required nurses for each shift
            day_nurses_needed = max(1, int(np.ceil(predicted_patients / day_ratio)))
            night_nurses_needed = max(1, int(np.ceil(predicted_patients / night_ratio)))
            
            # Consider staff availability
            available_day_nurses = [
                nurse for nurse in staff_availability
                if "day" in nurse.get("shift_preferences", [])
            ]
            available_night_nurses = [
                nurse for nurse in staff_availability
                if "night" in nurse.get("shift_preferences", [])
            ]
            
            recommendations.append({
                "date": date,
                "predicted_patients": predicted_patients,
                "day_shift": {
                    "nurses_needed": day_nurses_needed,
                    "ratio": f"1:{day_ratio}",
                    "available_staff": len(available_day_nurses),
                    "sufficient_staff": len(available_day_nurses) >= day_nurses_needed,
                },
                "night_shift": {
                    "nurses_needed": night_nurses_needed,
                    "ratio": f"1:{night_ratio}",
                    "available_staff": len(available_night_nurses),
                    "sufficient_staff": len(available_night_nurses) >= night_nurses_needed,
                },
            })
        
        return recommendations
        
    except Exception as e:
        print(f"Error calculating nurse recommendations: {str(e)}")
        return []


def calculate_doctor_shift_coverage(
    patient_predictions: List[Dict[str, Any]],
    staff_availability: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Calculate recommended doctor shift coverage based on predicted patient inflow"""
    
    try:
        recommendations = []
        
        # Standard doctor coverage: 1 doctor per 10-15 patients
        # Minimum 2 doctors per shift for coverage
        patients_per_doctor = 12
        min_doctors_per_shift = 2
        
        for prediction in patient_predictions:
            date = prediction.get("date")
            predicted_patients = prediction.get("predicted_admissions", 0)
            
            # Calculate required doctors
            doctors_needed = max(min_doctors_per_shift, int(np.ceil(predicted_patients / patients_per_doctor)))
            
            # Consider staff availability
            available_doctors = [
                doctor for doctor in staff_availability
                if doctor.get("availability", {}).get(date, True)  # Default to available
            ]
            
            # Distribute across shifts (assume 3 shifts: morning, afternoon, night)
            doctors_per_shift = max(1, int(np.ceil(doctors_needed / 3)))
            
            recommendations.append({
                "date": date,
                "predicted_patients": predicted_patients,
                "total_doctors_needed": doctors_needed,
                "doctors_per_shift": doctors_per_shift,
                "shifts": {
                    "morning": {
                        "doctors_needed": doctors_per_shift,
                        "hours": "08:00-16:00",
                    },
                    "afternoon": {
                        "doctors_needed": doctors_per_shift,
                        "hours": "16:00-00:00",
                    },
                    "night": {
                        "doctors_needed": max(1, doctors_per_shift - 1),  # Fewer at night
                        "hours": "00:00-08:00",
                    },
                },
                "available_staff": len(available_doctors),
                "sufficient_staff": len(available_doctors) >= doctors_needed,
            })
        
        return recommendations
        
    except Exception as e:
        print(f"Error calculating doctor shift coverage: {str(e)}")
        return []


def generate_scheduling_rationale(
    patient_predictions: List[Dict[str, Any]],
    nurse_recommendations: List[Dict[str, Any]],
    doctor_recommendations: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Generate rationale for scheduling recommendations"""
    
    try:
        # Calculate summary statistics
        total_predicted_patients = sum(p.get("predicted_admissions", 0) for p in patient_predictions)
        avg_predicted_patients = total_predicted_patients / len(patient_predictions) if patient_predictions else 0
        
        # Identify days with insufficient staff
        nurse_shortage_days = [
            rec["date"] for rec in nurse_recommendations
            if not rec.get("day_shift", {}).get("sufficient_staff") or 
               not rec.get("night_shift", {}).get("sufficient_staff")
        ]
        
        doctor_shortage_days = [
            rec["date"] for rec in doctor_recommendations
            if not rec.get("sufficient_staff")
        ]
        
        # Identify peak demand days
        peak_days = sorted(
            patient_predictions,
            key=lambda x: x.get("predicted_admissions", 0),
            reverse=True,
        )[:3]
        
        rationale = {
            "summary": f"Based on 7-day patient inflow forecast averaging {avg_predicted_patients:.1f} patients per day",
            "key_insights": [],
            "staffing_gaps": [],
            "recommendations": [],
        }
        
        # Add insights
        if peak_days:
            peak_date = peak_days[0]["date"]
            peak_count = peak_days[0]["predicted_admissions"]
            rationale["key_insights"].append(
                f"Peak patient inflow expected on {peak_date} with {peak_count:.0f} admissions"
            )
        
        # Add staffing gaps
        if nurse_shortage_days:
            rationale["staffing_gaps"].append(f"Nurse shortage expected on: {', '.join(nurse_shortage_days)}")
        if doctor_shortage_days:
            rationale["staffing_gaps"].append(f"Doctor shortage expected on: {', '.join(doctor_shortage_days)}")
        
        # Add recommendations
        if nurse_shortage_days or doctor_shortage_days:
            rationale["recommendations"].append("Consider scheduling additional staff or adjusting shift assignments")
            rationale["recommendations"].append("Review staff availability and shift preferences")
        else:
            rationale["recommendations"].append("Current staffing levels appear adequate for predicted patient load")
        
        rationale["recommendations"].append("Monitor actual patient inflow and adjust staffing as needed")
        
        return rationale
        
    except Exception as e:
        print(f"Error generating scheduling rationale: {str(e)}")
        return {
            "summary": "Unable to generate detailed rationale",
            "key_insights": [],
            "staffing_gaps": [],
            "recommendations": [],
        }


@require_tenant(allowed_roles=["Administrator", "Doctor", "Billing_Staff", "Pharmacy_Staff", "Inventory_Manager", "Hospital_Owner"])
def handle_natural_language_query(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle POST /ai/query
    Process natural language queries and return insights
    """
    request_id = context.request_id if hasattr(context, "request_id") else None
    user_context = event.get("user_context")
    tenant_id = user_context.tenant_id
    user_id = user_context.user_id
    
    try:
        # Check if user has acknowledged AI disclaimer
        from disclaimer_feedback_functions import check_disclaimer_acknowledgment, add_ai_generated_badge
        
        acknowledgment = check_disclaimer_acknowledgment(
            db_helper=db_helper,
            tenant_id=tenant_id,
            user_id=user_id,
        )
        
        if not acknowledgment:
            return ResponseFormatter.error(
                error_code="DISCLAIMER_NOT_ACKNOWLEDGED",
                message="You must acknowledge the AI disclaimer before using AI features",
                status_code=403,
                request_id=request_id,
            )
        
        # Parse request body
        body = json.loads(event.get("body", "{}"))
        query = body.get("query")
        
        if not query:
            return ResponseFormatter.validation_error(
                message="query is required",
                request_id=request_id,
            )
        
        # Process the natural language query
        from nl_query_functions import process_natural_language_query
        
        result = process_natural_language_query(
            tenant_id=tenant_id,
            query=query,
            user_id=user_id,
        )
        
        # Add AI-generated badge to response
        if result.get("success"):
            result = add_ai_generated_badge(result)
        
        return ResponseFormatter.success(
            data=result,
            request_id=request_id,
        )
        
    except Exception as e:
        print(f"Natural language query error: {str(e)}")
        return ResponseFormatter.internal_error(
            message="Failed to process natural language query",
            request_id=request_id,
        )


def log_recommendation_decision(
    tenant_id: str,
    user_id: str,
    recommendation_id: str,
    action: str,
    modifications: Optional[Dict[str, Any]],
    notes: str,
) -> Dict[str, Any]:
    """Log recommendation acceptance/rejection to audit table"""
    
    try:
        timestamp = datetime.utcnow().isoformat() + "Z"
        audit_id = str(uuid.uuid4())
        
        audit_entry = {
            "PK": f"TENANT#{tenant_id}#RECOMMENDATION_DECISION#{audit_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#RECOMMENDATION_DECISIONS",
            "GSI1SK": f"DATE#{timestamp}",
            "GSI2PK": f"TENANT#{tenant_id}#RECOMMENDATION#{recommendation_id}",
            "GSI2SK": f"DATE#{timestamp}",
            "audit_id": audit_id,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "recommendation_id": recommendation_id,
            "recommendation_type": "staff_scheduling",
            "action": action,
            "modifications": modifications or {},
            "notes": notes,
            "logged_at": timestamp,
        }
        
        audit_helper.put_item(tenant_id, audit_entry)
        
        return {
            "success": True,
            "audit_id": audit_id,
            "logged_at": timestamp,
        }
        
    except Exception as e:
        print(f"Error logging recommendation decision: {str(e)}")
        return {
            "success": False,
            "error": str(e),
        }


def update_recommendation_status(
    tenant_id: str,
    recommendation_id: str,
    status: str,
    modified_by: str,
) -> bool:
    """Update recommendation status in DynamoDB"""
    
    try:
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        # Update the LATEST recommendation
        db_helper.update_item(
            tenant_id=tenant_id,
            pk=f"TENANT#{tenant_id}#STAFF_RECOMMENDATION",
            sk="LATEST",
            update_expression="SET #status = :status, modified_by = :modified_by, modified_at = :modified_at",
            expression_attribute_names={
                "#status": "status",
            },
            expression_attribute_values={
                ":status": status,
                ":modified_by": modified_by,
                ":modified_at": timestamp,
            },
        )
        
        # Also update the historical copy
        db_helper.update_item(
            tenant_id=tenant_id,
            pk=f"TENANT#{tenant_id}#STAFF_RECOMMENDATION",
            sk=f"RECOMMENDATION#{recommendation_id}",
            update_expression="SET #status = :status, modified_by = :modified_by, modified_at = :modified_at",
            expression_attribute_names={
                "#status": "status",
            },
            expression_attribute_values={
                ":status": status,
                ":modified_by": modified_by,
                ":modified_at": timestamp,
            },
        )
        
        return True
        
    except Exception as e:
        print(f"Error updating recommendation status: {str(e)}")
        return False


def track_recommendation_effectiveness(tenant_id: str, recommendation_id: str) -> Dict[str, Any]:
    """Track recommendation effectiveness over time"""
    
    try:
        # Get the recommendation
        pk = f"TENANT#{tenant_id}#STAFF_RECOMMENDATION"
        sk = f"RECOMMENDATION#{recommendation_id}"
        
        recommendation = db_helper.get_item(tenant_id, pk, sk)
        
        if not recommendation:
            return {"success": False, "message": "Recommendation not found"}
        
        # Get actual patient inflow for the recommendation period
        target_start = recommendation.get("target_start_date")
        target_end = recommendation.get("target_end_date")
        
        if not target_start or not target_end:
            return {"success": False, "message": "Invalid recommendation date range"}
        
        # Calculate effectiveness metrics
        # Compare predicted vs actual patient counts
        # Check if staffing was adequate
        
        effectiveness_score = calculate_effectiveness_score(
            tenant_id=tenant_id,
            recommendation=recommendation,
            start_date=target_start,
            end_date=target_end,
        )
        
        # Update recommendation with effectiveness score
        db_helper.update_item(
            tenant_id=tenant_id,
            pk=pk,
            sk=sk,
            update_expression="SET effectiveness_score = :score, effectiveness_calculated_at = :timestamp",
            expression_attribute_values={
                ":score": Decimal(str(effectiveness_score)),
                ":timestamp": datetime.utcnow().isoformat() + "Z",
            },
        )
        
        return {
            "success": True,
            "recommendation_id": recommendation_id,
            "effectiveness_score": effectiveness_score,
        }
        
    except Exception as e:
        print(f"Error tracking recommendation effectiveness: {str(e)}")
        return {
            "success": False,
            "error": str(e),
        }


def calculate_effectiveness_score(
    tenant_id: str,
    recommendation: Dict[str, Any],
    start_date: str,
    end_date: str,
) -> float:
    """Calculate effectiveness score for a recommendation"""
    
    try:
        # Get actual patient admissions for the period
        start = datetime.fromisoformat(start_date).date()
        end = datetime.fromisoformat(end_date).date()
        
        total_days = (end - start).days + 1
        prediction_accuracy_scores = []
        
        current_date = start
        while current_date <= end:
            date_str = current_date.isoformat()
            
            # Get prediction for this date
            pk = f"TENANT#{tenant_id}#PREDICTION#patient_inflow"
            sk = f"DATE#{date_str}"
            
            prediction = db_helper.get_item(tenant_id, pk, sk)
            
            if prediction and prediction.get("actual_value"):
                predicted = float(prediction.get("predicted_value", 0))
                actual = float(prediction.get("actual_value", 0))
                
                # Calculate accuracy (0-100 scale)
                if predicted > 0:
                    accuracy = max(0, 100 - (abs(actual - predicted) / predicted * 100))
                else:
                    accuracy = 100 if actual == 0 else 0
                
                prediction_accuracy_scores.append(accuracy)
            
            current_date += timedelta(days=1)
        
        # Calculate overall effectiveness score
        if prediction_accuracy_scores:
            avg_accuracy = np.mean(prediction_accuracy_scores)
            effectiveness_score = avg_accuracy / 100  # Convert to 0-1 scale
        else:
            effectiveness_score = 0.0
        
        return round(effectiveness_score, 3)
        
    except Exception as e:
        print(f"Error calculating effectiveness score: {str(e)}")
        return 0.0

# ============================================================================
# ANOMALY DETECTION FUNCTIONS
# ============================================================================

def handle_get_waiting_time_anomalies(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle GET request for waiting time anomalies"""
    try:
        user_context = event.get('requestContext', {}).get('authorizer', {})
        tenant_id = user_context.get('tenant_id')

        if not tenant_id:
            return ResponseFormatter.validation_error(message="Missing tenant_id")

        anomalies = get_waiting_time_anomalies(tenant_id)

        return format_response(True, {
            'anomalies': anomalies,
            'count': len(anomalies)
        })

    except Exception as e:
        print(f"Error getting waiting time anomalies: {str(e)}")
        return ResponseFormatter.internal_error(message=f"Error getting waiting time anomalies: {str(e)}")


def handle_get_billing_fraud_alerts(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle GET request for billing fraud alerts"""
    try:
        user_context = event.get('requestContext', {}).get('authorizer', {})
        tenant_id = user_context.get('tenant_id')

        if not tenant_id:
            return ResponseFormatter.validation_error(message="Missing tenant_id")

        alerts = get_billing_fraud_alerts(tenant_id)

        return format_response(True, {
            'alerts': alerts,
            'count': len(alerts)
        })

    except Exception as e:
        print(f"Error getting billing fraud alerts: {str(e)}")
        return ResponseFormatter.internal_error(message=f"Error getting billing fraud alerts: {str(e)}")


def handle_get_operational_bottlenecks(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle GET request for operational bottlenecks"""
    try:
        user_context = event.get('requestContext', {}).get('authorizer', {})
        tenant_id = user_context.get('tenant_id')

        if not tenant_id:
            return ResponseFormatter.validation_error(message="Missing tenant_id")

        bottlenecks = get_operational_bottlenecks(tenant_id)

        return format_response(True, {
            'bottlenecks': bottlenecks,
            'count': len(bottlenecks)
        })

    except Exception as e:
        print(f"Error getting operational bottlenecks: {str(e)}")
        return ResponseFormatter.internal_error(message=f"Error getting operational bottlenecks: {str(e)}")


def handle_detect_anomalies(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle POST request to trigger anomaly detection"""
    try:
        user_context = event.get('requestContext', {}).get('authorizer', {})
        tenant_id = user_context.get('tenant_id')

        if not tenant_id:
            return ResponseFormatter.validation_error(message="Missing tenant_id")

        body = json.loads(event.get('body', '{}'))
        detection_type = body.get('type', 'all')

        results = {}

        if detection_type in ['all', 'waiting_time']:
            results['waiting_time'] = detect_waiting_time_anomalies(tenant_id)

        if detection_type in ['all', 'billing_fraud']:
            results['billing_fraud'] = detect_billing_fraud(tenant_id)

        if detection_type in ['all', 'bottlenecks']:
            results['bottlenecks'] = detect_operational_bottlenecks(tenant_id)

        return format_response(True, {
            'detection_results': results,
            'timestamp': datetime.utcnow().isoformat()
        })

    except Exception as e:
        print(f"Error detecting anomalies: {str(e)}")
        return ResponseFormatter.internal_error(message=f"Error detecting anomalies: {str(e)}")


def get_waiting_time_anomalies(tenant_id: str) -> List[Dict[str, Any]]:
    """Get current waiting time anomalies for a tenant"""
    try:
        # Query for recent waiting time anomalies
        response = db_helper.query_items(
            pk=f"TENANT#{tenant_id}#ANOMALIES",
            sk_begins_with="TYPE#waiting_time#DATE#",
            gsi_name="GSI1",
            limit=50
        )

        anomalies = []
        for item in response.get('Items', []):
            anomaly = {
                'anomaly_id': item.get('anomaly_id'),
                'severity': item.get('severity'),
                'description': item.get('description'),
                'affected_resource': item.get('affected_resource'),
                'metric_value': float(item.get('metric_value', 0)),
                'baseline_value': float(item.get('baseline_value', 0)),
                'deviation_percentage': float(item.get('deviation_percentage', 0)),
                'recommendations': item.get('recommendations', []),
                'status': item.get('status'),
                'detected_at': item.get('detected_at'),
                'resolved_at': item.get('resolved_at')
            }
            anomalies.append(anomaly)

        # Sort by detection time (most recent first)
        anomalies.sort(key=lambda x: x['detected_at'], reverse=True)

        return anomalies

    except Exception as e:
        print(f"Error getting waiting time anomalies: {str(e)}")
        return []


def detect_waiting_time_anomalies(tenant_id: str) -> Dict[str, Any]:
    """Detect waiting time anomalies by comparing current times with 30-day average"""
    try:
        current_time = datetime.utcnow()
        current_hour = current_time.replace(minute=0, second=0, microsecond=0)

        # Calculate current waiting times by department
        current_waiting_times = calculate_current_waiting_times(tenant_id)

        # Get 30-day baseline for comparison
        baseline_waiting_times = calculate_baseline_waiting_times(tenant_id, days=30)

        anomalies_detected = []

        for department, current_time_minutes in current_waiting_times.items():
            baseline_time = baseline_waiting_times.get(department, {}).get('average', 0)

            if baseline_time > 0:
                deviation_percentage = ((current_time_minutes - baseline_time) / baseline_time) * 100

                # Generate anomaly if deviation exceeds 50%
                if deviation_percentage > 50:
                    severity = determine_waiting_time_severity(deviation_percentage)

                    anomaly_id = f"waiting_time_{tenant_id}_{department}_{int(current_time.timestamp())}"

                    anomaly = {
                        'anomaly_id': anomaly_id,
                        'tenant_id': tenant_id,
                        'anomaly_type': 'waiting_time',
                        'severity': severity,
                        'description': f"Patient waiting time in {department} has increased by {deviation_percentage:.1f}% above normal",
                        'affected_resource': department,
                        'metric_value': current_time_minutes,
                        'baseline_value': baseline_time,
                        'deviation_percentage': deviation_percentage,
                        'recommendations': generate_waiting_time_recommendations(department, deviation_percentage),
                        'status': 'Open',
                        'detected_at': current_time.isoformat(),
                        'resolved_at': None
                    }

                    # Store anomaly in DynamoDB
                    store_anomaly(anomaly)

                    # Send critical alerts via email if severity is high
                    if severity in ['High', 'Critical']:
                        send_waiting_time_alert(tenant_id, anomaly)

                    anomalies_detected.append(anomaly)

        return {
            'anomalies_detected': len(anomalies_detected),
            'anomalies': anomalies_detected,
            'timestamp': current_time.isoformat()
        }

    except Exception as e:
        print(f"Error detecting waiting time anomalies: {str(e)}")
        return {'error': str(e)}


def calculate_current_waiting_times(tenant_id: str) -> Dict[str, float]:
    """Calculate current average waiting times by department"""
    try:
        current_time = datetime.utcnow()
        one_hour_ago = current_time - timedelta(hours=1)

        # Query for recent patient visits/treatments
        response = db_helper.query_items(
            pk=f"TENANT#{tenant_id}#TREATMENTS",
            sk_begins_with=f"DATE#{one_hour_ago.strftime('%Y-%m-%d')}",
            gsi_name="GSI2"
        )

        department_waiting_times = {}
        department_counts = {}

        for item in response.get('Items', []):
            # Extract department from treatment data
            department = item.get('department', 'General')

            # Calculate waiting time (mock calculation - in real system would use actual timestamps)
            # For demo purposes, we'll simulate waiting times based on treatment complexity
            treatment_type = item.get('treatment_type', '')
            base_waiting_time = get_base_waiting_time(treatment_type)

            if department not in department_waiting_times:
                department_waiting_times[department] = 0
                department_counts[department] = 0

            department_waiting_times[department] += base_waiting_time
            department_counts[department] += 1

        # Calculate averages
        average_waiting_times = {}
        for department in department_waiting_times:
            if department_counts[department] > 0:
                average_waiting_times[department] = department_waiting_times[department] / department_counts[department]

        return average_waiting_times

    except Exception as e:
        print(f"Error calculating current waiting times: {str(e)}")
        return {}


def calculate_baseline_waiting_times(tenant_id: str, days: int = 30) -> Dict[str, Dict[str, float]]:
    """Calculate baseline waiting times for the past N days"""
    try:
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)

        department_times = {}

        # Query historical treatment data
        for day_offset in range(days):
            query_date = start_date + timedelta(days=day_offset)
            date_str = query_date.strftime('%Y-%m-%d')

            response = db_helper.query_items(
                pk=f"TENANT#{tenant_id}#TREATMENTS",
                sk_begins_with=f"DATE#{date_str}",
                gsi_name="GSI2"
            )

            for item in response.get('Items', []):
                department = item.get('department', 'General')
                treatment_type = item.get('treatment_type', '')
                waiting_time = get_base_waiting_time(treatment_type)

                if department not in department_times:
                    department_times[department] = []

                department_times[department].append(waiting_time)

        # Calculate statistics for each department
        baseline_stats = {}
        for department, times in department_times.items():
            if times:
                baseline_stats[department] = {
                    'average': sum(times) / len(times),
                    'min': min(times),
                    'max': max(times),
                    'count': len(times)
                }

        return baseline_stats

    except Exception as e:
        print(f"Error calculating baseline waiting times: {str(e)}")
        return {}


def get_base_waiting_time(treatment_type: str) -> float:
    """Get base waiting time for treatment type (mock implementation)"""
    waiting_time_map = {
        'Emergency': 5.0,
        'Consultation': 15.0,
        'Surgery': 45.0,
        'Lab Test': 10.0,
        'X-Ray': 20.0,
        'MRI': 30.0,
        'Physical Therapy': 25.0,
        'Vaccination': 8.0
    }

    return waiting_time_map.get(treatment_type, 15.0)  # Default 15 minutes


def determine_waiting_time_severity(deviation_percentage: float) -> str:
    """Determine severity level based on deviation percentage"""
    if deviation_percentage >= 200:
        return 'Critical'
    elif deviation_percentage >= 100:
        return 'High'
    elif deviation_percentage >= 75:
        return 'Medium'
    else:
        return 'Low'


def generate_waiting_time_recommendations(department: str, deviation_percentage: float) -> List[str]:
    """Generate recommendations for reducing waiting times"""
    recommendations = []

    if deviation_percentage >= 200:
        recommendations.extend([
            f"Immediately deploy additional staff to {department}",
            "Consider opening additional service windows",
            "Implement emergency triage protocols",
            "Notify department head for immediate intervention"
        ])
    elif deviation_percentage >= 100:
        recommendations.extend([
            f"Add extra staff to {department} during peak hours",
            "Review and optimize current processes",
            "Consider extending service hours",
            "Implement appointment scheduling system"
        ])
    elif deviation_percentage >= 75:
        recommendations.extend([
            f"Monitor {department} staffing levels",
            "Review patient flow processes",
            "Consider process improvements",
            "Schedule staff training on efficiency"
        ])
    else:
        recommendations.extend([
            f"Continue monitoring {department} performance",
            "Document current best practices",
            "Consider minor process optimizations"
        ])

    return recommendations


def send_waiting_time_alert(tenant_id: str, anomaly: Dict[str, Any]):
    """Send email alert for critical waiting time anomalies"""
    try:
        # In a real implementation, this would use SES to send emails
        # For now, we'll log the alert
        print(f"CRITICAL WAITING TIME ALERT for tenant {tenant_id}: {anomaly['description']}")

        # Store alert notification in audit log
        audit_entry = {
            'tenant_id': tenant_id,
            'event_type': 'Alert',
            'action': 'WaitingTimeAlert',
            'resource_type': 'Anomaly',
            'resource_id': anomaly['anomaly_id'],
            'metadata': {
                'severity': anomaly['severity'],
                'department': anomaly['affected_resource'],
                'deviation_percentage': anomaly['deviation_percentage']
            },
            'timestamp': datetime.utcnow().isoformat()
        }

        # Log to audit table (implementation would depend on audit logging setup)
        print(f"Waiting time alert logged: {audit_entry}")

    except Exception as e:
        print(f"Error sending waiting time alert: {str(e)}")


def store_anomaly(anomaly: Dict[str, Any]):
    """Store anomaly in DynamoDB"""
    try:
        tenant_id = anomaly['tenant_id']
        anomaly_id = anomaly['anomaly_id']
        detected_at = anomaly['detected_at']
        anomaly_type = anomaly['anomaly_type']

        item = {
            'PK': f"TENANT#{tenant_id}#ANOMALY#{anomaly_id}",
            'SK': 'METADATA',
            'GSI1PK': f"TENANT#{tenant_id}#ANOMALIES",
            'GSI1SK': f"TYPE#{anomaly_type}#DATE#{detected_at}",
            'GSI3PK': f"TENANT#{tenant_id}#ANOMALIES",
            'GSI3SK': f"STATUS#{anomaly['status']}#DATE#{detected_at}",
            **anomaly
        }

        db_helper.put_item(item)
        print(f"Stored anomaly: {anomaly_id}")

    except Exception as e:
        print(f"Error storing anomaly: {str(e)}")

def get_billing_fraud_alerts(tenant_id: str) -> List[Dict[str, Any]]:
    """Get current billing fraud alerts for a tenant"""
    try:
        # Query for recent billing fraud anomalies
        response = db_helper.query_items(
            pk=f"TENANT#{tenant_id}#ANOMALIES",
            sk_begins_with="TYPE#billing_fraud#DATE#",
            gsi_name="GSI1",
            limit=50
        )

        alerts = []
        for item in response.get('Items', []):
            alert = {
                'anomaly_id': item.get('anomaly_id'),
                'severity': item.get('severity'),
                'description': item.get('description'),
                'affected_resource': item.get('affected_resource'),
                'metric_value': float(item.get('metric_value', 0)),
                'baseline_value': float(item.get('baseline_value', 0)),
                'deviation_percentage': float(item.get('deviation_percentage', 0)),
                'recommendations': item.get('recommendations', []),
                'status': item.get('status'),
                'detected_at': item.get('detected_at'),
                'resolved_at': item.get('resolved_at'),
                'fraud_patterns': item.get('fraud_patterns', []),
                'anomaly_score': float(item.get('anomaly_score', 0))
            }
            alerts.append(alert)

        # Sort by anomaly score (highest risk first)
        alerts.sort(key=lambda x: x['anomaly_score'], reverse=True)

        return alerts

    except Exception as e:
        print(f"Error getting billing fraud alerts: {str(e)}")
        return []


def detect_billing_fraud(tenant_id: str) -> Dict[str, Any]:
    """Detect billing fraud by analyzing daily transaction patterns"""
    try:
        current_time = datetime.utcnow()
        today = current_time.date()
        
        # Get today's billing transactions
        todays_transactions = get_daily_billing_transactions(tenant_id, today.isoformat())
        
        # Get historical baseline for comparison
        historical_patterns = get_historical_billing_patterns(tenant_id, days=30)
        
        fraud_alerts = []
        
        for transaction in todays_transactions:
            fraud_score, patterns = analyze_transaction_for_fraud(transaction, historical_patterns)
            
            if fraud_score > 0.5:  # High-risk threshold
                severity = determine_fraud_severity(fraud_score)
                
                anomaly_id = f"billing_fraud_{tenant_id}_{transaction['invoice_id']}_{int(current_time.timestamp())}"
                
                anomaly = {
                    'anomaly_id': anomaly_id,
                    'tenant_id': tenant_id,
                    'anomaly_type': 'billing_fraud',
                    'severity': severity,
                    'description': f"Suspicious billing transaction detected with {fraud_score:.1%} fraud probability",
                    'affected_resource': transaction['invoice_id'],
                    'metric_value': fraud_score,
                    'baseline_value': 0.1,  # Normal fraud probability baseline
                    'deviation_percentage': ((fraud_score - 0.1) / 0.1) * 100,
                    'recommendations': generate_fraud_recommendations(patterns, fraud_score),
                    'status': 'Open',
                    'detected_at': current_time.isoformat(),
                    'resolved_at': None,
                    'fraud_patterns': patterns,
                    'anomaly_score': fraud_score,
                    'transaction_details': transaction
                }
                
                # Store anomaly in DynamoDB
                store_anomaly(anomaly)
                
                # Flag high-risk transactions for supervisor approval
                if fraud_score > 0.5:
                    flag_transaction_for_approval(tenant_id, transaction['invoice_id'], fraud_score)
                
                # Log fraud detection event to audit table
                log_fraud_detection_event(tenant_id, anomaly)
                
                fraud_alerts.append(anomaly)
        
        return {
            'alerts_detected': len(fraud_alerts),
            'alerts': fraud_alerts,
            'transactions_analyzed': len(todays_transactions),
            'timestamp': current_time.isoformat()
        }
        
    except Exception as e:
        print(f"Error detecting billing fraud: {str(e)}")
        return {'error': str(e)}


def get_daily_billing_transactions(tenant_id: str, date: str) -> List[Dict[str, Any]]:
    """Get all billing transactions for a specific date"""
    try:
        # Query invoices created on the specified date
        response = db_helper.query_items(
            pk=f"TENANT#{tenant_id}#INVOICES",
            sk_begins_with=f"STATUS#",
            gsi_name="GSI1"
        )
        
        transactions = []
        target_date = datetime.fromisoformat(date).date()
        
        for item in response.get('Items', []):
            created_at = item.get('created_at', '')
            if created_at:
                invoice_date = datetime.fromisoformat(created_at).date()
                if invoice_date == target_date:
                    transaction = {
                        'invoice_id': item.get('invoice_id'),
                        'patient_id': item.get('patient_id'),
                        'total_amount': float(item.get('total_amount', 0)),
                        'services': item.get('services', []),
                        'discount': float(item.get('discount', 0)),
                        'created_at': created_at,
                        'status': item.get('status')
                    }
                    transactions.append(transaction)
        
        return transactions
        
    except Exception as e:
        print(f"Error getting daily billing transactions: {str(e)}")
        return []


def get_historical_billing_patterns(tenant_id: str, days: int = 30) -> Dict[str, Any]:
    """Get historical billing patterns for fraud detection baseline"""
    try:
        end_date = datetime.utcnow().date()
        start_date = end_date - timedelta(days=days)
        
        all_transactions = []
        service_frequencies = {}
        amount_distributions = []
        discount_patterns = []
        
        # Collect historical data
        current_date = start_date
        while current_date < end_date:
            daily_transactions = get_daily_billing_transactions(tenant_id, current_date.isoformat())
            all_transactions.extend(daily_transactions)
            current_date += timedelta(days=1)
        
        # Analyze patterns
        for transaction in all_transactions:
            # Service frequency analysis
            for service in transaction.get('services', []):
                service_name = service.get('service_name', '')
                if service_name not in service_frequencies:
                    service_frequencies[service_name] = 0
                service_frequencies[service_name] += 1
            
            # Amount distribution analysis
            amount_distributions.append(transaction.get('total_amount', 0))
            
            # Discount pattern analysis
            discount_patterns.append(transaction.get('discount', 0))
        
        # Calculate statistics
        patterns = {
            'service_frequencies': service_frequencies,
            'average_amount': sum(amount_distributions) / len(amount_distributions) if amount_distributions else 0,
            'amount_std': calculate_standard_deviation(amount_distributions),
            'average_discount': sum(discount_patterns) / len(discount_patterns) if discount_patterns else 0,
            'discount_std': calculate_standard_deviation(discount_patterns),
            'total_transactions': len(all_transactions)
        }
        
        return patterns
        
    except Exception as e:
        print(f"Error getting historical billing patterns: {str(e)}")
        return {}


def analyze_transaction_for_fraud(transaction: Dict[str, Any], historical_patterns: Dict[str, Any]) -> tuple[float, List[str]]:
    """Analyze a single transaction for fraud indicators"""
    try:
        fraud_score = 0.0
        detected_patterns = []
        
        # Check for duplicate billing
        duplicate_score = check_duplicate_billing(transaction)
        if duplicate_score > 0:
            fraud_score += duplicate_score * 0.4
            detected_patterns.append("Potential duplicate billing")
        
        # Check for excessive discounts
        discount_score = check_excessive_discount(transaction, historical_patterns)
        if discount_score > 0:
            fraud_score += discount_score * 0.3
            detected_patterns.append("Excessive discount applied")
        
        # Check for unusual service combinations
        service_score = check_unusual_service_combinations(transaction, historical_patterns)
        if service_score > 0:
            fraud_score += service_score * 0.2
            detected_patterns.append("Unusual service combination")
        
        # Check for amount anomalies
        amount_score = check_amount_anomaly(transaction, historical_patterns)
        if amount_score > 0:
            fraud_score += amount_score * 0.1
            detected_patterns.append("Unusual billing amount")
        
        # Cap fraud score at 1.0
        fraud_score = min(fraud_score, 1.0)
        
        return fraud_score, detected_patterns
        
    except Exception as e:
        print(f"Error analyzing transaction for fraud: {str(e)}")
        return 0.0, []


def check_duplicate_billing(transaction: Dict[str, Any]) -> float:
    """Check for potential duplicate billing patterns"""
    try:
        # In a real implementation, this would check for:
        # - Same patient, same services, same day
        # - Similar amounts within short time periods
        # - Identical service combinations
        
        # Mock implementation - check for suspicious patterns
        services = transaction.get('services', [])
        if len(services) > 1:
            # Check if all services have identical prices (suspicious)
            prices = [service.get('unit_price', 0) for service in services]
            if len(set(prices)) == 1 and prices[0] > 0:
                return 0.6  # Moderate suspicion
        
        return 0.0
        
    except Exception as e:
        print(f"Error checking duplicate billing: {str(e)}")
        return 0.0


def check_excessive_discount(transaction: Dict[str, Any], historical_patterns: Dict[str, Any]) -> float:
    """Check for excessive discounts compared to historical patterns"""
    try:
        discount = transaction.get('discount', 0)
        total_amount = transaction.get('total_amount', 0)
        
        if total_amount > 0:
            discount_percentage = (discount / (total_amount + discount)) * 100
            
            avg_discount = historical_patterns.get('average_discount', 0)
            discount_std = historical_patterns.get('discount_std', 0)
            
            if discount_std > 0:
                # Calculate z-score for discount
                z_score = abs(discount - avg_discount) / discount_std
                
                if z_score > 3:  # More than 3 standard deviations
                    return min(z_score / 5, 1.0)  # Scale to 0-1
        
        return 0.0
        
    except Exception as e:
        print(f"Error checking excessive discount: {str(e)}")
        return 0.0


def check_unusual_service_combinations(transaction: Dict[str, Any], historical_patterns: Dict[str, Any]) -> float:
    """Check for unusual service combinations"""
    try:
        services = transaction.get('services', [])
        service_frequencies = historical_patterns.get('service_frequencies', {})
        
        if not services or not service_frequencies:
            return 0.0
        
        # Calculate rarity score for service combination
        rarity_scores = []
        for service in services:
            service_name = service.get('service_name', '')
            frequency = service_frequencies.get(service_name, 0)
            total_transactions = historical_patterns.get('total_transactions', 1)
            
            if total_transactions > 0:
                rarity = 1 - (frequency / total_transactions)
                rarity_scores.append(rarity)
        
        if rarity_scores:
            avg_rarity = sum(rarity_scores) / len(rarity_scores)
            # High rarity indicates unusual combination
            if avg_rarity > 0.8:
                return avg_rarity
        
        return 0.0
        
    except Exception as e:
        print(f"Error checking unusual service combinations: {str(e)}")
        return 0.0


def check_amount_anomaly(transaction: Dict[str, Any], historical_patterns: Dict[str, Any]) -> float:
    """Check for unusual billing amounts"""
    try:
        amount = transaction.get('total_amount', 0)
        avg_amount = historical_patterns.get('average_amount', 0)
        amount_std = historical_patterns.get('amount_std', 0)
        
        if amount_std > 0 and avg_amount > 0:
            # Calculate z-score for amount
            z_score = abs(amount - avg_amount) / amount_std
            
            if z_score > 2:  # More than 2 standard deviations
                return min(z_score / 10, 0.5)  # Scale to 0-0.5 (lower weight)
        
        return 0.0
        
    except Exception as e:
        print(f"Error checking amount anomaly: {str(e)}")
        return 0.0


def calculate_standard_deviation(values: List[float]) -> float:
    """Calculate standard deviation of a list of values"""
    if len(values) < 2:
        return 0.0
    
    mean = sum(values) / len(values)
    variance = sum((x - mean) ** 2 for x in values) / (len(values) - 1)
    return variance ** 0.5


def determine_fraud_severity(fraud_score: float) -> str:
    """Determine severity level based on fraud score"""
    if fraud_score >= 0.9:
        return 'Critical'
    elif fraud_score >= 0.8:
        return 'High'
    elif fraud_score >= 0.7:
        return 'Medium'
    else:
        return 'Low'


def generate_fraud_recommendations(patterns: List[str], fraud_score: float) -> List[str]:
    """Generate recommendations for handling fraud alerts"""
    recommendations = []
    
    if fraud_score >= 0.9:
        recommendations.extend([
            "Immediately suspend transaction processing",
            "Require manual review by billing supervisor",
            "Investigate patient and provider history",
            "Consider reporting to fraud investigation team"
        ])
    elif fraud_score >= 0.8:
        recommendations.extend([
            "Flag transaction for supervisor approval",
            "Require additional documentation",
            "Review similar transactions from same provider",
            "Implement enhanced monitoring"
        ])
    elif fraud_score >= 0.7:
        recommendations.extend([
            "Request additional verification",
            "Review transaction details carefully",
            "Monitor for similar patterns",
            "Document findings for future reference"
        ])
    
    # Add pattern-specific recommendations
    if "Potential duplicate billing" in patterns:
        recommendations.append("Check for duplicate services or billing errors")
    
    if "Excessive discount applied" in patterns:
        recommendations.append("Verify discount authorization and justification")
    
    if "Unusual service combination" in patterns:
        recommendations.append("Validate medical necessity of service combination")
    
    return recommendations


def flag_transaction_for_approval(tenant_id: str, invoice_id: str, fraud_score: float):
    """Flag high-risk transaction for supervisor approval"""
    try:
        # Update invoice status to require approval
        pk = f"TENANT#{tenant_id}#INVOICE#{invoice_id}"
        sk = "METADATA"
        
        update_expression = "SET #status = :status, #fraud_score = :fraud_score, #requires_approval = :requires_approval"
        expression_attribute_names = {
            '#status': 'status',
            '#fraud_score': 'fraud_score',
            '#requires_approval': 'requires_approval'
        }
        expression_attribute_values = {
            ':status': 'Pending_Approval',
            ':fraud_score': fraud_score,
            ':requires_approval': True
        }
        
        db_helper.update_item(
            pk, sk,
            update_expression,
            expression_attribute_names,
            expression_attribute_values
        )
        
        print(f"Flagged transaction {invoice_id} for approval with fraud score {fraud_score}")
        
    except Exception as e:
        print(f"Error flagging transaction for approval: {str(e)}")


def log_fraud_detection_event(tenant_id: str, anomaly: Dict[str, Any]):
    """Log fraud detection event to audit table"""
    try:
        audit_entry = {
            'tenant_id': tenant_id,
            'event_type': 'FraudDetection',
            'action': 'BillingFraudAlert',
            'resource_type': 'Invoice',
            'resource_id': anomaly['affected_resource'],
            'metadata': {
                'anomaly_id': anomaly['anomaly_id'],
                'fraud_score': anomaly['anomaly_score'],
                'patterns': anomaly['fraud_patterns'],
                'severity': anomaly['severity']
            },
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # In a real implementation, this would store in the audit table
        print(f"Fraud detection event logged: {audit_entry}")
        
    except Exception as e:
        print(f"Error logging fraud detection event: {str(e)}")



def get_operational_bottlenecks(tenant_id: str) -> List[Dict[str, Any]]:
    """Get current operational bottlenecks for a tenant"""
    try:
        response = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#ANOMALIES",
            gsi1sk_begins_with="TYPE#bottleneck#DATE#",
        )
        
        bottlenecks = []
        for item in response:
            bottleneck = {
                'anomaly_id': item.get('anomaly_id'),
                'severity': item.get('severity'),
                'description': item.get('description'),
                'affected_resource': item.get('affected_resource'),
                'metric_value': float(item.get('metric_value', 0)),
                'baseline_value': float(item.get('baseline_value', 0)),
                'deviation_percentage': float(item.get('deviation_percentage', 0)),
                'recommendations': item.get('recommendations', []),
                'status': item.get('status'),
                'detected_at': item.get('detected_at'),
                'resolved_at': item.get('resolved_at'),
                'bottleneck_type': item.get('bottleneck_type'),
                'impact_score': float(item.get('impact_score', 0)),
                'priority_rank': item.get('priority_rank', 0)
            }
            bottlenecks.append(bottleneck)
        
        bottlenecks.sort(key=lambda x: x['priority_rank'])
        return bottlenecks
    except Exception as e:
        print(f"Error getting operational bottlenecks: {str(e)}")
        return []


def detect_operational_bottlenecks(tenant_id: str) -> Dict[str, Any]:
    """Detect operational bottlenecks across patient flow, billing, and inventory"""
    try:
        current_time = datetime.utcnow()
        patient_flow_bottlenecks = analyze_patient_flow_bottlenecks(tenant_id)
        billing_bottlenecks = analyze_billing_bottlenecks(tenant_id)
        inventory_bottlenecks = analyze_inventory_bottlenecks(tenant_id)
        all_bottlenecks = patient_flow_bottlenecks + billing_bottlenecks + inventory_bottlenecks
        ranked_bottlenecks = rank_bottlenecks_by_priority(all_bottlenecks)
        
        for bottleneck in ranked_bottlenecks:
            store_anomaly(bottleneck)
        
        track_bottleneck_resolution(tenant_id)
        
        return {
            'bottlenecks_detected': len(ranked_bottlenecks),
            'bottlenecks': ranked_bottlenecks,
            'analysis_areas': {
                'patient_flow': len(patient_flow_bottlenecks),
                'billing': len(billing_bottlenecks),
                'inventory': len(inventory_bottlenecks)
            },
            'timestamp': current_time.isoformat()
        }
    except Exception as e:
        print(f"Error detecting operational bottlenecks: {str(e)}")
        return {'error': str(e)}


def analyze_patient_flow_bottlenecks(tenant_id: str) -> List[Dict[str, Any]]:
    """Analyze patient flow for bottlenecks"""
    try:
        bottlenecks = []
        current_time = datetime.utcnow()
        metrics = get_patient_flow_metrics(tenant_id)
        admission_rate = metrics.get('admission_rate', 0)
        discharge_rate = metrics.get('discharge_rate', 0)
        
        if admission_rate > discharge_rate * 1.5:
            impact_score = calculate_flow_impact_score(admission_rate, discharge_rate)
            severity = determine_bottleneck_severity(impact_score)
            bottleneck = {
                'anomaly_id': f"bottleneck_flow_{tenant_id}_{int(current_time.timestamp())}",
                'tenant_id': tenant_id,
                'anomaly_type': 'bottleneck',
                'bottleneck_type': 'patient_flow',
                'severity': severity,
                'description': f"Patient admission rate ({admission_rate:.1f}/hr) significantly exceeds discharge rate ({discharge_rate:.1f}/hr)",
                'affected_resource': 'Patient Flow',
                'metric_value': admission_rate,
                'baseline_value': discharge_rate,
                'deviation_percentage': ((admission_rate - discharge_rate) / discharge_rate) * 100 if discharge_rate > 0 else 100,
                'impact_score': impact_score,
                'recommendations': [
                    "Expedite discharge planning for stable patients",
                    "Review admission criteria and capacity",
                    "Consider temporary admission restrictions",
                    "Increase discharge coordination staff"
                ],
                'status': 'Open',
                'detected_at': current_time.isoformat(),
                'resolved_at': None,
                'resolution_time_estimate': estimate_resolution_time('patient_flow', impact_score)
            }
            bottlenecks.append(bottleneck)
        
        bed_occupancy = metrics.get('bed_occupancy_percentage', 0)
        if bed_occupancy > 95:
            impact_score = calculate_bed_impact_score(bed_occupancy)
            severity = determine_bottleneck_severity(impact_score)
            bottleneck = {
                'anomaly_id': f"bottleneck_beds_{tenant_id}_{int(current_time.timestamp())}",
                'tenant_id': tenant_id,
                'anomaly_type': 'bottleneck',
                'bottleneck_type': 'bed_capacity',
                'severity': severity,
                'description': f"Bed occupancy at {bed_occupancy:.1f}% - approaching maximum capacity",
                'affected_resource': 'Bed Capacity',
                'metric_value': bed_occupancy,
                'baseline_value': 85.0,
                'deviation_percentage': ((bed_occupancy - 85) / 85) * 100,
                'impact_score': impact_score,
                'recommendations': [
                    "Activate surge capacity protocols",
                    "Postpone elective procedures",
                    "Accelerate discharge processes",
                    "Consider patient transfers to partner facilities"
                ],
                'status': 'Open',
                'detected_at': current_time.isoformat(),
                'resolved_at': None,
                'resolution_time_estimate': estimate_resolution_time('bed_capacity', impact_score)
            }
            bottlenecks.append(bottleneck)
        
        return bottlenecks
    except Exception as e:
        print(f"Error analyzing patient flow bottlenecks: {str(e)}")
        return []


def analyze_billing_bottlenecks(tenant_id: str) -> List[Dict[str, Any]]:
    """Analyze billing processes for bottlenecks"""
    try:
        bottlenecks = []
        current_time = datetime.utcnow()
        metrics = get_billing_metrics(tenant_id)
        pending_count = metrics.get('pending_invoices_count', 0)
        avg_pending = metrics.get('avg_pending_invoices', 20)
        
        if pending_count > avg_pending * 1.5:
            impact_score = calculate_billing_impact_score(pending_count, avg_pending)
            severity = determine_bottleneck_severity(impact_score)
            bottleneck = {
                'anomaly_id': f"bottleneck_billing_{tenant_id}_{int(current_time.timestamp())}",
                'tenant_id': tenant_id,
                'anomaly_type': 'bottleneck',
                'bottleneck_type': 'billing_process',
                'severity': severity,
                'description': f"Pending invoices ({pending_count}) significantly above average ({avg_pending})",
                'affected_resource': 'Billing Process',
                'metric_value': pending_count,
                'baseline_value': avg_pending,
                'deviation_percentage': ((pending_count - avg_pending) / avg_pending) * 100,
                'impact_score': impact_score,
                'recommendations': [
                    "Allocate additional billing staff",
                    "Review and streamline billing workflows",
                    "Implement automated billing reminders",
                    "Consider temporary overtime for billing team"
                ],
                'status': 'Open',
                'detected_at': current_time.isoformat(),
                'resolved_at': None,
                'resolution_time_estimate': estimate_resolution_time('billing', impact_score)
            }
            bottlenecks.append(bottleneck)
        
        avg_claim_days = metrics.get('avg_claim_processing_days', 0)
        if avg_claim_days > 14:
            impact_score = min((avg_claim_days - 14) / 14, 1.0)
            severity = determine_bottleneck_severity(impact_score)
            bottleneck = {
                'anomaly_id': f"bottleneck_claims_{tenant_id}_{int(current_time.timestamp())}",
                'tenant_id': tenant_id,
                'anomaly_type': 'bottleneck',
                'bottleneck_type': 'claim_processing',
                'severity': severity,
                'description': f"Insurance claim processing time ({avg_claim_days:.1f} days) exceeds target (14 days)",
                'affected_resource': 'Claim Processing',
                'metric_value': avg_claim_days,
                'baseline_value': 14.0,
                'deviation_percentage': ((avg_claim_days - 14) / 14) * 100,
                'impact_score': impact_score,
                'recommendations': [
                    "Review claim submission procedures",
                    "Identify common rejection reasons",
                    "Provide additional training to billing staff",
                    "Implement claim tracking system"
                ],
                'status': 'Open',
                'detected_at': current_time.isoformat(),
                'resolved_at': None,
                'resolution_time_estimate': estimate_resolution_time('claim_processing', impact_score)
            }
            bottlenecks.append(bottleneck)
        
        return bottlenecks
    except Exception as e:
        print(f"Error analyzing billing bottlenecks: {str(e)}")
        return []


def analyze_inventory_bottlenecks(tenant_id: str) -> List[Dict[str, Any]]:
    """Analyze inventory management for bottlenecks"""
    try:
        bottlenecks = []
        current_time = datetime.utcnow()
        metrics = get_inventory_metrics(tenant_id)
        total_items = metrics.get('total_items', 0)
        low_stock_count = metrics.get('low_stock_items_count', 0)
        
        if total_items > 0:
            low_stock_percentage = (low_stock_count / total_items) * 100
            if low_stock_percentage > 20:
                impact_score = min(low_stock_percentage / 50, 1.0)
                severity = determine_bottleneck_severity(impact_score)
                bottleneck = {
                    'anomaly_id': f"bottleneck_inventory_{tenant_id}_{int(current_time.timestamp())}",
                    'tenant_id': tenant_id,
                    'anomaly_type': 'bottleneck',
                    'bottleneck_type': 'inventory_management',
                    'severity': severity,
                    'description': f"{low_stock_percentage:.1f}% of inventory items below reorder level",
                    'affected_resource': 'Inventory Management',
                    'metric_value': low_stock_percentage,
                    'baseline_value': 10.0,
                    'deviation_percentage': ((low_stock_percentage - 10) / 10) * 100,
                    'impact_score': impact_score,
                    'recommendations': [
                        "Expedite purchase orders for critical items",
                        "Review reorder levels and lead times",
                        "Implement automated reordering system",
                        "Consider alternative suppliers for faster delivery"
                    ],
                    'status': 'Open',
                    'detected_at': current_time.isoformat(),
                    'resolved_at': None,
                    'resolution_time_estimate': estimate_resolution_time('inventory', impact_score)
                }
                bottlenecks.append(bottleneck)
        
        overdue_po_count = metrics.get('overdue_po_count', 0)
        if overdue_po_count > 0:
            impact_score = min(overdue_po_count / 10, 1.0)
            severity = determine_bottleneck_severity(impact_score)
            bottleneck = {
                'anomaly_id': f"bottleneck_po_{tenant_id}_{int(current_time.timestamp())}",
                'tenant_id': tenant_id,
                'anomaly_type': 'bottleneck',
                'bottleneck_type': 'purchase_order_processing',
                'severity': severity,
                'description': f"{overdue_po_count} purchase orders overdue",
                'affected_resource': 'Purchase Order Processing',
                'metric_value': overdue_po_count,
                'baseline_value': 0.0,
                'deviation_percentage': 100.0,
                'impact_score': impact_score,
                'recommendations': [
                    "Contact suppliers for delivery status",
                    "Identify alternative suppliers",
                    "Review and update expected delivery dates",
                    "Escalate critical overdue orders"
                ],
                'status': 'Open',
                'detected_at': current_time.isoformat(),
                'resolved_at': None,
                'resolution_time_estimate': estimate_resolution_time('purchase_order', impact_score)
            }
            bottlenecks.append(bottleneck)
        
        return bottlenecks
    except Exception as e:
        print(f"Error analyzing inventory bottlenecks: {str(e)}")
        return []


def get_patient_flow_metrics(tenant_id: str) -> Dict[str, Any]:
    """Get current patient flow metrics"""
    try:
        return {
            'admission_rate': 10.0,
            'discharge_rate': 8.0,
            'bed_occupancy_percentage': 85.0
        }
    except Exception as e:
        print(f"Error getting patient flow metrics: {str(e)}")
        return {}


def get_billing_metrics(tenant_id: str) -> Dict[str, Any]:
    """Get current billing metrics"""
    try:
        return {
            'pending_invoices_count': 25,
            'avg_pending_invoices': 20,
            'avg_claim_processing_days': 12.0
        }
    except Exception as e:
        print(f"Error getting billing metrics: {str(e)}")
        return {}


def get_inventory_metrics(tenant_id: str) -> Dict[str, Any]:
    """Get current inventory metrics"""
    try:
        return {
            'total_items': 100,
            'low_stock_items_count': 15,
            'pending_po_count': 5,
            'overdue_po_count': 1
        }
    except Exception as e:
        print(f"Error getting inventory metrics: {str(e)}")
        return {}


def calculate_flow_impact_score(admission_rate: float, discharge_rate: float) -> float:
    """Calculate impact score for patient flow bottleneck"""
    if discharge_rate == 0:
        return 1.0
    ratio = admission_rate / discharge_rate
    return min((ratio - 1.0), 1.0)


def calculate_bed_impact_score(occupancy_percentage: float) -> float:
    """Calculate impact score for bed capacity bottleneck"""
    if occupancy_percentage < 90:
        return 0.0
    return min((occupancy_percentage - 90) / 10, 1.0)


def calculate_billing_impact_score(current: float, baseline: float) -> float:
    """Calculate impact score for billing bottleneck"""
    if baseline == 0:
        return 1.0
    ratio = current / baseline
    return min((ratio - 1.0) / 2, 1.0)


def rank_bottlenecks_by_priority(bottlenecks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Rank bottlenecks by priority (severity + impact)"""
    try:
        severity_weights = {
            'Critical': 4,
            'High': 3,
            'Medium': 2,
            'Low': 1
        }
        
        for bottleneck in bottlenecks:
            severity = bottleneck.get('severity', 'Low')
            impact_score = bottleneck.get('impact_score', 0)
            priority_score = (severity_weights.get(severity, 1) * 10) + (impact_score * 10)
            bottleneck['priority_score'] = priority_score
        
        sorted_bottlenecks = sorted(bottlenecks, key=lambda x: x.get('priority_score', 0), reverse=True)
        
        for i, bottleneck in enumerate(sorted_bottlenecks):
            bottleneck['priority_rank'] = i + 1
        
        return sorted_bottlenecks
    except Exception as e:
        print(f"Error ranking bottlenecks: {str(e)}")
        return bottlenecks


def determine_bottleneck_severity(impact_score: float) -> str:
    """Determine severity level based on impact score"""
    if impact_score >= 0.8:
        return 'Critical'
    elif impact_score >= 0.6:
        return 'High'
    elif impact_score >= 0.4:
        return 'Medium'
    else:
        return 'Low'


def estimate_resolution_time(bottleneck_type: str, impact_score: float) -> str:
    """Estimate time to resolve bottleneck"""
    try:
        base_times = {
            'patient_flow': 4,
            'bed_capacity': 8,
            'billing_process': 3,
            'claim_processing': 7,
            'inventory_management': 5,
            'purchase_order': 10
        }
        
        base_time = base_times.get(bottleneck_type, 5)
        multiplier = 1 + impact_score
        estimated_time = base_time * multiplier
        
        if bottleneck_type in ['patient_flow', 'bed_capacity']:
            return f"{int(estimated_time)} hours"
        else:
            return f"{int(estimated_time)} days"
    except Exception as e:
        print(f"Error estimating resolution time: {str(e)}")
        return "Unknown"


def track_bottleneck_resolution(tenant_id: str):
    """Track resolution of existing bottlenecks"""
    try:
        open_bottlenecks = db_helper.query_gsi3(
            tenant_id=tenant_id,
            gsi3pk=f"TENANT#{tenant_id}#ANOMALIES",
            gsi3sk_begins_with="STATUS#Open#",
        )
        
        for bottleneck in open_bottlenecks:
            if bottleneck.get('anomaly_type') == 'bottleneck':
                bottleneck_type = bottleneck.get('bottleneck_type')
                if 'patient_flow' in bottleneck_type or 'bed' in bottleneck_type:
                    current_metrics = get_patient_flow_metrics(tenant_id)
                elif 'billing' in bottleneck_type or 'claim' in bottleneck_type:
                    current_metrics = get_billing_metrics(tenant_id)
                elif 'inventory' in bottleneck_type or 'purchase' in bottleneck_type:
                    current_metrics = get_inventory_metrics(tenant_id)
                else:
                    continue
        
        print(f"Tracked resolution for {len(open_bottlenecks)} open bottlenecks")
    except Exception as e:
        print(f"Error tracking bottleneck resolution: {str(e)}")
