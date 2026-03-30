"""Backup and Recovery Stack for Hospital Management System"""
from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    aws_lambda as lambda_,
    aws_events as events,
    aws_events_targets as targets,
    aws_iam as iam,
    aws_logs as logs,
    aws_s3 as s3,
)
from constructs import Construct


class BackupStack(Stack):
    """Stack for backup automation and disaster recovery"""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        env_name: str,
        database_stack,
        storage_stack,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Get environment-specific configuration
        env_config = self.node.try_get_context("environments").get(env_name, {})

        # Create CloudWatch Log Group for backup test results
        self.backup_test_log_group = logs.LogGroup(
            self,
            "BackupTestLogGroup",
            log_group_name=f"/aws/lambda/backup-test-{env_name}",
            retention=logs.RetentionDays.ONE_YEAR,
            removal_policy=RemovalPolicy.RETAIN if env_name == "prod" else RemovalPolicy.DESTROY,
        )

        # Create IAM role for backup Lambda functions
        backup_lambda_role = iam.Role(
            self,
            "BackupLambdaRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AWSLambdaBasicExecutionRole"
                )
            ],
        )

        # Grant DynamoDB backup permissions
        backup_lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "dynamodb:CreateBackup",
                    "dynamodb:DeleteBackup",
                    "dynamodb:ListBackups",
                    "dynamodb:DescribeBackup",
                    "dynamodb:DescribeContinuousBackups",
                    "dynamodb:RestoreTableFromBackup",
                    "dynamodb:DescribeTable",
                    "dynamodb:DeleteTable",
                    "dynamodb:Scan",
                ],
                resources=[
                    database_stack.table.table_arn,
                    database_stack.audit_table.table_arn,
                    f"arn:aws:dynamodb:{self.region}:{self.account}:table/BackupTest-*",
                ],
            )
        )

        # Grant KMS permissions for backup encryption
        # Note: DynamoDB backups automatically inherit encryption from source table
        # The KMS key used for the source table is also used for backups
        backup_lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "kms:Decrypt",
                    "kms:DescribeKey",
                    "kms:CreateGrant",
                ],
                resources=[
                    database_stack.kms_key.key_arn,
                ],
            )
        )

        # Grant S3 replication check permissions
        backup_lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "s3:GetReplicationConfiguration",
                    "s3:ListBucket",
                ],
                resources=[
                    storage_stack.documents_bucket.bucket_arn,
                    f"{storage_stack.documents_bucket.bucket_arn}/*",
                ],
            )
        )

        # Grant CloudWatch permissions
        backup_lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "cloudwatch:PutMetricData",
                    "logs:CreateLogStream",
                    "logs:PutLogEvents",
                ],
                resources=["*"],
            )
        )

        # Backup Automation Lambda Function
        self.backup_lambda = lambda_.Function(
            self,
            "BackupAutomationFunction",
            function_name=f"HospitalManagement-BackupAutomation-{env_name}",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("lambda/functions/backup"),
            timeout=Duration.minutes(15),
            memory_size=512,
            role=backup_lambda_role,
            environment={
                "TABLE_NAME": database_stack.table.table_name,
                "AUDIT_TABLE_NAME": database_stack.audit_table.table_name,
                "BACKUP_RETENTION_DAYS": "30",
                "MONTHLY_BACKUP_RETENTION_DAYS": "365",
            },
            description="Automates DynamoDB backups and manages retention policies",
        )

        # Backup Testing Lambda Function
        self.backup_test_lambda = lambda_.Function(
            self,
            "BackupTestFunction",
            function_name=f"HospitalManagement-BackupTest-{env_name}",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="test_handler.lambda_handler",
            code=lambda_.Code.from_asset("lambda/functions/backup"),
            timeout=Duration.minutes(15),
            memory_size=1024,
            role=backup_lambda_role,
            environment={
                "TABLE_NAME": database_stack.table.table_name,
                "AUDIT_TABLE_NAME": database_stack.audit_table.table_name,
                "TEST_TABLE_PREFIX": "BackupTest",
                "LOG_GROUP_NAME": self.backup_test_log_group.log_group_name,
            },
            description="Tests backup restoration quarterly and validates integrity",
        )

        # EventBridge Rule: Daily backup at 2 AM UTC
        daily_backup_rule = events.Rule(
            self,
            "DailyBackupRule",
            rule_name=f"HospitalManagement-DailyBackup-{env_name}",
            description="Trigger daily DynamoDB backups at 2 AM UTC",
            schedule=events.Schedule.cron(minute="0", hour="2"),
            enabled=True,
        )

        daily_backup_rule.add_target(
            targets.LambdaFunction(
                self.backup_lambda,
                event=events.RuleTargetInput.from_object({"backup_type": "daily"}),
            )
        )

        # EventBridge Rule: Monthly backup on 1st of month at 3 AM UTC
        monthly_backup_rule = events.Rule(
            self,
            "MonthlyBackupRule",
            rule_name=f"HospitalManagement-MonthlyBackup-{env_name}",
            description="Trigger monthly DynamoDB backups on 1st of month",
            schedule=events.Schedule.cron(minute="0", hour="3", day="1"),
            enabled=True,
        )

        monthly_backup_rule.add_target(
            targets.LambdaFunction(
                self.backup_lambda,
                event=events.RuleTargetInput.from_object({"backup_type": "monthly"}),
            )
        )

        # EventBridge Rule: Cleanup old backups weekly on Sunday at 4 AM UTC
        cleanup_backup_rule = events.Rule(
            self,
            "CleanupBackupRule",
            rule_name=f"HospitalManagement-CleanupBackup-{env_name}",
            description="Cleanup expired backups weekly",
            schedule=events.Schedule.cron(minute="0", hour="4", week_day="SUN"),
            enabled=True,
        )

        cleanup_backup_rule.add_target(
            targets.LambdaFunction(
                self.backup_lambda,
                event=events.RuleTargetInput.from_object({"backup_type": "cleanup"}),
            )
        )

        # EventBridge Rule: Quarterly backup test (1st day of Jan, Apr, Jul, Oct at 5 AM UTC)
        quarterly_test_rule = events.Rule(
            self,
            "QuarterlyBackupTestRule",
            rule_name=f"HospitalManagement-QuarterlyBackupTest-{env_name}",
            description="Test backup restoration quarterly",
            schedule=events.Schedule.cron(
                minute="0", hour="5", day="1", month="1,4,7,10"
            ),
            enabled=True,
        )

        quarterly_test_rule.add_target(
            targets.LambdaFunction(self.backup_test_lambda)
        )

        # Configure S3 cross-region replication for production
        if env_name == "prod" and env_config.get("enable_cross_region_replication"):
            dr_region = env_config.get("dr_region", "us-west-2")
            
            # Create replication role
            replication_role = iam.Role(
                self,
                "S3ReplicationRole",
                assumed_by=iam.ServicePrincipal("s3.amazonaws.com"),
            )

            # Grant source bucket permissions
            storage_stack.documents_bucket.grant_read(replication_role)

            # Grant destination bucket permissions (if DR bucket exists)
            if hasattr(storage_stack, "dr_bucket"):
                storage_stack.dr_bucket.grant_write(replication_role)

                # Add replication configuration
                replication_config = s3.CfnBucket.ReplicationConfigurationProperty(
                    role=replication_role.role_arn,
                    rules=[
                        s3.CfnBucket.ReplicationRuleProperty(
                            id="ReplicateAllObjects",
                            status="Enabled",
                            priority=1,
                            filter=s3.CfnBucket.ReplicationRuleFilterProperty(
                                prefix=""
                            ),
                            destination=s3.CfnBucket.ReplicationDestinationProperty(
                                bucket=storage_stack.dr_bucket.bucket_arn,
                                storage_class="STANDARD_IA",
                                replication_time=s3.CfnBucket.ReplicationTimeProperty(
                                    status="Enabled",
                                    time=s3.CfnBucket.ReplicationTimeValueProperty(
                                        minutes=15
                                    ),
                                ),
                                metrics=s3.CfnBucket.MetricsProperty(
                                    status="Enabled",
                                    event_threshold=s3.CfnBucket.ReplicationTimeValueProperty(
                                        minutes=15
                                    ),
                                ),
                            ),
                            delete_marker_replication=s3.CfnBucket.DeleteMarkerReplicationProperty(
                                status="Enabled"
                            ),
                        )
                    ],
                )

                # Apply replication configuration to source bucket
                cfn_bucket = storage_stack.documents_bucket.node.default_child
                cfn_bucket.replication_configuration = replication_config
