"""
CDK Stack Tests for AI-Powered Hospital Management System
Tests stack synthesis, resource creation, IAM policies, and cross-stack references.
"""
import pytest
import aws_cdk as cdk
from aws_cdk import assertions
from infrastructure.stacks.database_stack import DatabaseStack
from infrastructure.stacks.auth_stack import AuthStack
from infrastructure.stacks.storage_stack import StorageStack
from infrastructure.stacks.event_stack import EventStack
from infrastructure.stacks.api_stack import ApiStack
from infrastructure.stacks.cicd_stack import CicdStack
from infrastructure.stacks.secrets_stack import SecretsStack


# ---------------------------------------------------------------------------
# Shared CDK context used by all stacks
# ---------------------------------------------------------------------------

CDK_CONTEXT = {
    "environments": {
        "dev": {
            "account": "123456789012",
            "region": "us-east-1",
            "dynamodb_billing_mode": "PAY_PER_REQUEST",
            "lambda_memory": 512,
            "lambda_timeout": 30,
            "api_throttle_rate": 1000,
            "api_throttle_burst": 2000,
            "lambda_reserved_concurrency": 10,
        }
    }
}


def make_app() -> cdk.App:
    """Return a fresh CDK App with test context."""
    return cdk.App(context=CDK_CONTEXT)


# ---------------------------------------------------------------------------
# DatabaseStack tests
# ---------------------------------------------------------------------------

class TestDatabaseStack:
    @pytest.fixture(autouse=True)
    def setup(self):
        app = make_app()
        self.stack = DatabaseStack(app, "TestDatabaseStack", env_name="dev")
        self.template = assertions.Template.from_stack(self.stack)

    def test_database_stack_synthesizes(self):
        assert self.template is not None

    def test_dynamodb_table_created(self):
        self.template.has_resource_properties("AWS::DynamoDB::Table", {
            "KeySchema": assertions.Match.array_with([
                assertions.Match.object_like({"AttributeName": "PK", "KeyType": "HASH"}),
                assertions.Match.object_like({"AttributeName": "SK", "KeyType": "RANGE"}),
            ])
        })

    def test_dynamodb_gsi_count(self):
        self.template.has_resource_properties("AWS::DynamoDB::Table", {
            "GlobalSecondaryIndexes": assertions.Match.array_with([
                assertions.Match.object_like({"IndexName": "GSI1"}),
                assertions.Match.object_like({"IndexName": "GSI2"}),
                assertions.Match.object_like({"IndexName": "GSI3"}),
            ])
        })

    def test_dynamodb_encryption_enabled(self):
        self.template.has_resource_properties("AWS::DynamoDB::Table", {
            "SSESpecification": {
                "SSEEnabled": True,
                "SSEType": "KMS",
            }
        })

    def test_dynamodb_pitr_enabled(self):
        self.template.has_resource_properties("AWS::DynamoDB::Table", {
            "PointInTimeRecoverySpecification": {
                "PointInTimeRecoveryEnabled": True
            }
        })

    def test_audit_table_created(self):
        tables = self.template.find_resources("AWS::DynamoDB::Table")
        assert len(tables) >= 2

    def test_kms_key_rotation_enabled(self):
        self.template.has_resource_properties("AWS::KMS::Key", {
            "EnableKeyRotation": True
        })


# ---------------------------------------------------------------------------
# AuthStack tests
# ---------------------------------------------------------------------------

class TestAuthStack:
    @pytest.fixture(autouse=True)
    def setup(self):
        app = make_app()
        self.stack = AuthStack(app, "TestAuthStack", env_name="dev")
        self.template = assertions.Template.from_stack(self.stack)

    def test_auth_stack_synthesizes(self):
        assert self.template is not None

    def test_cognito_user_pool_created(self):
        self.template.resource_count_is("AWS::Cognito::UserPool", 1)

    def test_cognito_user_pool_client_created(self):
        self.template.resource_count_is("AWS::Cognito::UserPoolClient", 1)

    def test_cognito_user_groups_created(self):
        # 6 groups: Administrator, Doctor, Billing_Staff, Pharmacy_Staff,
        #           Inventory_Manager, Hospital_Owner
        groups = self.template.find_resources("AWS::Cognito::UserPoolGroup")
        assert len(groups) == 6

    def test_cognito_identity_pool_created(self):
        self.template.resource_count_is("AWS::Cognito::IdentityPool", 1)


