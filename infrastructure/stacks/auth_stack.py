"""Cognito Authentication Stack for Hospital Management System"""
from aws_cdk import (
    Stack,
    RemovalPolicy,
    Duration,
    aws_cognito as cognito,
)
from constructs import Construct


class AuthStack(Stack):
    """Stack for Cognito user pool and identity pool"""

    def __init__(self, scope: Construct, construct_id: str, env_name: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Create Cognito User Pool
        self.user_pool = cognito.UserPool(
            self,
            "HospitalUserPool",
            user_pool_name=f"HospitalManagement-{env_name}",
            self_sign_up_enabled=False,  # Only admins can create users
            sign_in_aliases=cognito.SignInAliases(email=True, username=False),
            auto_verify=cognito.AutoVerifiedAttrs(email=True),
            standard_attributes=cognito.StandardAttributes(
                email=cognito.StandardAttribute(required=True, mutable=True),
                given_name=cognito.StandardAttribute(required=True, mutable=True),
                family_name=cognito.StandardAttribute(required=True, mutable=True),
            ),
            custom_attributes={
                "tenant_id": cognito.StringAttribute(min_len=1, max_len=256, mutable=False),
                "role": cognito.StringAttribute(min_len=1, max_len=50, mutable=True),
            },
            password_policy=cognito.PasswordPolicy(
                min_length=12,
                require_lowercase=True,
                require_uppercase=True,
                require_digits=True,
                require_symbols=True,
                temp_password_validity=Duration.days(3),
            ),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,
            removal_policy=RemovalPolicy.RETAIN if env_name == "prod" else RemovalPolicy.DESTROY,
        )

        # Create User Pool Client
        self.user_pool_client = self.user_pool.add_client(
            "HospitalUserPoolClient",
            user_pool_client_name=f"HospitalManagement-Client-{env_name}",
            auth_flows=cognito.AuthFlow(
                user_password=True,
                user_srp=True,
                admin_user_password=True,
            ),
            access_token_validity=Duration.hours(8),
            id_token_validity=Duration.hours(8),
            refresh_token_validity=Duration.days(30),
            prevent_user_existence_errors=True,
            generate_secret=False,  # For web/mobile apps
        )

        # Create user groups for RBAC
        roles = [
            "Administrator",
            "Doctor",
            "Billing_Staff",
            "Pharmacy_Staff",
            "Inventory_Manager",
            "Hospital_Owner",
        ]

        self.user_groups = {}
        for role in roles:
            group = cognito.CfnUserPoolGroup(
                self,
                f"UserGroup{role}",
                user_pool_id=self.user_pool.user_pool_id,
                group_name=role,
                description=f"{role} role group",
            )
            self.user_groups[role] = group

        # Create Identity Pool for AWS resource access
        self.identity_pool = cognito.CfnIdentityPool(
            self,
            "HospitalIdentityPool",
            identity_pool_name=f"HospitalManagement_{env_name}",
            allow_unauthenticated_identities=False,
            cognito_identity_providers=[
                cognito.CfnIdentityPool.CognitoIdentityProviderProperty(
                    client_id=self.user_pool_client.user_pool_client_id,
                    provider_name=self.user_pool.user_pool_provider_name,
                )
            ],
        )
