"""Security and Encryption Stack for Hospital Management System"""
from aws_cdk import (
    Stack,
    RemovalPolicy,
    Duration,
    aws_kms as kms,
    aws_iam as iam,
    aws_cloudwatch as cloudwatch,
    aws_logs as logs,
    aws_events as events,
    aws_events_targets as targets,
    aws_sns as sns,
)
from constructs import Construct


class SecurityStack(Stack):
    """Stack for centralized security and encryption management"""

    def __init__(self, scope: Construct, construct_id: str, env_name: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Get environment-specific configuration
        env_config = self.node.try_get_context("environments").get(env_name, {})

        # Create SNS topic for security alerts
        self.security_alerts_topic = sns.Topic(
            self,
            "SecurityAlertsTopic",
            topic_name=f"HospitalManagement-SecurityAlerts-{env_name}",
            display_name="Security Alerts for Hospital Management System",
        )

        # Create CloudWatch Log Group for KMS key usage
        self.kms_usage_log_group = logs.LogGroup(
            self,
            "KMSUsageLogGroup",
            log_group_name=f"/aws/kms/HospitalManagement-{env_name}",
            retention=logs.RetentionDays.ONE_YEAR,
            removal_policy=RemovalPolicy.RETAIN if env_name == "prod" else RemovalPolicy.DESTROY,
        )

        # Create master KMS key for application-wide encryption
        self.master_kms_key = kms.Key(
            self,
            "MasterEncryptionKey",
            description=f"Master KMS key for Hospital Management System - {env_name}",
            enable_key_rotation=True,  # Annual automatic key rotation
            removal_policy=RemovalPolicy.RETAIN if env_name == "prod" else RemovalPolicy.DESTROY,
            alias=f"alias/hospital-management-master-{env_name}",
        )

        # Add key policy for least privilege access
        self.master_kms_key.add_to_resource_policy(
            iam.PolicyStatement(
                sid="Enable IAM User Permissions",
                effect=iam.Effect.ALLOW,
                principals=[iam.AccountRootPrincipal()],
                actions=["kms:*"],
                resources=["*"],
            )
        )

        # Allow DynamoDB service to use the key
        self.master_kms_key.add_to_resource_policy(
            iam.PolicyStatement(
                sid="Allow DynamoDB Service",
                effect=iam.Effect.ALLOW,
                principals=[iam.ServicePrincipal("dynamodb.amazonaws.com")],
                actions=[
                    "kms:Encrypt",
                    "kms:Decrypt",
                    "kms:ReEncrypt*",
                    "kms:GenerateDataKey*",
                    "kms:CreateGrant",
                    "kms:DescribeKey",
                ],
                resources=["*"],
                conditions={
                    "StringEquals": {
                        "kms:ViaService": f"dynamodb.{self.region}.amazonaws.com"
                    }
                }
            )
        )

        # Allow S3 service to use the key
        self.master_kms_key.add_to_resource_policy(
            iam.PolicyStatement(
                sid="Allow S3 Service",
                effect=iam.Effect.ALLOW,
                principals=[iam.ServicePrincipal("s3.amazonaws.com")],
                actions=[
                    "kms:Encrypt",
                    "kms:Decrypt",
                    "kms:ReEncrypt*",
                    "kms:GenerateDataKey*",
                    "kms:CreateGrant",
                    "kms:DescribeKey",
                ],
                resources=["*"],
                conditions={
                    "StringEquals": {
                        "kms:ViaService": f"s3.{self.region}.amazonaws.com"
                    }
                }
            )
        )

        # Allow Lambda service to use the key
        self.master_kms_key.add_to_resource_policy(
            iam.PolicyStatement(
                sid="Allow Lambda Service",
                effect=iam.Effect.ALLOW,
                principals=[iam.ServicePrincipal("lambda.amazonaws.com")],
                actions=[
                    "kms:Decrypt",
                    "kms:DescribeKey",
                ],
                resources=["*"],
            )
        )

        # Allow CloudWatch Logs to use the key
        self.master_kms_key.add_to_resource_policy(
            iam.PolicyStatement(
                sid="Allow CloudWatch Logs",
                effect=iam.Effect.ALLOW,
                principals=[iam.ServicePrincipal(f"logs.{self.region}.amazonaws.com")],
                actions=[
                    "kms:Encrypt",
                    "kms:Decrypt",
                    "kms:ReEncrypt*",
                    "kms:GenerateDataKey*",
                    "kms:CreateGrant",
                    "kms:DescribeKey",
                ],
                resources=["*"],
                conditions={
                    "ArnLike": {
                        "kms:EncryptionContext:aws:logs:arn": f"arn:aws:logs:{self.region}:{self.account}:*"
                    }
                }
            )
        )

        # Create CloudWatch alarms for KMS key usage monitoring
        # Alarm for excessive key usage (potential security issue)
        self.key_usage_alarm = cloudwatch.Alarm(
            self,
            "KMSKeyUsageAlarm",
            alarm_name=f"HospitalManagement-KMS-HighUsage-{env_name}",
            alarm_description="Alert when KMS key usage is unusually high",
            metric=cloudwatch.Metric(
                namespace="AWS/KMS",
                metric_name="NumberOfDecryptOperations",
                dimensions_map={"KeyId": self.master_kms_key.key_id},
                statistic="Sum",
                period=Duration.minutes(5),
            ),
            threshold=10000,  # Adjust based on expected usage
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
        )

        # Add SNS action to alarm
        self.key_usage_alarm.add_alarm_action(
            cloudwatch.SnsAction(self.security_alerts_topic)
        )

        # Alarm for KMS key errors
        self.key_error_alarm = cloudwatch.Alarm(
            self,
            "KMSKeyErrorAlarm",
            alarm_name=f"HospitalManagement-KMS-Errors-{env_name}",
            alarm_description="Alert when KMS key operations fail",
            metric=cloudwatch.Metric(
                namespace="AWS/KMS",
                metric_name="UserErrorCount",
                dimensions_map={"KeyId": self.master_kms_key.key_id},
                statistic="Sum",
                period=Duration.minutes(5),
            ),
            threshold=10,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
        )

        # Add SNS action to error alarm
        self.key_error_alarm.add_alarm_action(
            cloudwatch.SnsAction(self.security_alerts_topic)
        )

        # Create CloudWatch dashboard for encryption monitoring
        self.encryption_dashboard = cloudwatch.Dashboard(
            self,
            "EncryptionDashboard",
            dashboard_name=f"HospitalManagement-Encryption-{env_name}",
        )

        # Add widgets to dashboard
        self.encryption_dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="KMS Key Usage - Decrypt Operations",
                left=[
                    cloudwatch.Metric(
                        namespace="AWS/KMS",
                        metric_name="NumberOfDecryptOperations",
                        dimensions_map={"KeyId": self.master_kms_key.key_id},
                        statistic="Sum",
                        period=Duration.minutes(5),
                    )
                ],
                width=12,
            ),
            cloudwatch.GraphWidget(
                title="KMS Key Usage - Encrypt Operations",
                left=[
                    cloudwatch.Metric(
                        namespace="AWS/KMS",
                        metric_name="NumberOfEncryptOperations",
                        dimensions_map={"KeyId": self.master_kms_key.key_id},
                        statistic="Sum",
                        period=Duration.minutes(5),
                    )
                ],
                width=12,
            ),
        )

        self.encryption_dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="KMS Key Errors",
                left=[
                    cloudwatch.Metric(
                        namespace="AWS/KMS",
                        metric_name="UserErrorCount",
                        dimensions_map={"KeyId": self.master_kms_key.key_id},
                        statistic="Sum",
                        period=Duration.minutes(5),
                        color=cloudwatch.Color.RED,
                    )
                ],
                width=12,
            ),
            cloudwatch.SingleValueWidget(
                title="Key Rotation Status",
                metrics=[
                    cloudwatch.Metric(
                        namespace="AWS/KMS",
                        metric_name="KeyRotation",
                        dimensions_map={"KeyId": self.master_kms_key.key_id},
                        statistic="Average",
                        period=Duration.days(1),
                    )
                ],
                width=12,
            ),
        )

        # Create EventBridge rule to log all KMS key usage to CloudWatch
        # This is done via CloudTrail integration
        kms_usage_rule = events.Rule(
            self,
            "KMSUsageLoggingRule",
            rule_name=f"HospitalManagement-KMS-Usage-{env_name}",
            description="Log all KMS key usage to CloudWatch",
            event_pattern=events.EventPattern(
                source=["aws.kms"],
                detail_type=["AWS API Call via CloudTrail"],
                detail={
                    "eventSource": ["kms.amazonaws.com"],
                    "eventName": [
                        "Encrypt",
                        "Decrypt",
                        "GenerateDataKey",
                        "ReEncrypt",
                        "CreateGrant",
                    ],
                    "resources": {
                        "ARN": [self.master_kms_key.key_arn]
                    }
                }
            ),
        )

        # Add CloudWatch Logs as target for KMS usage events
        kms_usage_rule.add_target(
            targets.CloudWatchLogGroup(self.kms_usage_log_group)
        )

        # Output key ARN for reference
        self.master_key_arn = self.master_kms_key.key_arn
        self.master_key_id = self.master_kms_key.key_id
