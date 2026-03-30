"""
Readmission Rate Monitoring Functions for AI Service
"""
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, Any, List

# These will be imported from handler
# from utils.decorators import require_tenant, error_handler
# from utils.response_formatter import ResponseFormatter
# from utils.dynamodb_helper import DynamoDBHelper

# db_helper = DynamoDBHelper()


def get_readmission_metrics(tenant_id: str, weeks: int = 4) -> Dict[str, Any]:
    """
    Retrieve readmission metrics for the specified number of weeks
    
    Args:
        tenant_id: Hospital tenant identifier
        weeks: Number of weeks to retrieve (default: 4)
        
    Returns:
        Dictionary containing readmission metrics and trends
    """
    from handler import db_helper, track_readmission_trends
    
    try:
        # Calculate date range
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(weeks=weeks)
        
        # Query readmission metrics from DynamoDB
        metrics = []
        current_date = start_date
        
        while current_date <= end_date:
            week_start = current_date.strftime("%Y-%m-%d")
            
            # Query metrics for this week
            pk = f"TENANT#{tenant_id}#READMISSION_METRIC"
            sk_prefix = f"DATE#{week_start}"
            
            week_metrics = db_helper.query_items(
                pk=pk,
                sk_begins_with=sk_prefix,
            )
            
            metrics.extend(week_metrics)
            current_date += timedelta(weeks=1)
        
        # Get active alerts
        alerts = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#ANOMALIES",
            gsi1sk_begins_with="TYPE#readmission#",
        )
        
        # Filter to only open alerts
        active_alerts = [a for a in alerts if a.get("status") == "Open"]
        
        # Calculate trends
        trends = track_readmission_trends(tenant_id, metrics)
        
        return {
            "metrics": metrics,
            "active_alerts": active_alerts,
            "trends": trends,
            "period": {
                "start_date": start_date.strftime("%Y-%m-%d"),
                "end_date": end_date.strftime("%Y-%m-%d"),
                "weeks": weeks,
            },
        }
    except Exception as e:
        print(f"Error retrieving readmission metrics: {str(e)}")
        raise