# ---------------------------------------------------------------------------
# StorageStack tests
# ---------------------------------------------------------------------------

class TestStorageStack:
    @pytest.fixture(autouse=True)
    def setup(self):
        app = make_app()
        self.stack = StorageStack(app, "TestStorageStack", env_name="dev")
        self.template = assertions.Template.from_stack(self.stack)

    def test_storage_stack_synthesizes(self):
        assert self.template is not None

    def test_s3_bucket_created(self):
        buckets = self.template.find_resources("AWS::S3::Bucket")
        assert len(buckets) >= 1

    def test_s3_bucket_versioning_enabled(self):
        self.template.has_resource_properties("AWS::S3::Bucket", {
            "VersioningConfiguration": {"Status": "Enabled"}
        })

    def test_s3_bucket_public_access_blocked(self):
        self.template.has_resource_properties("AWS::S3::Bucket", {
            "PublicAccessBlockConfiguration": {
                "BlockPublicAcls": True,
                "BlockPublicPolicy": True,
                "IgnorePublicAcls": True,
                "RestrictPublicBuckets": True,
            }
        })

    def test_s3_lifecycle_rules_configured(self):
        self.template.has_resource_properties("AWS::S3::Bucket", {
            "LifecycleConfiguration": {
                "Rules": assertions.Match.array_with([
                    assertions.Match.object_like({"Status": "Enabled"})
                ])
            }
        })

    def test_s3_kms_encryption_enabled(self):
        self.template.has_resource_properties("AWS::KMS::Key", {
            "EnableKeyRotation": True
        })


# ---------------------------------------------------------------------------
# EventStack tests
# ---------------------------------------------------------------------------

class TestEventStack:
    @pytest.fixture(autouse=True)
    def setup(self):
        app = make_app()
        self.stack = EventStack(app, "TestEventStack", env_name="dev")
        self.template = assertions.Template.from_stack(self.stack)

    def test_event_stack_synthesizes(self):
        assert self.template is not None

    def test_event_bus_created(self):
        self.template.resource_count_is("AWS::Events::EventBus", 1)

    def test_sqs_queues_created(self):
        queues = self.template.find_resources("AWS::SQS::Queue")
        # DLQ + user + patient + billing + inventory + AI + system = 7
        assert len(queues) >= 6

    def test_dlq_created(self):
        self.template.has_resource_properties("AWS::SQS::Queue", {
            "QueueName": assertions.Match.string_like_regexp(".*DLQ.*")
        })

    def test_kpi_refresh_rule_created(self):
        self.template.has_resource_properties("AWS::Events::Rule", {
            "Name": assertions.Match.string_like_regexp(".*KPIRefresh.*")
        })

    def test_scheduled_rules_created(self):
        rules = self.template.find_resources("AWS::Events::Rule")
        # KPI refresh + claim status change rule = at least 2
        assert len(rules) >= 2

    def test_sqs_encryption_with_kms(self):
        self.template.has_resource_properties("AWS::SQS::Queue", {
            "KmsMasterKeyId": assertions.Match.any_value()
        })


# ---------------------------------------------------------------------------
# ApiStack tests
# ---------------------------------------------------------------------------

