"""
Frontend CI/CD Stack for AI-Powered Hospital Management System

This stack creates:
- CodePipeline for automated deployments
- CodeBuild for React build process
- S3 bucket for pipeline artifacts
- IAM roles and policies
- CloudFront invalidation automation
"""

from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    aws_s3 as s3,
    aws_codebuild as codebuild,
    aws_codepipeline as codepipeline,
    aws_codepipeline_actions as codepipeline_actions,
    aws_iam as iam,
    aws_ssm as ssm,
    CfnOutput
)
from constructs import Construct


class FrontendCicdStack(Stack):
    """CDK Stack for Frontend CI/CD Pipeline"""

    def __init__(
        self, 
        scope: Construct, 
        construct_id: str, 
        website_bucket: s3.Bucket,
        distribution_id: str,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.website_bucket = website_bucket
        self.distribution_id = distribution_id
        self.environment = self.node.try_get_context("environment") or "dev"
        
        # Create artifacts bucket
        self.artifacts_bucket = self._create_artifacts_bucket()
        
        # Create CodeBuild project
        self.build_project = self._create_build_project()
        
        # Create CodePipeline
        self.pipeline = self._create_pipeline()
        
        # Create outputs
        self._create_outputs()

    def _create_artifacts_bucket(self) -> s3.Bucket:
        """Create S3 bucket for pipeline artifacts"""
        bucket = s3.Bucket(
            self,
            "ArtifactsBucket",
            bucket_name=f"hospital-system-pipeline-artifacts-{self.environment}-{self.account}",
            removal_policy=RemovalPolicy.DESTROY if self.environment == "dev" else RemovalPolicy.RETAIN,
            auto_delete_objects=True if self.environment == "dev" else False,
            versioned=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="DeleteOldArtifacts",
                    expiration=Duration.days(30),
                    noncurrent_version_expiration=Duration.days(7)
                )
            ]
        )
        return bucket

    def _create_build_project(self) -> codebuild.Project:
        """Create CodeBuild project for React build"""
        
        # Create build role
        build_role = iam.Role(
            self,
            "BuildRole",
            assumed_by=iam.ServicePrincipal("codebuild.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("CloudWatchLogsFullAccess")
            ],
            inline_policies={
                "BuildPolicy": iam.PolicyDocument(
                    statements=[
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "s3:GetObject",
                                "s3:GetObjectVersion",
                                "s3:PutObject",
                                "s3:DeleteObject"
                            ],
                            resources=[
                                f"{self.artifacts_bucket.bucket_arn}/*",
                                f"{self.website_bucket.bucket_arn}/*"
                            ]
                        ),
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "s3:ListBucket"
                            ],
                            resources=[
                                self.artifacts_bucket.bucket_arn,
                                self.website_bucket.bucket_arn
                            ]
                        ),
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "cloudfront:CreateInvalidation"
                            ],
                            resources=[
                                f"arn:aws:cloudfront::{self.account}:distribution/{self.distribution_id}"
                            ]
                        ),
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "ssm:GetParameter",
                                "ssm:GetParameters"
                            ],
                            resources=[
                                f"arn:aws:ssm:{self.region}:{self.account}:parameter/hospital-system/{self.environment}/*"
                            ]
                        )
                    ]
                )
            }
        )

        # Create build project
        project = codebuild.Project(
            self,
            "BuildProject",
            project_name=f"hospital-system-frontend-{self.environment}",
            description="Build project for Hospital System React frontend",
            role=build_role,
            environment=codebuild.BuildEnvironment(
                build_image=codebuild.LinuxBuildImage.STANDARD_7_0,
                compute_type=codebuild.ComputeType.SMALL,
                environment_variables={
                    "ENVIRONMENT": codebuild.BuildEnvironmentVariable(
                        value=self.environment
                    ),
                    "WEBSITE_BUCKET": codebuild.BuildEnvironmentVariable(
                        value=self.website_bucket.bucket_name
                    ),
                    "DISTRIBUTION_ID": codebuild.BuildEnvironmentVariable(
                        value=self.distribution_id
                    ),
                    "AWS_DEFAULT_REGION": codebuild.BuildEnvironmentVariable(
                        value=self.region
                    )
                }
            ),
            build_spec=codebuild.BuildSpec.from_object({
                "version": "0.2",
                "phases": {
                    "install": {
                        "runtime-versions": {
                            "nodejs": "18"
                        },
                        "commands": [
                            "echo Installing dependencies...",
                            "cd frontend",
                            "npm ci"
                        ]
                    },
                    "pre_build": {
                        "commands": [
                            "echo Setting up environment...",
                            "export REACT_APP_API_URL=$(aws ssm get-parameter --name /hospital-system/$ENVIRONMENT/api-url --query 'Parameter.Value' --output text 2>/dev/null || echo 'https://api.hospital-system.com')",
                            "export REACT_APP_COGNITO_USER_POOL_ID=$(aws ssm get-parameter --name /hospital-system/$ENVIRONMENT/cognito-user-pool-id --query 'Parameter.Value' --output text 2>/dev/null || echo '')",
                            "export REACT_APP_COGNITO_CLIENT_ID=$(aws ssm get-parameter --name /hospital-system/$ENVIRONMENT/cognito-client-id --query 'Parameter.Value' --output text 2>/dev/null || echo '')",
                            "export REACT_APP_AWS_REGION=$AWS_DEFAULT_REGION",
                            "echo Environment variables set"
                        ]
                    },
                    "build": {
                        "commands": [
                            "echo Building React application...",
                            "npm run build",
                            "echo Build completed successfully"
                        ]
                    },
                    "post_build": {
                        "commands": [
                            "echo Deploying to S3...",
                            "aws s3 sync dist/ s3://$WEBSITE_BUCKET --delete --cache-control 'max-age=31536000' --exclude '*.html'",
                            "aws s3 sync dist/ s3://$WEBSITE_BUCKET --delete --cache-control 'max-age=3600' --include '*.html'",
                            "echo Creating CloudFront invalidation...",
                            "aws cloudfront create-invalidation --distribution-id $DISTRIBUTION_ID --paths '/*'",
                            "echo Deployment completed successfully"
                        ]
                    }
                },
                "artifacts": {
                    "files": [
                        "**/*"
                    ],
                    "base-directory": "frontend/dist"
                }
            }),
            timeout=Duration.minutes(30)
        )

        return project

    def _create_pipeline(self) -> codepipeline.Pipeline:
        """Create CodePipeline for automated deployment"""
        
        # Create pipeline role
        pipeline_role = iam.Role(
            self,
            "PipelineRole",
            assumed_by=iam.ServicePrincipal("codepipeline.amazonaws.com"),
            inline_policies={
                "PipelinePolicy": iam.PolicyDocument(
                    statements=[
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "s3:GetObject",
                                "s3:GetObjectVersion",
                                "s3:PutObject",
                                "s3:GetBucketVersioning"
                            ],
                            resources=[
                                f"{self.artifacts_bucket.bucket_arn}/*",
                                self.artifacts_bucket.bucket_arn
                            ]
                        ),
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "codebuild:BatchGetBuilds",
                                "codebuild:StartBuild"
                            ],
                            resources=[
                                self.build_project.project_arn
                            ]
                        )
                    ]
                )
            }
        )

        # Create source output
        source_output = codepipeline.Artifact("SourceOutput")
        build_output = codepipeline.Artifact("BuildOutput")

        # Create pipeline
        pipeline = codepipeline.Pipeline(
            self,
            "Pipeline",
            pipeline_name=f"hospital-system-frontend-{self.environment}",
            role=pipeline_role,
            artifact_bucket=self.artifacts_bucket,
            stages=[
                codepipeline.StageProps(
                    stage_name="Source",
                    actions=[
                        codepipeline_actions.S3SourceAction(
                            action_name="Source",
                            bucket=self.artifacts_bucket,
                            bucket_key="source.zip",
                            output=source_output,
                            trigger=codepipeline_actions.S3Trigger.POLL
                        )
                    ]
                ),
                codepipeline.StageProps(
                    stage_name="Build",
                    actions=[
                        codepipeline_actions.CodeBuildAction(
                            action_name="Build",
                            project=self.build_project,
                            input=source_output,
                            outputs=[build_output]
                        )
                    ]
                )
            ]
        )

        return pipeline

    def _create_outputs(self) -> None:
        """Create CloudFormation outputs"""
        CfnOutput(
            self,
            "PipelineName",
            value=self.pipeline.pipeline_name,
            description="CodePipeline name"
        )

        CfnOutput(
            self,
            "BuildProjectName",
            value=self.build_project.project_name,
            description="CodeBuild project name"
        )

        CfnOutput(
            self,
            "ArtifactsBucketName",
            value=self.artifacts_bucket.bucket_name,
            description="Pipeline artifacts bucket name"
        )