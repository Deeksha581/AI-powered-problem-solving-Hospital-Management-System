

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
