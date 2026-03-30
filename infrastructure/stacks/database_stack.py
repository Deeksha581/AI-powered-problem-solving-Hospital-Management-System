"""DynamoDB Stack for Hospital Management System"""
from aws_cdk import (
    Stack,
    RemovalPolicy,
    aws_dynamodb as dynamodb,
    aws_kms as kms,
    aws_iam as iam,
)
from constructs import Construct


class DatabaseStack(Stack):
    """Stack for DynamoDB tables with single-table design"""

    def __init__(self, scope: Construct, construct_id: str, env_name: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Get environment-specific configuration
        env_config = self.node.try_get_context("environments").get(env_name, {})
        billing_mode = env_config.get("dynamodb_billing_mode", "PAY_PER_REQUEST")

        # Create KMS key for encryption
        self.kms_key = kms.Key(
            self,
            "DatabaseEncryptionKey",
            description=f"KMS key for DynamoDB encryption - {env_name}",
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

        # Main table with single-table design
        billing_config = (
            dynamodb.BillingMode.PAY_PER_REQUEST
            if billing_mode == "PAY_PER_REQUEST"
            else dynamodb.BillingMode.PROVISIONED
        )

        self.table = dynamodb.Table(
            self,
            "HospitalManagementTable",
            table_name=f"HospitalManagement-{env_name}",
            partition_key=dynamodb.Attribute(name="PK", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="SK", type=dynamodb.AttributeType.STRING),
            billing_mode=billing_config,
            encryption=dynamodb.TableEncryption.CUSTOMER_MANAGED,
            encryption_key=self.kms_key,
            point_in_time_recovery=True,
            removal_policy=RemovalPolicy.RETAIN if env_name == "prod" else RemovalPolicy.DESTROY,
            stream=dynamodb.StreamViewType.NEW_AND_OLD_IMAGES,
        )

        # Add provisioned capacity if needed
        if billing_mode == "PROVISIONED":
            read_capacity = env_config.get("dynamodb_read_capacity", 5)
            write_capacity = env_config.get("dynamodb_write_capacity", 5)
            
            # Configure auto-scaling for main table
            read_scaling = self.table.auto_scale_read_capacity(
                min_capacity=read_capacity,
                max_capacity=read_capacity * 10
            )
            read_scaling.scale_on_utilization(target_utilization_percent=70)
            
            write_scaling = self.table.auto_scale_write_capacity(
                min_capacity=write_capacity,
                max_capacity=write_capacity * 10
            )
            write_scaling.scale_on_utilization(target_utilization_percent=70)

        # GSI1 - For tenant-wide queries
        gsi1 = self.table.add_global_secondary_index(
            index_name="GSI1",
            partition_key=dynamodb.Attribute(name="GSI1PK", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="GSI1SK", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        # GSI2 - For time-based queries
        gsi2 = self.table.add_global_secondary_index(
            index_name="GSI2",
            partition_key=dynamodb.Attribute(name="GSI2PK", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="GSI2SK", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        # GSI3 - For status-based queries
        gsi3 = self.table.add_global_secondary_index(
            index_name="GSI3",
            partition_key=dynamodb.Attribute(name="GSI3PK", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="GSI3SK", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        # Configure auto-scaling for GSIs if using provisioned capacity
        if billing_mode == "PROVISIONED":
            read_capacity = env_config.get("dynamodb_read_capacity", 5)
            write_capacity = env_config.get("dynamodb_write_capacity", 5)
            
            # GSI1 auto-scaling
            gsi1.auto_scale_read_capacity(
                min_capacity=read_capacity,
                max_capacity=read_capacity * 10
            ).scale_on_utilization(target_utilization_percent=70)
            
            gsi1.auto_scale_write_capacity(
                min_capacity=write_capacity,
                max_capacity=write_capacity * 10
            ).scale_on_utilization(target_utilization_percent=70)
            
            # GSI2 auto-scaling
            gsi2.auto_scale_read_capacity(
                min_capacity=read_capacity,
                max_capacity=read_capacity * 10
            ).scale_on_utilization(target_utilization_percent=70)
            
            gsi2.auto_scale_write_capacity(
                min_capacity=write_capacity,
                max_capacity=write_capacity * 10
            ).scale_on_utilization(target_utilization_percent=70)
            
            # GSI3 auto-scaling
            gsi3.auto_scale_read_capacity(
                min_capacity=read_capacity,
                max_capacity=read_capacity * 10
            ).scale_on_utilization(target_utilization_percent=70)
            
            gsi3.auto_scale_write_capacity(
                min_capacity=write_capacity,
                max_capacity=write_capacity * 10
            ).scale_on_utilization(target_utilization_percent=70)

        # Separate audit log table for immutable audit entries
        self.audit_table = dynamodb.Table(
            self,
            "AuditLogTable",
            table_name=f"HospitalManagement-AuditLog-{env_name}",
            partition_key=dynamodb.Attribute(name="PK", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="SK", type=dynamodb.AttributeType.STRING),
            billing_mode=billing_config,
            encryption=dynamodb.TableEncryption.CUSTOMER_MANAGED,
            encryption_key=self.kms_key,
            point_in_time_recovery=True,
            removal_policy=RemovalPolicy.RETAIN,  # Always retain audit logs
        )

        # GSI for audit log queries by user
        self.audit_table.add_global_secondary_index(
            index_name="GSI1",
            partition_key=dynamodb.Attribute(name="GSI1PK", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="GSI1SK", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        # GSI for audit log queries by action
        self.audit_table.add_global_secondary_index(
            index_name="GSI2",
            partition_key=dynamodb.Attribute(name="GSI2PK", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="GSI2SK", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.ALL,
        )