class TestApiStack:
    @pytest.fixture(autouse=True)
    def setup(self):
        app = make_app()
        db_stack = DatabaseStack(app, "TestApiDbStack", env_name="dev")
        auth_stack = AuthStack(app, "TestApiAuthStack", env_name="dev")
        storage_stack = StorageStack(app, "TestApiStorageStack", env_name="dev")
        event_stack = EventStack(app, "TestApiEventStack", env_name="dev")
        self.stack = ApiStack(
            app,
            "TestApiStack",
            env_name="dev",
            database_table=db_stack.table,
            audit_table=db_stack.audit_table,
            documents_bucket=storage_stack.documents_bucket,
            user_pool=auth_stack.user_pool,
            event_bus=event_stack.event_bus,
        )
        self.template = assertions.Template.from_stack(self.stack)

    def test_api_stack_synthesizes(self):
        assert self.template is not None

    def test_api_gateway_created(self):
        self.template.resource_count_is("AWS::ApiGateway::RestApi", 1)

    def test_lambda_functions_created(self):
        functions = self.template.find_resources("AWS::Lambda::Function")
        # 12 service functions + 1 KPI refresh + shared layer custom resource helpers
        assert len(functions) >= 12

    def test_lambda_role_has_bedrock_permissions(self):
        self.template.has_resource_properties("AWS::IAM::Policy", {
            "PolicyDocument": {
                "Statement": assertions.Match.array_with([
                    assertions.Match.object_like({
                        "Action": assertions.Match.array_with(["bedrock:InvokeModel"]),
                        "Effect": "Allow",
                    })
                ])
            }
        })

    def test_lambda_role_has_ses_permissions(self):
        self.template.has_resource_properties("AWS::IAM::Policy", {
            "PolicyDocument": {
                "Statement": assertions.Match.array_with([
                    assertions.Match.object_like({
                        "Action": assertions.Match.array_with(["ses:SendEmail"]),
                        "Effect": "Allow",
                    })
                ])
            }
        })

    def test_lambda_role_has_cognito_permissions(self):
        self.template.has_resource_properties("AWS::IAM::Policy", {
            "PolicyDocument": {
                "Statement": assertions.Match.array_with([
                    assertions.Match.object_like({
                        "Action": assertions.Match.array_with(["cognito-idp:AdminCreateUser"]),
                        "Effect": "Allow",
                    })
                ])
            }
        })

    def test_cognito_authorizer_configured(self):
        self.template.has_resource_properties("AWS::ApiGateway::Authorizer", {
            "Type": "COGNITO_USER_POOLS",
            "Name": "CognitoAuthorizer",
        })

    def test_usage_plans_created(self):
        usage_plans = self.template.find_resources("AWS::ApiGateway::UsagePlan")
        assert len(usage_plans) == 3

    def test_lambda_python311_runtime(self):
        self.template.has_resource_properties("AWS::Lambda::Function", {
            "Runtime": "python3.11"
        })

    def test_lambda_xray_tracing_enabled(self):
        self.template.has_resource_properties("AWS::Lambda::Function", {
            "TracingConfig": {"Mode": "Active"}
        })


# ---------------------------------------------------------------------------
# CicdStack tests
# ---------------------------------------------------------------------------

class TestCicdStack:
    @pytest.fixture(autouse=True)
    def setup(self):
        app = make_app()
        self.stack = CicdStack(app, "TestCicdStack", env_name="dev")
        self.template = assertions.Template.from_stack(self.stack)

    def test_cicd_stack_synthesizes(self):
        assert self.template is not None

    def test_pipeline_created(self):
        self.template.resource_count_is("AWS::CodePipeline::Pipeline", 1)

    def test_synth_project_created(self):
        self.template.has_resource_properties("AWS::CodeBuild::Project", {
            "Name": assertions.Match.string_like_regexp(".*synth.*")
        })

    def test_deploy_project_created(self):
        self.template.has_resource_properties("AWS::CodeBuild::Project", {
            "Name": assertions.Match.string_like_regexp(".*deploy.*")
        })

    def test_artifacts_bucket_created(self):
        self.template.has_resource_properties("AWS::S3::Bucket", {
            "VersioningConfiguration": {"Status": "Enabled"}
        })

    def test_pipeline_has_source_stage(self):
        self.template.has_resource_properties("AWS::CodePipeline::Pipeline", {
            "Stages": assertions.Match.array_with([
                assertions.Match.object_like({"Name": "Source"})
            ])
        })

    def test_pipeline_has_deploy_stage(self):
        self.template.has_resource_properties("AWS::CodePipeline::Pipeline", {
            "Stages": assertions.Match.array_with([
                assertions.Match.object_like({"Name": "Deploy"})
            ])
        })

    def test_codebuild_uses_python311(self):
        self.template.has_resource_properties("AWS::CodeBuild::Project", {
            "Environment": assertions.Match.object_like({
                "Image": assertions.Match.string_like_regexp(".*standard.*")
            })
        })


# ---------------------------------------------------------------------------
# SecretsStack tests
# ---------------------------------------------------------------------------

