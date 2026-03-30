"""API Gateway and Lambda Stack for Hospital Management System"""
from aws_cdk import (
    Stack,
    Duration,
    CfnOutput,
    aws_apigateway as apigateway,
    aws_lambda as lambda_,
    aws_dynamodb as dynamodb,
    aws_s3 as s3,
    aws_cognito as cognito,
    aws_events as events,
    aws_iam as iam,
    aws_logs as logs,
)
from constructs import Construct


class ApiStack(Stack):
    """Stack for API Gateway and Lambda functions"""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        env_name: str,
        database_table: dynamodb.Table,
        audit_table: dynamodb.Table,
        documents_bucket: s3.Bucket,
        user_pool: cognito.UserPool,
        event_bus: events.EventBus,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Get environment-specific configuration
        env_config = self.node.try_get_context("environments").get(env_name, {})
        lambda_memory = env_config.get("lambda_memory", 512)
        lambda_timeout = env_config.get("lambda_timeout", 5)

        # Create Lambda execution role with necessary permissions
        lambda_role = iam.Role(
            self,
            "LambdaExecutionRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AWSLambdaBasicExecutionRole"
                ),
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "AWSXRayDaemonWriteAccess"
                ),
            ],
        )

        # Grant permissions to Lambda role
        database_table.grant_read_write_data(lambda_role)
        audit_table.grant_read_write_data(lambda_role)
        documents_bucket.grant_read_write(lambda_role)
        event_bus.grant_put_events_to(lambda_role)

        # Bedrock permissions for AI Lambda
        lambda_role.add_to_policy(iam.PolicyStatement(
            effect=iam.Effect.ALLOW,
            actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
            resources=["*"],
        ))

        # SageMaker permissions for AI Lambda
        lambda_role.add_to_policy(iam.PolicyStatement(
            effect=iam.Effect.ALLOW,
            actions=["sagemaker:InvokeEndpoint", "sagemaker:InvokeEndpointAsync"],
            resources=["*"],
        ))

        # SES permissions for notification Lambda
        lambda_role.add_to_policy(iam.PolicyStatement(
            effect=iam.Effect.ALLOW,
            actions=["ses:SendEmail", "ses:SendRawEmail"],
            resources=["*"],
        ))

        # Cognito permissions for user management
        lambda_role.add_to_policy(iam.PolicyStatement(
            effect=iam.Effect.ALLOW,
            actions=[
                "cognito-idp:AdminCreateUser",
                "cognito-idp:AdminUpdateUserAttributes",
                "cognito-idp:AdminDisableUser",
                "cognito-idp:AdminAddUserToGroup",
                "cognito-idp:AdminInitiateAuth",
                "cognito-idp:AdminGetUser",
            ],
            resources=["*"],
        ))

        # Secrets Manager permissions
        lambda_role.add_to_policy(iam.PolicyStatement(
            effect=iam.Effect.ALLOW,
            actions=["secretsmanager:GetSecretValue"],
            resources=["*"],
        ))

        self.lambda_reserved_concurrency = env_config.get("lambda_reserved_concurrency", 100)

        # Lambda layer for shared dependencies
        self.shared_layer = lambda_.LayerVersion(
            self,
            "SharedLayer",
            code=lambda_.Code.from_asset("lambda/layers/shared"),
            compatible_runtimes=[lambda_.Runtime.PYTHON_3_11],
            description="Shared utilities and dependencies",
        )

        # Create REST API log group
        log_group = logs.LogGroup(
            self,
            "ApiGatewayLogs",
            log_group_name=f"/aws/apigateway/HospitalManagement-{env_name}",
            retention=logs.RetentionDays.ONE_MONTH if env_name == "dev" else logs.RetentionDays.SIX_MONTHS,
        )

        # Stage variables for environment-specific configuration
        stage_variables = {
            "env": env_name,
            "tableName": database_table.table_name,
            "auditTableName": audit_table.table_name,
            "documentsBucket": documents_bucket.bucket_name,
            "eventBusName": event_bus.event_bus_name,
        }

        # Create API Gateway with TLS enforcement
        self.api = apigateway.RestApi(
            self,
            "HospitalAPI",
            rest_api_name=f"HospitalManagement-{env_name}",
            description=f"Hospital Management System API - {env_name}",
            deploy_options=apigateway.StageOptions(
                stage_name=env_name,
                throttling_rate_limit=env_config.get("api_throttle_rate", 1000),
                throttling_burst_limit=env_config.get("api_throttle_burst", 2000),
                logging_level=apigateway.MethodLoggingLevel.INFO,
                access_log_destination=apigateway.LogGroupLogDestination(log_group),
                access_log_format=apigateway.AccessLogFormat.json_with_standard_fields(
                    caller=True,
                    http_method=True,
                    ip=True,
                    protocol=True,
                    request_time=True,
                    resource_path=True,
                    response_length=True,
                    status=True,
                    user=True,
                ),
                tracing_enabled=True,
                variables=stage_variables,
            ),
            default_cors_preflight_options=apigateway.CorsOptions(
                allow_origins=apigateway.Cors.ALL_ORIGINS,
                allow_methods=apigateway.Cors.ALL_METHODS,
                allow_headers=["Content-Type", "Authorization", "X-Tenant-ID", "X-Api-Key"],
                max_age=Duration.seconds(600),
            ),
            # Enforce HTTPS only
            policy=iam.PolicyDocument(
                statements=[
                    iam.PolicyStatement(
                        effect=iam.Effect.DENY,
                        principals=[iam.AnyPrincipal()],
                        actions=["execute-api:Invoke"],
                        resources=["execute-api:/*"],
                        conditions={
                            "Bool": {
                                "aws:SecureTransport": "false"
                            }
                        }
                    )
                ]
            ),
        )

        # Configure stage method settings
        cfn_stage = self.api.deployment_stage.node.default_child
        cfn_stage.add_property_override("MethodSettings.0.DataTraceEnabled", True)
        cfn_stage.add_property_override("MethodSettings.0.LoggingLevel", "INFO")

        # Create Cognito authorizer
        self.authorizer = apigateway.CognitoUserPoolsAuthorizer(
            self,
            "CognitoAuthorizer",
            cognito_user_pools=[user_pool],
            authorizer_name="CognitoAuthorizer",
            identity_source="method.request.header.Authorization",
        )

        # Store references
        self.database_table = database_table
        self.audit_table = audit_table
        self.documents_bucket = documents_bucket
        self.user_pool = user_pool
        self.event_bus = event_bus
        self.lambda_role = lambda_role
        self.lambda_memory = lambda_memory
        self.lambda_timeout = lambda_timeout
        self.env_name = env_name

        # Request/response models
        self._setup_models()

        # Instantiate Lambda functions for all services
        self._setup_lambda_functions()

        # API routes
        self._setup_api_routes()

        # Usage plans for subscription tiers
        self._setup_usage_plans()

        # Canary deployment for prod
        if env_name == "prod":
            self._setup_canary_deployment()

        # Output the API URL
        CfnOutput(
            self,
            "ApiUrl",
            value=self.api.url,
            description="API Gateway URL",
            export_name=f"HospitalAPI-{env_name}-Url",
        )

    # -------------------------------------------------------------------------
    # Lambda function instantiation
    # -------------------------------------------------------------------------

    def _setup_lambda_functions(self):
        """Instantiate all service Lambda functions."""
        self.auth_fn = self.create_lambda_function(
            "AuthFunction",
            "HospitalManagement-Auth",
            "handler.lambda_handler",
            "lambda/functions/auth",
        )
        self.admin_fn = self.create_lambda_function(
            "AdminFunction",
            "HospitalManagement-Admin",
            "handler.lambda_handler",
            "lambda/functions/admin",
        )
        self.doctor_fn = self.create_lambda_function(
            "DoctorFunction",
            "HospitalManagement-Doctor",
            "handler.lambda_handler",
            "lambda/functions/doctor",
        )
        self.billing_fn = self.create_lambda_function(
            "BillingFunction",
            "HospitalManagement-Billing",
            "handler.lambda_handler",
            "lambda/functions/billing",
        )
        self.inventory_fn = self.create_lambda_function(
            "InventoryFunction",
            "HospitalManagement-Inventory",
            "handler.lambda_handler",
            "lambda/functions/inventory",
        )
        self.ai_fn = self.create_lambda_function(
            "AIFunction",
            "HospitalManagement-AI",
            "handler.lambda_handler",
            "lambda/functions/ai",
        )
        self.audit_fn = self.create_lambda_function(
            "AuditFunction",
            "HospitalManagement-Audit",
            "handler.lambda_handler",
            "lambda/functions/audit",
        )
        self.notification_fn = self.create_lambda_function(
            "NotificationFunction",
            "HospitalManagement-Notification",
            "handler.lambda_handler",
            "lambda/functions/notification",
        )
        self.onboarding_fn = self.create_lambda_function(
            "OnboardingFunction",
            "HospitalManagement-Onboarding",
            "handler.lambda_handler",
            "lambda/functions/onboarding",
        )
        self.subscription_fn = self.create_lambda_function(
            "SubscriptionFunction",
            "HospitalManagement-Subscription",
            "handler.lambda_handler",
            "lambda/functions/subscription",
        )
        self.event_consumer_fn = self.create_lambda_function(
            "EventConsumerFunction",
            "HospitalManagement-EventConsumer",
            "handler.lambda_handler",
            "lambda/functions/event_consumer",
        )
        self.config_fn = self.create_lambda_function(
            "ConfigFunction",
            "HospitalManagement-Config",
            "handler.lambda_handler",
            "lambda/functions/config",
        )

        # Dedicated KPI refresh Lambda for scheduled EventBridge rule
        self.kpi_refresh_fn = self.create_lambda_function(
            "KPIRefreshFunction",
            "HospitalManagement-KPIRefresh",
            "kpi_refresh.handler",
            "lambda/functions/admin",
        )

        # Collect all Lambda functions for monitoring
        self.lambda_functions = [
            self.auth_fn, self.admin_fn, self.doctor_fn, self.billing_fn,
            self.inventory_fn, self.ai_fn, self.audit_fn, self.notification_fn,
            self.onboarding_fn, self.subscription_fn, self.event_consumer_fn,
            self.config_fn, self.kpi_refresh_fn,
        ]

    # -------------------------------------------------------------------------
    # 37.1 – API routes
    # -------------------------------------------------------------------------

    def _setup_models(self):
        """Create request/response models for validation."""
        # Standard error response model
        self.error_model = self.api.add_model(
            "ErrorResponse",
            content_type="application/json",
            model_name="ErrorResponse",
            schema=apigateway.JsonSchema(
                schema=apigateway.JsonSchemaVersion.DRAFT4,
                title="ErrorResponse",
                type=apigateway.JsonSchemaType.OBJECT,
                properties={
                    "success": apigateway.JsonSchema(type=apigateway.JsonSchemaType.BOOLEAN),
                    "error": apigateway.JsonSchema(
                        type=apigateway.JsonSchemaType.OBJECT,
                        properties={
                            "code": apigateway.JsonSchema(type=apigateway.JsonSchemaType.STRING),
                            "message": apigateway.JsonSchema(type=apigateway.JsonSchemaType.STRING),
                        },
                    ),
                },
            ),
        )

        # Login request model
        self.login_model = self.api.add_model(
            "LoginRequest",
            content_type="application/json",
            model_name="LoginRequest",
            schema=apigateway.JsonSchema(
                schema=apigateway.JsonSchemaVersion.DRAFT4,
                title="LoginRequest",
                type=apigateway.JsonSchemaType.OBJECT,
                required=["username", "password"],
                properties={
                    "username": apigateway.JsonSchema(type=apigateway.JsonSchemaType.STRING),
                    "password": apigateway.JsonSchema(type=apigateway.JsonSchemaType.STRING),
                },
            ),
        )

        # Request validator
        self.request_validator = apigateway.RequestValidator(
            self,
            "RequestValidator",
            rest_api=self.api,
            request_validator_name="ValidateBodyAndParams",
            validate_request_body=True,
            validate_request_parameters=True,
        )

    def _add_method(
        self,
        resource: apigateway.Resource,
        http_method: str,
        integration: apigateway.Integration,
        protected: bool = True,
        request_models: dict = None,
    ):
        """Helper to add a method with optional Cognito authorizer."""
        method_options = apigateway.MethodOptions(
            authorization_type=(
                apigateway.AuthorizationType.COGNITO if protected
                else apigateway.AuthorizationType.NONE
            ),
            authorizer=self.authorizer if protected else None,
            method_responses=[
                apigateway.MethodResponse(
                    status_code="200",
                    response_parameters={
                        "method.response.header.Access-Control-Allow-Origin": True,
                        "method.response.header.Access-Control-Allow-Headers": True,
                        "method.response.header.Access-Control-Allow-Methods": True,
                    },
                ),
                apigateway.MethodResponse(status_code="400"),
                apigateway.MethodResponse(status_code="401"),
                apigateway.MethodResponse(status_code="403"),
                apigateway.MethodResponse(status_code="404"),
                apigateway.MethodResponse(status_code="429"),
                apigateway.MethodResponse(status_code="500"),
            ],
            request_models=request_models,
        )
        resource.add_method(http_method, integration, **method_options.__dict__ if False else {
            "authorization_type": method_options.authorization_type,
            "authorizer": method_options.authorizer,
            "method_responses": method_options.method_responses,
            **({"request_models": request_models} if request_models else {}),
        })

    def _mock_integration(self, status_code: int = 200) -> apigateway.MockIntegration:
        """Create a mock integration returning a standard response."""
        return apigateway.MockIntegration(
            request_templates={"application/json": '{"statusCode": ' + str(status_code) + '}'},
            integration_responses=[
                apigateway.IntegrationResponse(
                    status_code=str(status_code),
                    response_templates={
                        "application/json": '{"success": true, "data": {}, "metadata": {"timestamp": "$context.requestTime", "requestId": "$context.requestId"}}'
                    },
                    response_parameters={
                        "method.response.header.Access-Control-Allow-Origin": "'*'",
                        "method.response.header.Access-Control-Allow-Headers": "'Content-Type,Authorization,X-Tenant-ID,X-Api-Key'",
                        "method.response.header.Access-Control-Allow-Methods": "'GET,POST,PUT,DELETE,OPTIONS'",
                    },
                )
            ],
        )

    def _setup_api_routes(self):
        """Create all API endpoint routes."""
        mock = self._mock_integration

        def _lambda(fn: lambda_.Function) -> apigateway.LambdaIntegration:
            return apigateway.LambdaIntegration(fn, proxy=True)

        # ── /auth ──────────────────────────────────────────────────────────────
        auth_res = self.api.root.add_resource("auth")
        login_res = auth_res.add_resource("login")
        refresh_res = auth_res.add_resource("refresh")
        logout_res = auth_res.add_resource("logout")

        # Public endpoints
        self._add_method(login_res, "POST", _lambda(self.auth_fn), protected=False,
                         request_models={"application/json": self.login_model})
        self._add_method(refresh_res, "POST", _lambda(self.auth_fn), protected=False)
        # Protected endpoint
        self._add_method(logout_res, "POST", _lambda(self.auth_fn), protected=True)

        # ── /admin ─────────────────────────────────────────────────────────────
        admin_res = self.api.root.add_resource("admin")
        dashboard_res = admin_res.add_resource("dashboard")
        dashboard_kpis_res = dashboard_res.add_resource("kpis")
        admin_users_res = admin_res.add_resource("users")
        admin_user_id_res = admin_users_res.add_resource("{userId}")
        admin_metrics_res = admin_res.add_resource("metrics")

        self._add_method(dashboard_kpis_res, "GET", _lambda(self.admin_fn))
        self._add_method(admin_users_res, "GET", _lambda(self.admin_fn))
        self._add_method(admin_users_res, "POST", _lambda(self.admin_fn))
        self._add_method(admin_user_id_res, "PUT", _lambda(self.admin_fn))
        self._add_method(admin_user_id_res, "DELETE", _lambda(self.admin_fn))
        self._add_method(admin_metrics_res, "GET", _lambda(self.admin_fn))

        # ── /patients ──────────────────────────────────────────────────────────
        patients_res = self.api.root.add_resource("patients")
        patient_id_res = patients_res.add_resource("{patientId}")
        patient_treatments_res = patient_id_res.add_resource("treatments")
        patient_lab_reports_res = patient_id_res.add_resource("lab-reports")
        patient_discharge_res = patient_id_res.add_resource("discharge-summary")

        self._add_method(patient_id_res, "GET", _lambda(self.doctor_fn))
        self._add_method(patient_id_res, "PUT", _lambda(self.doctor_fn))
        self._add_method(patient_treatments_res, "GET", _lambda(self.doctor_fn))
        self._add_method(patient_lab_reports_res, "GET", _lambda(self.doctor_fn))
        self._add_method(patient_discharge_res, "POST", _lambda(self.doctor_fn))

        # ── /billing ───────────────────────────────────────────────────────────
        billing_res = self.api.root.add_resource("billing")
        invoices_res = billing_res.add_resource("invoices")
        invoice_id_res = invoices_res.add_resource("{invoiceId}")
        payments_res = billing_res.add_resource("payments")
        claims_res = billing_res.add_resource("claims")
        claim_id_res = claims_res.add_resource("{claimId}")
        revenue_res = billing_res.add_resource("revenue")

        self._add_method(invoices_res, "GET", _lambda(self.billing_fn))
        self._add_method(invoices_res, "POST", _lambda(self.billing_fn))
        self._add_method(invoice_id_res, "GET", _lambda(self.billing_fn))
        self._add_method(payments_res, "POST", _lambda(self.billing_fn))
        self._add_method(claims_res, "GET", _lambda(self.billing_fn))
        self._add_method(claims_res, "POST", _lambda(self.billing_fn))
        self._add_method(claim_id_res, "PUT", _lambda(self.billing_fn))
        self._add_method(revenue_res, "GET", _lambda(self.billing_fn))

        # ── /inventory ─────────────────────────────────────────────────────────
        inventory_res = self.api.root.add_resource("inventory")
        items_res = inventory_res.add_resource("items")
        item_id_res = items_res.add_resource("{itemId}")
        add_stock_res = item_id_res.add_resource("add-stock")
        consume_stock_res = item_id_res.add_resource("consume-stock")
        item_history_res = item_id_res.add_resource("history")
        alerts_res = inventory_res.add_resource("alerts")
        expiry_res = alerts_res.add_resource("expiry")
        po_res = inventory_res.add_resource("purchase-orders")
        po_id_res = po_res.add_resource("{poId}")

        self._add_method(items_res, "GET", _lambda(self.inventory_fn))
        self._add_method(add_stock_res, "POST", _lambda(self.inventory_fn))
        self._add_method(consume_stock_res, "POST", _lambda(self.inventory_fn))
        self._add_method(item_history_res, "GET", _lambda(self.inventory_fn))
        self._add_method(expiry_res, "GET", _lambda(self.inventory_fn))
        self._add_method(po_res, "GET", _lambda(self.inventory_fn))
        self._add_method(po_res, "POST", _lambda(self.inventory_fn))
        self._add_method(po_id_res, "PUT", _lambda(self.inventory_fn))

        # ── /ai ────────────────────────────────────────────────────────────────
        ai_res = self.api.root.add_resource("ai")
        predictions_res = ai_res.add_resource("predictions")
        patient_inflow_res = predictions_res.add_resource("patient-inflow")
        bed_occupancy_res = predictions_res.add_resource("bed-occupancy")
        inventory_demand_res = predictions_res.add_resource("inventory-demand")
        recommendations_res = ai_res.add_resource("recommendations")
        staffing_res = recommendations_res.add_resource("staffing")
        anomalies_res = ai_res.add_resource("anomalies")
        waiting_times_res = anomalies_res.add_resource("waiting-times")
        billing_fraud_res = anomalies_res.add_resource("billing-fraud")
        bottlenecks_res = anomalies_res.add_resource("bottlenecks")
        ai_query_res = ai_res.add_resource("query")
        readmission_res = ai_res.add_resource("readmission-metrics")

        self._add_method(patient_inflow_res, "GET", _lambda(self.ai_fn))
        self._add_method(bed_occupancy_res, "GET", _lambda(self.ai_fn))
        self._add_method(inventory_demand_res, "GET", _lambda(self.ai_fn))
        self._add_method(staffing_res, "GET", _lambda(self.ai_fn))
        self._add_method(waiting_times_res, "GET", _lambda(self.ai_fn))
        self._add_method(billing_fraud_res, "GET", _lambda(self.ai_fn))
        self._add_method(bottlenecks_res, "GET", _lambda(self.ai_fn))
        self._add_method(ai_query_res, "POST", _lambda(self.ai_fn))
        self._add_method(readmission_res, "GET", _lambda(self.ai_fn))

        # ── /reports ───────────────────────────────────────────────────────────
        reports_res = self.api.root.add_resource("reports")
        report_id_res = reports_res.add_resource("{reportId}")
        generate_res = reports_res.add_resource("generate")

        self._add_method(reports_res, "GET", _lambda(self.admin_fn))
        self._add_method(report_id_res, "GET", _lambda(self.admin_fn))
        self._add_method(generate_res, "POST", _lambda(self.admin_fn))

    # -------------------------------------------------------------------------
    # 37.2 – Usage plans / rate limiting
    # -------------------------------------------------------------------------

    def _setup_usage_plans(self):
        """Create usage plans for subscription tiers with per-client rate limits."""
        tiers = [
            {
                "id": "BasicUsagePlan",
                "name": f"Basic-{self.env_name}",
                "description": "Basic subscription tier",
                "throttle": apigateway.ThrottleSettings(rate_limit=10, burst_limit=20),
                "quota": apigateway.QuotaSettings(
                    limit=100,
                    period=apigateway.Period.DAY,
                ),
            },
            {
                "id": "StandardUsagePlan",
                "name": f"Standard-{self.env_name}",
                "description": "Standard subscription tier",
                "throttle": apigateway.ThrottleSettings(rate_limit=50, burst_limit=100),
                "quota": apigateway.QuotaSettings(
                    limit=1000,
                    period=apigateway.Period.DAY,
                ),
            },
            {
                "id": "PremiumUsagePlan",
                "name": f"Premium-{self.env_name}",
                "description": "Premium subscription tier",
                "throttle": apigateway.ThrottleSettings(rate_limit=200, burst_limit=400),
                "quota": apigateway.QuotaSettings(
                    limit=10000,
                    period=apigateway.Period.DAY,
                ),
            },
        ]

        self.usage_plans = {}
        self.api_keys = {}

        for tier in tiers:
            # Create API key for this tier
            api_key = self.api.add_api_key(
                tier["id"].replace("UsagePlan", "ApiKey"),
                api_key_name=f"HospitalManagement-{tier['name']}",
                description=f"API key for {tier['description']}",
            )
            self.api_keys[tier["id"]] = api_key

            # Create usage plan and associate with the deployment stage
            usage_plan = self.api.add_usage_plan(
                tier["id"],
                name=tier["name"],
                description=tier["description"],
                throttle=tier["throttle"],
                quota=tier["quota"],
                api_stages=[
                    apigateway.UsagePlanPerApiStage(
                        api=self.api,
                        stage=self.api.deployment_stage,
                    )
                ],
            )
            usage_plan.add_api_key(api_key)
            self.usage_plans[tier["id"]] = usage_plan

    # -------------------------------------------------------------------------
    # 37.3 – Canary deployment (prod only)
    # -------------------------------------------------------------------------

    def _setup_canary_deployment(self):
        """Configure canary deployment for the production stage."""
        cfn_stage = self.api.deployment_stage.node.default_child

        # Route 10 % of traffic to the canary (new deployment)
        cfn_stage.add_property_override(
            "CanarySettings",
            {
                "PercentTraffic": 10,
                "UseStageCache": False,
            },
        )

    # -------------------------------------------------------------------------
    # create_lambda_function helper (unchanged)
    # -------------------------------------------------------------------------

    def create_lambda_function(
        self,
        function_id: str,
        function_name: str,
        handler: str,
        code_path: str,
        environment: dict = None,
        reserved_concurrent_executions: int = None,
        retry_attempts: int = 2,
    ) -> lambda_.Function:
        """Create a Lambda function with standard configuration."""
        env_vars = {
            "TABLE_NAME": self.database_table.table_name,
            "AUDIT_TABLE_NAME": self.audit_table.table_name,
            "DOCUMENTS_BUCKET": self.documents_bucket.bucket_name,
            "EVENT_BUS_NAME": self.event_bus.event_bus_name,
            "ENV_NAME": self.env_name,
            "CLOUDWATCH_NAMESPACE": "HospitalManagement",
        }

        if environment:
            env_vars.update(environment)

        func = lambda_.Function(
            self,
            function_id,
            function_name=f"{function_name}-{self.env_name}",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler=handler,
            code=lambda_.Code.from_asset(code_path),
            role=self.lambda_role,
            layers=[self.shared_layer],
            memory_size=self.lambda_memory,
            timeout=Duration.seconds(self.lambda_timeout),
            environment=env_vars,
            tracing=lambda_.Tracing.ACTIVE,
            reserved_concurrent_executions=reserved_concurrent_executions,
            retry_attempts=retry_attempts,
            log_retention=logs.RetentionDays.ONE_MONTH if self.env_name == "dev" else logs.RetentionDays.SIX_MONTHS,
        )

        return func
