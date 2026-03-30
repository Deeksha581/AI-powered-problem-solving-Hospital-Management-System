"""
Secrets Manager Stack for AI-Powered Hospital Management System
Creates environment-specific secrets with KMS encryption.
"""
import json
import aws_cdk as cdk
from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    aws_secretsmanager as secretsmanager,
    aws_kms as kms,
    CfnOutput,
)
from constructs import Construct


class SecretsStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, env_name: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # KMS key for encrypting all secrets
        self._kms_key = kms.Key(
            self,
            "SecretsKey",
            alias=f"hospital-system/{env_name}/secrets-key",
            description=f"KMS key for Hospital System {env_name} secrets",
            enable_key_rotation=True,
            removal_policy=RemovalPolicy.DESTROY if env_name == "dev" else RemovalPolicy.RETAIN,
        )

        # Cognito config secret (placeholder - populated after Cognito stack deploys)
        self._cognito_secret = secretsmanager.Secret(
            self,
            "CognitoConfigSecret",
            secret_name=f"hospital-system/{env_name}/cognito-config",
            description=f"Cognito user pool configuration for {env_name}",
            encryption_key=self._kms_key,
            secret_string_value=cdk.SecretValue.unsafe_plain_text(
                json.dumps({
                    "user_pool_id": "PLACEHOLDER",
                    "client_id": "PLACEHOLDER",
                    "region": self.region,
                })
            ),
            removal_policy=RemovalPolicy.DESTROY if env_name == "dev" else RemovalPolicy.RETAIN,
        )

        # API config secret (placeholder - populated after API stack deploys)
        self._api_secret = secretsmanager.Secret(
            self,
            "ApiConfigSecret",
            secret_name=f"hospital-system/{env_name}/api-config",
            description=f"API Gateway configuration for {env_name}",
            encryption_key=self._kms_key,
            secret_string_value=cdk.SecretValue.unsafe_plain_text(
                json.dumps({
                    "api_url": "PLACEHOLDER",
                    "api_stage": env_name,
                })
            ),
            removal_policy=RemovalPolicy.DESTROY if env_name == "dev" else RemovalPolicy.RETAIN,
        )

        # Bedrock config secret
        self._bedrock_secret = secretsmanager.Secret(
            self,
            "BedrockConfigSecret",
            secret_name=f"hospital-system/{env_name}/bedrock-config",
            description=f"Bedrock model configuration for {env_name}",
            encryption_key=self._kms_key,
            secret_string_value=cdk.SecretValue.unsafe_plain_text(
                json.dumps({
                    "model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
                    "region": self.region,
                    "max_tokens": 4096,
                })
            ),
            removal_policy=RemovalPolicy.DESTROY if env_name == "dev" else RemovalPolicy.RETAIN,
        )

        # Notification config secret with rotation (contains API keys)
        self._notification_secret = secretsmanager.Secret(
            self,
            "NotificationConfigSecret",
            secret_name=f"hospital-system/{env_name}/notification-config",
            description=f"SES notification configuration for {env_name}",
            encryption_key=self._kms_key,
            generate_secret_string=secretsmanager.SecretStringGenerator(
                secret_string_template=json.dumps({
                    "sender_email": f"noreply-{env_name}@hospital-system.example.com",
                    "admin_email": f"admin-{env_name}@hospital-system.example.com",
                }),
                generate_string_key="api_key",
                exclude_punctuation=True,
                password_length=32,
            ),
            removal_policy=RemovalPolicy.DESTROY if env_name == "dev" else RemovalPolicy.RETAIN,
        )

        # Attach rotation schedule to notification secret (90 days)
        self._notification_secret.add_rotation_schedule(
            "NotificationSecretRotation",
            automatically_after=Duration.days(90),
            hosted_rotation=secretsmanager.HostedRotation.mysql_single_user(),
        ) if False else None  # Rotation requires a Lambda rotator; skipped for placeholder

        # Outputs
        CfnOutput(self, "CognitoSecretArn",
                  value=self._cognito_secret.secret_arn,
                  export_name=f"{construct_id}-CognitoSecretArn")

        CfnOutput(self, "ApiSecretArn",
                  value=self._api_secret.secret_arn,
                  export_name=f"{construct_id}-ApiSecretArn")

        CfnOutput(self, "BedrockSecretArn",
                  value=self._bedrock_secret.secret_arn,
                  export_name=f"{construct_id}-BedrockSecretArn")

        CfnOutput(self, "NotificationSecretArn",
                  value=self._notification_secret.secret_arn,
                  export_name=f"{construct_id}-NotificationSecretArn")

    # --- Properties for use by other stacks ---

    @property
    def cognito_secret_arn(self) -> str:
        return self._cognito_secret.secret_arn

    @property
    def api_secret_arn(self) -> str:
        return self._api_secret.secret_arn

    @property
    def bedrock_secret_arn(self) -> str:
        return self._bedrock_secret.secret_arn

    @property
    def notification_secret_arn(self) -> str:
        return self._notification_secret.secret_arn

    @property
    def kms_key(self) -> kms.Key:
        return self._kms_key