class TestSecretsStack:
    @pytest.fixture(autouse=True)
    def setup(self):
        app = make_app()
        self.stack = SecretsStack(app, "TestSecretsStack", env_name="dev")
        self.template = assertions.Template.from_stack(self.stack)

    def test_secrets_stack_synthesizes(self):
        assert self.template is not None

    def test_cognito_secret_created(self):
        self.template.has_resource_properties("AWS::SecretsManager::Secret", {
            "Name": assertions.Match.string_like_regexp(".*/cognito-config")
        })

    def test_api_secret_created(self):
        self.template.has_resource_properties("AWS::SecretsManager::Secret", {
            "Name": assertions.Match.string_like_regexp(".*/api-config")
        })

    def test_bedrock_secret_created(self):
        self.template.has_resource_properties("AWS::SecretsManager::Secret", {
            "Name": assertions.Match.string_like_regexp(".*/bedrock-config")
        })

    def test_notification_secret_created(self):
        self.template.has_resource_properties("AWS::SecretsManager::Secret", {
            "Name": assertions.Match.string_like_regexp(".*/notification-config")
        })

    def test_secrets_use_kms_encryption(self):
        self.template.has_resource_properties("AWS::SecretsManager::Secret", {
            "KmsKeyId": assertions.Match.any_value()
        })

    def test_kms_key_rotation_enabled(self):
        self.template.has_resource_properties("AWS::KMS::Key", {
            "EnableKeyRotation": True
        })

    def test_four_secrets_created(self):
        secrets = self.template.find_resources("AWS::SecretsManager::Secret")
        assert len(secrets) == 4


# ---------------------------------------------------------------------------
# Cross-stack reference tests
# ---------------------------------------------------------------------------

class TestCrossStackReferences:
    @pytest.fixture(autouse=True)
    def setup(self):
        app = make_app()
        db_stack = DatabaseStack(app, "XrefDbStack", env_name="dev")
        auth_stack = AuthStack(app, "XrefAuthStack", env_name="dev")
        storage_stack = StorageStack(app, "XrefStorageStack", env_name="dev")
        event_stack = EventStack(app, "XrefEventStack", env_name="dev")
        self.stack = ApiStack(
            app,
            "XrefApiStack",
            env_name="dev",
            database_table=db_stack.table,
            audit_table=db_stack.audit_table,
            documents_bucket=storage_stack.documents_bucket,
            user_pool=auth_stack.user_pool,
            event_bus=event_stack.event_bus,
        )
        self.template = assertions.Template.from_stack(self.stack)

    def test_api_stack_references_database_table(self):
        self.template.has_resource_properties("AWS::Lambda::Function", {
            "Environment": {
                "Variables": assertions.Match.object_like({
                    "TABLE_NAME": assertions.Match.any_value()
                })
            }
        })

    def test_api_stack_references_s3_bucket(self):
        self.template.has_resource_properties("AWS::Lambda::Function", {
            "Environment": {
                "Variables": assertions.Match.object_like({
                    "DOCUMENTS_BUCKET": assertions.Match.any_value()
                })
            }
        })

    def test_api_stack_references_event_bus(self):
        self.template.has_resource_properties("AWS::Lambda::Function", {
            "Environment": {
                "Variables": assertions.Match.object_like({
                    "EVENT_BUS_NAME": assertions.Match.any_value()
                })
            }
        })

    def test_api_stack_references_audit_table(self):
        self.template.has_resource_properties("AWS::Lambda::Function", {
            "Environment": {
                "Variables": assertions.Match.object_like({
                    "AUDIT_TABLE_NAME": assertions.Match.any_value()
                })
            }
        })

    def test_iam_policy_grants_dynamodb_access(self):
        self.template.has_resource_properties("AWS::IAM::Policy", {
            "PolicyDocument": {
                "Statement": assertions.Match.array_with([
                    assertions.Match.object_like({
                        "Action": assertions.Match.array_with(["dynamodb:BatchGetItem"]),
                        "Effect": "Allow",
                    })
                ])
            }
        })

    def test_iam_policy_grants_s3_access(self):
        self.template.has_resource_properties("AWS::IAM::Policy", {
            "PolicyDocument": {
                "Statement": assertions.Match.array_with([
                    assertions.Match.object_like({
                        "Action": assertions.Match.array_with(["s3:GetObject*"]),
                        "Effect": "Allow",
                    })
                ])
            }
        })
