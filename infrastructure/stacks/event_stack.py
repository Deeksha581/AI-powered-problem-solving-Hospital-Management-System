"""EventBridge and SQS Stack for Hospital Management System"""
from aws_cdk import (
    Stack,
    Duration,
    aws_events as events,
    aws_events_targets as targets,
    aws_sqs as sqs,
    aws_kms as kms,
)
from constructs import Construct


class EventStack(Stack):
    """Stack for EventBridge rules, SQS queues, and scheduled Lambda jobs."""

    def __init__(self, scope: Construct, construct_id: str, env_name: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # KMS key for SQS encryption
        self.kms_key = kms.Key(
            self,
            "EventEncryptionKey",
            description=f"KMS key for SQS encryption - {env_name}",
            enable_key_rotation=True,
        )

        # Custom EventBridge event bus
        self.event_bus = events.EventBus(
            self,
            "HospitalEventBus",
            event_bus_name=f"HospitalManagement-{env_name}",
        )

        # ── SQS Queues ────────────────────────────────────────────────────────

        # Dead Letter Queue for failed events
        self.dlq = sqs.Queue(
            self,
            "EventDLQ",
            queue_name=f"HospitalManagement-DLQ-{env_name}",
            encryption=sqs.QueueEncryption.KMS,
            encryption_master_key=self.kms_key,
            retention_period=Duration.days(14),
        )

        # User events queue
        self.user_events_queue = sqs.Queue(
            self,
            "UserEventsQueue",
            queue_name=f"HospitalManagement-UserEvents-{env_name}",
            encryption=sqs.QueueEncryption.KMS,
            encryption_master_key=self.kms_key,
            visibility_timeout=Duration.seconds(300),
            dead_letter_queue=sqs.DeadLetterQueue(max_receive_count=3, queue=self.dlq),
        )

        # Patient events queue
        self.patient_events_queue = sqs.Queue(
            self,
            "PatientEventsQueue",
            queue_name=f"HospitalManagement-PatientEvents-{env_name}",
            encryption=sqs.QueueEncryption.KMS,
            encryption_master_key=self.kms_key,
            visibility_timeout=Duration.seconds(300),
            dead_letter_queue=sqs.DeadLetterQueue(max_receive_count=3, queue=self.dlq),
        )

        # Billing events queue
        self.billing_events_queue = sqs.Queue(
            self,
            "BillingEventsQueue",
            queue_name=f"HospitalManagement-BillingEvents-{env_name}",
            encryption=sqs.QueueEncryption.KMS,
            encryption_master_key=self.kms_key,
            visibility_timeout=Duration.seconds(300),
            dead_letter_queue=sqs.DeadLetterQueue(max_receive_count=3, queue=self.dlq),
        )

        # Inventory events queue
        self.inventory_events_queue = sqs.Queue(
            self,
            "InventoryEventsQueue",
            queue_name=f"HospitalManagement-InventoryEvents-{env_name}",
            encryption=sqs.QueueEncryption.KMS,
            encryption_master_key=self.kms_key,
            visibility_timeout=Duration.seconds(300),
            dead_letter_queue=sqs.DeadLetterQueue(max_receive_count=3, queue=self.dlq),
        )

        # AI events queue (longer visibility timeout for AI processing)
        self.ai_events_queue = sqs.Queue(
            self,
            "AIEventsQueue",
            queue_name=f"HospitalManagement-AIEvents-{env_name}",
            encryption=sqs.QueueEncryption.KMS,
            encryption_master_key=self.kms_key,
            visibility_timeout=Duration.seconds(600),
            dead_letter_queue=sqs.DeadLetterQueue(max_receive_count=3, queue=self.dlq),
        )

        # System events queue
        self.system_events_queue = sqs.Queue(
            self,
            "SystemEventsQueue",
            queue_name=f"HospitalManagement-SystemEvents-{env_name}",
            encryption=sqs.QueueEncryption.KMS,
            encryption_master_key=self.kms_key,
            visibility_timeout=Duration.seconds(300),
            dead_letter_queue=sqs.DeadLetterQueue(max_receive_count=3, queue=self.dlq),
        )

        # ── EventBridge rules: event-pattern → SQS targets ───────────────────

        # Claim status changes → billing queue
        self.claim_status_change_rule = events.Rule(
            self,
            "ClaimStatusChangeRule",
            rule_name=f"HospitalManagement-ClaimStatusChange-{env_name}",
            description="Route claim status change events to billing SQS queue",
            event_bus=self.event_bus,
            event_pattern=events.EventPattern(
                source=["hospital.billing"],
                detail_type=["claim.status.changed"],
            ),
            enabled=True,
        )
        self.claim_status_change_rule.add_target(
            targets.SqsQueue(self.billing_events_queue, dead_letter_queue=self.dlq)
        )

        # User events → user queue
        self.user_events_rule = events.Rule(
            self,
            "UserEventsRule",
            rule_name=f"HospitalManagement-UserEvents-{env_name}",
            description="Route user events to SQS queue",
            event_bus=self.event_bus,
            event_pattern=events.EventPattern(
                source=["hospital.auth", "hospital.admin"],
                detail_type=["user.created", "user.updated", "user.deleted", "user.login"],
            ),
            enabled=True,
        )
        self.user_events_rule.add_target(
            targets.SqsQueue(self.user_events_queue, dead_letter_queue=self.dlq)
        )

        # Patient events → patient queue
        self.patient_events_rule = events.Rule(
            self,
            "PatientEventsRule",
            rule_name=f"HospitalManagement-PatientEvents-{env_name}",
            description="Route patient events to SQS queue",
            event_bus=self.event_bus,
            event_pattern=events.EventPattern(
                source=["hospital.doctor"],
                detail_type=["patient.admitted", "patient.discharged", "patient.updated", "treatment.created"],
            ),
            enabled=True,
        )
        self.patient_events_rule.add_target(
            targets.SqsQueue(self.patient_events_queue, dead_letter_queue=self.dlq)
        )

        # Inventory events → inventory queue
        self.inventory_events_rule = events.Rule(
            self,
            "InventoryEventsRule",
            rule_name=f"HospitalManagement-InventoryEvents-{env_name}",
            description="Route inventory events to SQS queue",
            event_bus=self.event_bus,
            event_pattern=events.EventPattern(
                source=["hospital.inventory"],
                detail_type=["stock.low", "stock.added", "stock.consumed", "item.expiring"],
            ),
            enabled=True,
        )
        self.inventory_events_rule.add_target(
            targets.SqsQueue(self.inventory_events_queue, dead_letter_queue=self.dlq)
        )

        # AI events → AI queue
        self.ai_events_rule = events.Rule(
            self,
            "AIEventsRule",
            rule_name=f"HospitalManagement-AIEvents-{env_name}",
            description="Route AI events to SQS queue",
            event_bus=self.event_bus,
            event_pattern=events.EventPattern(
                source=["hospital.ai"],
                detail_type=["prediction.requested", "anomaly.detected", "recommendation.generated"],
            ),
            enabled=True,
        )
        self.ai_events_rule.add_target(
            targets.SqsQueue(self.ai_events_queue, dead_letter_queue=self.dlq)
        )

        # System events → system queue
        self.system_events_rule = events.Rule(
            self,
            "SystemEventsRule",
            rule_name=f"HospitalManagement-SystemEvents-{env_name}",
            description="Route system events to SQS queue",
            event_bus=self.event_bus,
            event_pattern=events.EventPattern(
                source=["hospital.system"],
                detail_type=["backup.completed", "backup.failed", "config.changed", "alert.triggered"],
            ),
            enabled=True,
        )
        self.system_events_rule.add_target(
            targets.SqsQueue(self.system_events_queue, dead_letter_queue=self.dlq)
        )

        # ── Scheduled EventBridge rules ───────────────────────────────────────
        # Lambda targets are wired via add_lambda_targets() called from app.py

        # KPI refresh every 5 minutes
        self.kpi_refresh_rule = events.Rule(
            self,
            "KPIRefreshRule",
            rule_name=f"HospitalManagement-KPIRefresh-{env_name}",
            description="Refresh KPI cache every 5 minutes",
            schedule=events.Schedule.rate(Duration.minutes(5)),
            enabled=True,
        )

        # AI predictions daily at 6 AM UTC
        self.ai_predictions_rule = events.Rule(
            self,
            "AIPredictionsRule",
            rule_name=f"HospitalManagement-AIPredictions-{env_name}",
            description="Run AI predictions daily at 6 AM UTC",
            schedule=events.Schedule.cron(hour="6", minute="0"),
            enabled=True,
        )

        # Inventory expiry checks daily at midnight UTC
        self.expiry_check_rule = events.Rule(
            self,
            "ExpiryCheckRule",
            rule_name=f"HospitalManagement-ExpiryCheck-{env_name}",
            description="Check inventory expiry daily at midnight UTC",
            schedule=events.Schedule.cron(hour="0", minute="0"),
            enabled=True,
        )

        # Weekly report generation every Monday at 8 AM UTC
        self.weekly_report_rule = events.Rule(
            self,
            "WeeklyReportRule",
            rule_name=f"HospitalManagement-WeeklyReport-{env_name}",
            description="Generate weekly reports every Monday at 8 AM UTC",
            schedule=events.Schedule.cron(hour="8", minute="0", week_day="MON"),
            enabled=True,
        )

        # Monthly report generation on the 1st of each month at 8 AM UTC
        self.monthly_report_rule = events.Rule(
            self,
            "MonthlyReportRule",
            rule_name=f"HospitalManagement-MonthlyReport-{env_name}",
            description="Generate monthly reports on the 1st of each month at 8 AM UTC",
            schedule=events.Schedule.cron(hour="8", minute="0", day="1"),
            enabled=True,
        )

    def add_lambda_targets(self, api_stack) -> None:
        """Wire Lambda functions from ApiStack as targets for scheduled EventBridge rules.

        Called from app.py after both EventStack and ApiStack are instantiated.
        """
        # KPI refresh every 5 minutes → dedicated KPI refresh Lambda
        self.kpi_refresh_rule.add_target(
            targets.LambdaFunction(api_stack.kpi_refresh_fn)
        )

        # Daily AI predictions at 6 AM → AI Lambda
        self.ai_predictions_rule.add_target(
            targets.LambdaFunction(api_stack.ai_fn)
        )

        # Midnight expiry checks → Inventory Lambda
        self.expiry_check_rule.add_target(
            targets.LambdaFunction(api_stack.inventory_fn)
        )

        # Weekly reports (Monday 8 AM) → Admin Lambda
        self.weekly_report_rule.add_target(
            targets.LambdaFunction(api_stack.admin_fn)
        )

        # Monthly reports (1st of month 8 AM) → Admin Lambda
        self.monthly_report_rule.add_target(
            targets.LambdaFunction(api_stack.admin_fn)
        )