def calculate_readmission_rate(tenant_id: str) -> Dict[str, Any]:
    """
    Calculate hospital readmission rate weekly
    
    Readmission is defined as: patient readmitted within 30 days of discharge
    with same or related diagnosis
    
    Args:
        tenant_id: Hospital tenant identifier
        
    Returns:
        Dictionary containing calculated metrics and generated alerts
    """
    from handler import db_helper, fetch_discharged_patients, check_patient_readmission, generate_readmission_alert
    
    try:
        # Calculate date range (last 7 days)
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=7)
        
        # Fetch discharges in the last 30-37 days (to check for readmissions within 30 days)
        discharge_window_start = end_date - timedelta(days=37)
        discharge_window_end = end_date - timedelta(days=30)
        
        # Get all patients discharged in the window
        discharged_patients = fetch_discharged_patients(
            tenant_id, 
            discharge_window_start.strftime("%Y-%m-%d"),
            discharge_window_end.strftime("%Y-%m-%d")
        )
        
        # Check for readmissions
        readmissions_by_category = {}
        total_discharges_by_category = {}
        
        for patient in discharged_patients:
            patient_id = patient.get("patient_id")
            discharge_date_str = patient.get("discharge_date")
            
            # Parse discharge date and ensure it's timezone-aware
            try:
                discharge_date = datetime.fromisoformat(discharge_date_str.replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                discharge_date = datetime.fromisoformat(discharge_date_str)
            
            # Make timezone-aware if naive
            if discharge_date.tzinfo is None:
                from datetime import timezone
                discharge_date = discharge_date.replace(tzinfo=timezone.utc)
            
            diagnosis_category = patient.get("diagnosis_category", "Unknown")
            
            # Initialize category counters
            if diagnosis_category not in total_discharges_by_category:
                total_discharges_by_category[diagnosis_category] = 0
                readmissions_by_category[diagnosis_category] = 0
            
            total_discharges_by_category[diagnosis_category] += 1
            
            # Check if patient was readmitted within 30 days
            readmission_window_end = discharge_date + timedelta(days=30)
            
            if check_patient_readmission(tenant_id, patient_id, discharge_date, readmission_window_end, diagnosis_category):
                readmissions_by_category[diagnosis_category] += 1
        
        # Calculate rates by category
        rates_by_category = {}
        high_rate_categories = []
        
        for category, total in total_discharges_by_category.items():
            if total > 0:
                rate = (readmissions_by_category[category] / total) * 100
                rates_by_category[category] = {
                    "rate": round(rate, 2),
                    "readmissions": readmissions_by_category[category],
                    "total_discharges": total,
                }
                
                # Check if rate exceeds 15%
                if rate > 15.0:
                    high_rate_categories.append({
                        "category": category,
                        "rate": round(rate, 2),
                        "readmissions": readmissions_by_category[category],
                        "total_discharges": total,
                    })
        
        # Calculate overall rate
        total_readmissions = sum(readmissions_by_category.values())
        total_discharges = sum(total_discharges_by_category.values())
        overall_rate = (total_readmissions / total_discharges * 100) if total_discharges > 0 else 0.0
        
        # Store metrics in DynamoDB
        metric_id = str(uuid.uuid4())
        metric_date = end_date.strftime("%Y-%m-%d")
        
        metric_item = {
            "PK": f"TENANT#{tenant_id}#READMISSION_METRIC#{metric_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#READMISSION_METRICS",
            "GSI1SK": f"DATE#{metric_date}",
            "metric_id": metric_id,
            "tenant_id": tenant_id,
            "calculation_date": metric_date,
            "overall_rate": Decimal(str(round(overall_rate, 2))),
            "total_readmissions": total_readmissions,
            "total_discharges": total_discharges,
            "rates_by_category": rates_by_category,
            "high_rate_categories": high_rate_categories,
            "created_at": datetime.utcnow().isoformat(),
        }
        
        db_helper.put_item(metric_item)
        
        # Generate alerts for high readmission rates
        alerts_generated = []
        for category_data in high_rate_categories:
            alert = generate_readmission_alert(
                tenant_id,
                category_data["category"],
                category_data["rate"],
                category_data["readmissions"],
                category_data["total_discharges"]
            )
            alerts_generated.append(alert)
        
        return {
            "metric_id": metric_id,
            "calculation_date": metric_date,
            "overall_rate": round(overall_rate, 2),
            "total_readmissions": total_readmissions,
            "total_discharges": total_discharges,
            "rates_by_category": rates_by_category,
            "high_rate_categories": high_rate_categories,
            "alerts_generated": len(alerts_generated),
        }
    except Exception as e:
        print(f"Error calculating readmission rate: {str(e)}")
        raise


def fetch_discharged_patients(tenant_id: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
    """
    Fetch patients discharged within the specified date range
    
    Args:
        tenant_id: Hospital tenant identifier
        start_date: Start date (ISO format or YYYY-MM-DD)
        end_date: End date (ISO format or YYYY-MM-DD)
        
    Returns:
        List of discharged patient records
    """
    from handler import db_helper
    from datetime import timezone
    
    try:
        # Query patients with discharge dates in the range
        # Using GSI2 for date-based queries
        discharged_patients = db_helper.query_gsi2(
            tenant_id=tenant_id,
            gsi2pk=f"TENANT#{tenant_id}#DISCHARGES",
            gsi2sk_begins_with="DATE#",
        )
        
        # Parse start and end dates
        try:
            start_dt = datetime.fromisoformat(start_date)
        except ValueError:
            # Handle YYYY-MM-DD format
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        
        try:
            end_dt = datetime.fromisoformat(end_date)
        except ValueError:
            # Handle YYYY-MM-DD format
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        # Make timezone-aware if naive
        if start_dt.tzinfo is None:
            start_dt = start_dt.replace(tzinfo=timezone.utc)
        if end_dt.tzinfo is None:
            end_dt = end_dt.replace(tzinfo=timezone.utc)
        
        filtered_patients = []
        for patient in discharged_patients:
            discharge_date_str = patient.get("discharge_date", "")
            if discharge_date_str:
                # Handle both timezone-aware and naive ISO strings
                if "Z" in discharge_date_str or "+" in discharge_date_str or discharge_date_str.endswith("00:00"):
                    discharge_dt = datetime.fromisoformat(discharge_date_str.replace("Z", "+00:00"))
                else:
                    # Timezone-naive string
                    discharge_dt = datetime.fromisoformat(discharge_date_str)
                    if discharge_dt.tzinfo is None:
                        discharge_dt = discharge_dt.replace(tzinfo=timezone.utc)
                
                if start_dt <= discharge_dt <= end_dt:
                    filtered_patients.append(patient)
        
        return filtered_patients
    except Exception as e:
        print(f"Error fetching discharged patients: {str(e)}")
        return []


def check_patient_readmission(
    tenant_id: str,
    patient_id: str,
    discharge_date: datetime,
    readmission_window_end: datetime,
    original_diagnosis_category: str
) -> bool:
    """
    Check if a patient was readmitted within 30 days with same or related diagnosis
    
    Args:
        tenant_id: Hospital tenant identifier
        patient_id: Patient identifier
        discharge_date: Original discharge date
        readmission_window_end: End of 30-day readmission window
        original_diagnosis_category: Original diagnosis category
        
    Returns:
        True if patient was readmitted, False otherwise
    """
    from handler import db_helper, is_related_diagnosis
    from datetime import timezone
    
    try:
        # Ensure discharge_date and readmission_window_end are timezone-aware
        if discharge_date.tzinfo is None:
            discharge_date = discharge_date.replace(tzinfo=timezone.utc)
        if readmission_window_end.tzinfo is None:
            readmission_window_end = readmission_window_end.replace(tzinfo=timezone.utc)
        
        # Query patient admissions after discharge date
        pk = f"TENANT#{tenant_id}#PATIENT#{patient_id}"
        
        admissions = db_helper.query_items(
            pk=pk,
            sk_begins_with="ADMISSION#",
        )
        
        # Check for readmissions within window
        for admission in admissions:
            admission_date_str = admission.get("admission_date", "")
            if admission_date_str:
                # Handle both timezone-aware and naive ISO strings
                if "Z" in admission_date_str or "+" in admission_date_str or admission_date_str.endswith("00:00"):
                    admission_dt = datetime.fromisoformat(admission_date_str.replace("Z", "+00:00"))
                else:
                    # Timezone-naive string
                    admission_dt = datetime.fromisoformat(admission_date_str)
                    if admission_dt.tzinfo is None:
                        admission_dt = admission_dt.replace(tzinfo=timezone.utc)
                
                # Check if admission is within readmission window
                if discharge_date < admission_dt <= readmission_window_end:
                    # Check if diagnosis is same or related
                    admission_diagnosis = admission.get("diagnosis_category", "Unknown")
                    if is_related_diagnosis(original_diagnosis_category, admission_diagnosis):
                        return True
        
        return False
    except Exception as e:
        print(f"Error checking patient readmission: {str(e)}")
        return False


def is_related_diagnosis(diagnosis1: str, diagnosis2: str) -> bool:
    """
    Check if two diagnoses are the same or related
    
    Args:
        diagnosis1: First diagnosis category
        diagnosis2: Second diagnosis category
        
    Returns:
        True if diagnoses are same or related
    """
    # Exact match
    if diagnosis1 == diagnosis2:
        return True
    
    # Define related diagnosis groups
    related_groups = [
        {"Cardiovascular", "Heart Disease", "Hypertension", "Cardiac"},
        {"Respiratory", "Pneumonia", "COPD", "Asthma"},
        {"Diabetes", "Endocrine", "Metabolic"},
        {"Neurological", "Stroke", "Seizure"},
        {"Gastrointestinal", "Digestive", "GI"},
        {"Renal", "Kidney", "Urinary"},
        {"Infectious", "Sepsis", "Infection"},
    ]
    
    # Check if both diagnoses are in the same related group
    for group in related_groups:
        if diagnosis1 in group and diagnosis2 in group:
            return True
    
    return False


def identify_high_readmission_categories(tenant_id: str) -> List[Dict[str, Any]]:
    """
    Identify diagnosis categories with highest readmission rates
    
    Args:
        tenant_id: Hospital tenant identifier
        
    Returns:
        List of categories sorted by readmission rate (highest first)
    """
    from handler import db_helper
    
    try:
        # Get latest readmission metrics
        metrics = db_helper.query_gsi1(
            tenant_id=tenant_id,
            gsi1pk=f"TENANT#{tenant_id}#READMISSION_METRICS",
            gsi1sk_begins_with="DATE#",
        )
        
        if not metrics:
            return []
        
        # Get most recent metric
        latest_metric = sorted(metrics, key=lambda x: x.get("calculation_date", ""), reverse=True)[0]
        
        # Extract rates by category
        rates_by_category = latest_metric.get("rates_by_category", {})
        
        # Convert to list and sort by rate
        categories = []
        for category, data in rates_by_category.items():
            categories.append({
                "category": category,
                "rate": float(data.get("rate", 0)),
                "readmissions": data.get("readmissions", 0),
                "total_discharges": data.get("total_discharges", 0),
            })
        
        # Sort by rate (highest first)
        categories.sort(key=lambda x: x["rate"], reverse=True)
        
        return categories
    except Exception as e:
        print(f"Error identifying high readmission categories: {str(e)}")
        return []


def generate_readmission_alert(
    tenant_id: str,
    category: str,
    rate: float,
    readmissions: int,
    total_discharges: int
) -> Dict[str, Any]:
    """
    Generate alert when readmission rate exceeds 15% for a diagnosis category
    
    Args:
        tenant_id: Hospital tenant identifier
        category: Diagnosis category
        rate: Readmission rate percentage
        readmissions: Number of readmissions
        total_discharges: Total discharges in category
        
    Returns:
        Generated alert dictionary
    """
    from handler import store_anomaly, send_readmission_alert, get_readmission_recommendations
    
    try:
        anomaly_id = str(uuid.uuid4())
        current_time = datetime.utcnow().isoformat()
        
        # Determine severity based on rate
        if rate >= 30:
            severity = "Critical"
        elif rate >= 25:
            severity = "High"
        elif rate >= 20:
            severity = "Medium"
        else:
            severity = "Low"
        
        # Get recommendations
        recommendations = get_readmission_recommendations(category, rate)
        
        # Create anomaly record
        anomaly = {
            "PK": f"TENANT#{tenant_id}#ANOMALY#{anomaly_id}",
            "SK": "METADATA",
            "GSI1PK": f"TENANT#{tenant_id}#ANOMALIES",
            "GSI1SK": f"TYPE#readmission#DATE#{current_time}",
            "GSI3PK": f"TENANT#{tenant_id}#ANOMALIES",
            "GSI3SK": f"STATUS#Open#DATE#{current_time}",
            "anomaly_id": anomaly_id,
            "tenant_id": tenant_id,
            "anomaly_type": "readmission",
            "severity": severity,
            "description": f"High readmission rate detected for {category}: {rate}%",
            "affected_resource": category,
            "metric_value": Decimal(str(rate)),
            "baseline_value": Decimal("15.0"),
            "deviation_percentage": Decimal(str(round((rate - 15.0) / 15.0 * 100, 2))),
            "readmissions": readmissions,
            "total_discharges": total_discharges,
            "recommendations": recommendations,
            "status": "Open",
            "detected_at": current_time,
        }
        
        # Store anomaly
        store_anomaly(anomaly)
        
        # Send notification for critical alerts
        if severity in ["Critical", "High"]:
            send_readmission_alert(tenant_id, anomaly)
        
        print(f"Generated readmission alert for {category}: {rate}%")
        
        return anomaly
    except Exception as e:
        print(f"Error generating readmission alert: {str(e)}")
        raise


def get_readmission_recommendations(category: str, rate: float) -> List[str]:
    """
    Provide recommendations for reducing readmissions
    
    Args:
        category: Diagnosis category
        rate: Current readmission rate
        
    Returns:
        List of actionable recommendations
    """
    recommendations = [
        "Review discharge planning protocols for this diagnosis category",
        "Implement enhanced patient education before discharge",
        "Schedule follow-up appointments within 7 days of discharge",
        "Ensure medication reconciliation is completed at discharge",
    ]
    
    # Category-specific recommendations
    category_recommendations = {
        "Cardiovascular": [
            "Provide heart failure management education",
            "Ensure cardiology follow-up is scheduled",
            "Review medication adherence strategies",
        ],
        "Heart Disease": [
            "Provide heart failure management education",
            "Ensure cardiology follow-up is scheduled",
            "Review medication adherence strategies",
        ],
        "Respiratory": [
            "Provide inhaler technique training",
            "Ensure pulmonology follow-up for COPD patients",
            "Review home oxygen therapy needs",
        ],
        "Diabetes": [
            "Provide diabetes self-management education",
            "Ensure endocrinology follow-up is scheduled",
            "Review blood glucose monitoring plan",
        ],
        "Pneumonia": [
            "Ensure completion of antibiotic course",
            "Schedule chest X-ray follow-up",
            "Review respiratory therapy needs",
        ],
    }
    
    # Add category-specific recommendations
    for key, specific_recs in category_recommendations.items():
        if key.lower() in category.lower():
            recommendations.extend(specific_recs)
            break
    
    # Add severity-based recommendations
    if rate >= 25:
        recommendations.extend([
            "Conduct root cause analysis for recent readmissions",
            "Consider implementing transitional care program",
            "Review discharge criteria for this diagnosis category",
        ])
    
    if rate >= 30:
        recommendations.extend([
            "Immediate review of all recent cases required",
            "Consider consulting with quality improvement team",
            "Implement daily post-discharge phone calls for 7 days",
        ])
    
    return recommendations


def send_readmission_alert(tenant_id: str, anomaly: Dict[str, Any]):
    """
    Send notification for readmission alert
    
    Args:
        tenant_id: Hospital tenant identifier
        anomaly: Anomaly record
    """
    try:
        # In production, this would send email/SMS via SNS
        # For now, just log the alert
        print(f"ALERT: Readmission rate alert for tenant {tenant_id}")
        print(f"Category: {anomaly.get('affected_resource')}")
        print(f"Rate: {anomaly.get('metric_value')}%")
        print(f"Severity: {anomaly.get('severity')}")
        print(f"Recommendations: {anomaly.get('recommendations')}")
    except Exception as e:
        print(f"Error sending readmission alert: {str(e)}")


def track_readmission_trends(tenant_id: str, metrics: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Track readmission rate trends over time
    
    Args:
        tenant_id: Hospital tenant identifier
        metrics: List of readmission metrics
        
    Returns:
        Dictionary containing trend analysis
    """
    try:
        if not metrics:
            return {
                "trend": "insufficient_data",
                "change_percentage": 0.0,
                "direction": "stable",
            }
        
        # Sort metrics by date
        sorted_metrics = sorted(metrics, key=lambda x: x.get("calculation_date", ""))
        
        if len(sorted_metrics) < 2:
            return {
                "trend": "insufficient_data",
                "change_percentage": 0.0,
                "direction": "stable",
            }
        
        # Calculate trend
        rates = [float(m.get("overall_rate", 0)) for m in sorted_metrics]
        
        # Compare most recent to oldest
        oldest_rate = rates[0]
        newest_rate = rates[-1]
        
        if oldest_rate == 0:
            change_percentage = 0.0
        else:
            change_percentage = ((newest_rate - oldest_rate) / oldest_rate) * 100
        
        # Determine direction
        if change_percentage > 5:
            direction = "increasing"
            trend = "worsening"
        elif change_percentage < -5:
            direction = "decreasing"
            trend = "improving"
        else:
            direction = "stable"
            trend = "stable"
        
        # Calculate average rate
        avg_rate = sum(rates) / len(rates)
        
        return {
            "trend": trend,
            "direction": direction,
            "change_percentage": round(change_percentage, 2),
            "oldest_rate": round(oldest_rate, 2),
            "newest_rate": round(newest_rate, 2),
            "average_rate": round(avg_rate, 2),
            "data_points": len(rates),
        }
    except Exception as e:
        print(f"Error tracking readmission trends: {str(e)}")
        return {
            "trend": "error",
            "change_percentage": 0.0,
            "direction": "unknown",
        }
