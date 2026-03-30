"""CloudWatch Monitoring Stack for Hospital Management System"""
from aws_cdk import (
    Stack,
    Duration,
    aws_cloudwatch as cloudwatch,
    aws_cloudwatch_actions as cw_actions,
    aws_sns as sns,
    aws_apigateway as apigateway,
    aws_dynamodb as dynamodb,
)
from constructs import Construct


class MonitoringStack(Stack):
    """Stack for CloudWatch dashboards and alarms"""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        env_name: str,
        api_gateway: apigateway.RestApi,
        database_table: dynamodb.Table,
        lambda_functions: list = None,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.lambda_functions = lambda_functions or []

        # Create SNS topic for alarms
        self.alarm_topic = sns.Topic(
            self,
            "AlarmTopic",
            topic_name=f"HospitalManagement-Alarms-{env_name}",
            display_name="Hospital Management System Alarms",
        )

        # Create CloudWatch Dashboard
        self.dashboard = cloudwatch.Dashboard(
            self,
            "SystemDashboard",
            dashboard_name=f"HospitalManagement-{env_name}",
        )

        # API Gateway metrics
        api_requests_metric = cloudwatch.Metric(
            namespace="AWS/ApiGateway",
            metric_name="Count",
            dimensions_map={"ApiName": api_gateway.rest_api_name},
            statistic="Sum",
            period=Duration.minutes(5),
        )

        api_latency_metric = cloudwatch.Metric(
            namespace="AWS/ApiGateway",
            metric_name="Latency",
            dimensions_map={"ApiName": api_gateway.rest_api_name},
            statistic="Average",
            period=Duration.minutes(5),
        )

        api_errors_metric = cloudwatch.Metric(
            namespace="AWS/ApiGateway",
            metric_name="5XXError",
            dimensions_map={"ApiName": api_gateway.rest_api_name},
            statistic="Sum",
            period=Duration.minutes(5),
        )

        # DynamoDB metrics
        db_read_throttle_metric = cloudwatch.Metric(
            namespace="AWS/DynamoDB",
            metric_name="ReadThrottleEvents",
            dimensions_map={"TableName": database_table.table_name},
            statistic="Sum",
            period=Duration.minutes(5),
        )

        db_write_throttle_metric = cloudwatch.Metric(
            namespace="AWS/DynamoDB",
            metric_name="WriteThrottleEvents",
            dimensions_map={"TableName": database_table.table_name},
            statistic="Sum",
            period=Duration.minutes(5),
        )

        # Add widgets to dashboard
        self.dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="API Gateway Requests",
                left=[api_requests_metric],
                width=12,
            ),
            cloudwatch.GraphWidget(
                title="API Gateway Latency",
                left=[api_latency_metric],
                width=12,
            ),
        )

        self.dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="API Gateway 5XX Errors",
                left=[api_errors_metric],
                width=12,
            ),
            cloudwatch.GraphWidget(
                title="DynamoDB Throttle Events",
                left=[db_read_throttle_metric, db_write_throttle_metric],
                width=12,
            ),
        )

        # Add custom metrics for response time percentiles
        response_time_p95_metric = cloudwatch.Metric(
            namespace="HospitalManagement",
            metric_name="ResponseTimePercentile",
            dimensions_map={"Environment": env_name},
            statistic="p95",
            period=Duration.minutes(5),
        )

        slow_query_metric = cloudwatch.Metric(
            namespace="HospitalManagement",
            metric_name="SlowQuery",
            dimensions_map={"Environment": env_name},
            statistic="Sum",
            period=Duration.minutes(5),
        )

        self.dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="Response Time 95th Percentile",
                left=[response_time_p95_metric],
                width=12,
            ),
            cloudwatch.GraphWidget(
                title="Slow Queries (>1s)",
                left=[slow_query_metric],
                width=12,
            ),
        )

        # Create alarms
        
        # API Gateway 5XX error alarm
        api_error_alarm = cloudwatch.Alarm(
            self,
            "ApiErrorAlarm",
            alarm_name=f"HospitalManagement-API-5XX-{env_name}",
            metric=api_errors_metric,
            threshold=10,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="API Gateway 5XX errors exceeded threshold",
        )
        api_error_alarm.add_alarm_action(cw_actions.SnsAction(self.alarm_topic))

        # API Gateway latency alarm
        api_latency_alarm = cloudwatch.Alarm(
            self,
            "ApiLatencyAlarm",
            alarm_name=f"HospitalManagement-API-Latency-{env_name}",
            metric=api_latency_metric,
            threshold=2000,  # 2 seconds
            evaluation_periods=3,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="API Gateway latency exceeded 2 seconds",
        )
        api_latency_alarm.add_alarm_action(cw_actions.SnsAction(self.alarm_topic))

        # DynamoDB throttle alarm
        db_throttle_alarm = cloudwatch.Alarm(
            self,
            "DbThrottleAlarm",
            alarm_name=f"HospitalManagement-DB-Throttle-{env_name}",
            metric=db_read_throttle_metric,
            threshold=5,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="DynamoDB throttling events detected",
        )
        db_throttle_alarm.add_alarm_action(cw_actions.SnsAction(self.alarm_topic))

        # Response time 95th percentile alarm
        response_time_p95_alarm = cloudwatch.Alarm(
            self,
            "ResponseTimeP95Alarm",
            alarm_name=f"HospitalManagement-ResponseTime-P95-{env_name}",
            metric=response_time_p95_metric,
            threshold=2000,  # 2 seconds
            evaluation_periods=3,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="95th percentile response time exceeded 2 seconds",
        )
        response_time_p95_alarm.add_alarm_action(cw_actions.SnsAction(self.alarm_topic))

        # Slow query alarm
        slow_query_alarm = cloudwatch.Alarm(
            self,
            "SlowQueryAlarm",
            alarm_name=f"HospitalManagement-SlowQuery-{env_name}",
            metric=slow_query_metric,
            threshold=10,  # More than 10 slow queries in 5 minutes
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="High number of slow queries detected",
        )
        slow_query_alarm.add_alarm_action(cw_actions.SnsAction(self.alarm_topic))

        # Lambda error rate monitoring
        # Create composite alarm for Lambda error rates across all functions
        lambda_error_metric = cloudwatch.Metric(
            namespace="AWS/Lambda",
            metric_name="Errors",
            statistic="Sum",
            period=Duration.minutes(5),
        )

        lambda_invocation_metric = cloudwatch.Metric(
            namespace="AWS/Lambda",
            metric_name="Invocations",
            statistic="Sum",
            period=Duration.minutes(5),
        )

        # Lambda error rate alarm (>5%)
        lambda_error_rate_alarm = cloudwatch.Alarm(
            self,
            "LambdaErrorRateAlarm",
            alarm_name=f"HospitalManagement-Lambda-ErrorRate-{env_name}",
            metric=cloudwatch.MathExpression(
                expression="(errors / invocations) * 100",
                using_metrics={
                    "errors": lambda_error_metric,
                    "invocations": lambda_invocation_metric,
                },
            ),
            threshold=5,  # 5% error rate
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="Lambda error rate exceeded 5%",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )
        lambda_error_rate_alarm.add_alarm_action(cw_actions.SnsAction(self.alarm_topic))

        # DynamoDB write throttle alarm
        db_write_throttle_alarm = cloudwatch.Alarm(
            self,
            "DbWriteThrottleAlarm",
            alarm_name=f"HospitalManagement-DB-WriteThrottle-{env_name}",
            metric=db_write_throttle_metric,
            threshold=5,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_description="DynamoDB write throttling events detected - auto-scaling triggered",
        )
        db_write_throttle_alarm.add_alarm_action(cw_actions.SnsAction(self.alarm_topic))

        # Add Lambda and DynamoDB metrics to dashboard
        self.dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="Lambda Errors",
                left=[lambda_error_metric],
                width=12,
            ),
            cloudwatch.GraphWidget(
                title="Lambda Invocations",
                left=[lambda_invocation_metric],
                width=12,
            ),
        )

        # Add system health summary widget
        self.dashboard.add_widgets(
            cloudwatch.AlarmStatusWidget(
                title="System Health Alarms",
                alarms=[
                    api_error_alarm,
                    api_latency_alarm,
                    db_throttle_alarm,
                    db_write_throttle_alarm,
                    response_time_p95_alarm,
                    slow_query_alarm,
                    lambda_error_rate_alarm,
                ],
                width=24,
            ),
        )
