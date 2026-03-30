"""S3 Storage Stack for Hospital Management System"""
from aws_cdk import (
    Stack,
    RemovalPolicy,
    Duration,
    aws_s3 as s3,
    aws_kms as kms,
    aws_iam as iam,
)
from constructs import Construct


class StorageStack(Stack):
    """Stack for S3 buckets with encryption and lifecycle policies"""

    def __init__(self, scope: Construct, construct_id: str, env_name: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Get environment-specific configuration
        env_config = self.node.try_get_context("environments").get(env_name, {})

        # Create KMS key for S3 encryption
        self.kms_key = kms.Key(
            self,
            "StorageEncryptionKey",
            description=f"KMS key for S3 encryption - {env_name}",
            enable_key_rotation=True,
            removal_policy=RemovalPolicy.RETAIN if env_name == "prod" else RemovalPolicy.DESTROY,
        )

        # Enable CloudWatch logging for KMS key usage
        self.kms_key.add_to_resource_policy(
            iam.PolicyStatement(
                sid="Enable CloudWatch Logs",
                effect=iam.Effect.ALLOW,
                principals=[iam.ServicePrincipal("logs.amazonaws.com")],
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

        # Main documents bucket with multi-tenant structure
        self.documents_bucket = s3.Bucket(
            self,
            "DocumentsBucket",
            bucket_name=f"hospital-system-documents-{env_name}-{self.account}",
            encryption=s3.BucketEncryption.KMS,
            encryption_key=self.kms_key,
            versioned=True,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            removal_policy=RemovalPolicy.RETAIN if env_name == "prod" else RemovalPolicy.DESTROY,
            auto_delete_objects=False if env_name == "prod" else True,
            lifecycle_rules=[
                # Invoices: Transition to Glacier after 1 year, retain for 7 years
                s3.LifecycleRule(
                    id="InvoicesLifecycle",
                    prefix="tenants/*/invoices/",
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=Duration.days(365)
                        )
                    ],
                    expiration=Duration.days(365 * 7),
                ),
                # Lab Reports: Transition to Glacier after 1 year, retain for 7 years
                s3.LifecycleRule(
                    id="LabReportsLifecycle",
                    prefix="tenants/*/lab-reports/",
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=Duration.days(365)
                        )
                    ],
                    expiration=Duration.days(365 * 7),
                ),
                # Reports: Transition to Glacier after 90 days, retain for 3 years
                s3.LifecycleRule(
                    id="ReportsLifecycle",
                    prefix="tenants/*/reports/",
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=Duration.days(90)
                        )
                    ],
                    expiration=Duration.days(365 * 3),
                ),
                # Backups: Retain for 30 days (daily), 1 year (monthly)
                s3.LifecycleRule(
                    id="DailyBackupsLifecycle",
                    prefix="tenants/*/backups/dynamodb/daily/",
                    expiration=Duration.days(30),
                ),
                s3.LifecycleRule(
                    id="MonthlyBackupsLifecycle",
                    prefix="tenants/*/backups/dynamodb/monthly/",
                    expiration=Duration.days(365),
                ),
            ],
        )

        # Enable cross-region replication for production
        if env_name == "prod" and env_config.get("enable_cross_region_replication"):
            dr_region = env_config.get("dr_region", "us-west-2")
            
            # Create DR bucket in secondary region
            self.dr_bucket = s3.Bucket(
                self,
                "DocumentsDRBucket",
                bucket_name=f"hospital-system-documents-{env_name}-{self.account}-dr",
                encryption=s3.BucketEncryption.KMS,
                encryption_key=self.kms_key,
                versioned=True,
                block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
                removal_policy=RemovalPolicy.RETAIN,
            )
