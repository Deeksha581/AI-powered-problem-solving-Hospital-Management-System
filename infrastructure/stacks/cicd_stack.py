"""
CDK CI/CD Pipeline Stack for AI-Powered Hospital Management System

This stack creates:
- CodePipeline for CDK deployments
- CodeBuild for CDK synth and deploy
- S3 bucket for pipeline artifacts
- Manual approval gate for production deployments
- IAM roles and policies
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
    CfnOutput,
)
from constructs import Construct


class CicdStack(Stack):
    """CDK Stack for CDK Deployment Pipeline"""

    def __init__(self, scope: Construct, construct_id: str, env_name: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.env_name = env_name

        # Create artifacts bucket
        self.artifacts_bucket = self._create_artifacts_bucket()

        # Create CodeBuild projects
        self.synth_project = self._create_synth_project()
        self.deploy_project = self._create_deploy_project()

        # Create CodePipeline
        self.pipeline = self._create_pipeline()

        # Create outputs
        self._create_outputs()

    def _create_artifacts_bucket(self) -> s3.Bucket:
        """Create S3 bucket for pipeline artifacts"""
        return s3.Bucket(
            self,
            "ArtifactsBucket",
            bucket_name=f"hospital-system-cdk-artifacts-{self.env_name}-{self.account}",
            removal_policy=RemovalPolicy.DESTROY if self.env_name == "dev" else RemovalPolicy.RETAIN,
            auto_delete_objects=self.env_name == "dev",
            versioned=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="DeleteOldArtifacts",
                    expiration=Duration.days(30),
                    noncurrent_version_expiration=Duration.days(7),
                )
            ],
        )

    def _create_codebuild_role(self, role_id: str) -> iam.Role:
        """Create IAM role for CodeBuild with CDK deployment permissions"""
        return iam.Role(
            self,
            role_id,
            assumed_by=iam.ServicePrincipal("codebuild.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("CloudWatchLogsFullAccess"),
            ],
            inline_policies={
                "CdkDeployPolicy": iam.PolicyDocument(
                    statements=[
                        # S3 artifacts access
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "s3:GetObject",
                                "s3:GetObjectVersion",
                                "s3:PutObject",
                                "s3:DeleteObject",
                                "s3:ListBucket",
                                "s3:GetBucketVersioning",
                            ],
                            resources=[
                                self.artifacts_bucket.bucket_arn,
                                f"{self.artifacts_bucket.bucket_arn}/*",
                            ],
                        ),
                        # CloudFormation operations for CDK deploy
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "cloudformation:CreateStack",
                                "cloudformation:UpdateStack",
                                "cloudformation:DeleteStack",
                                "cloudformation:DescribeStacks",
                                "cloudformation:DescribeStackEvents",
                                "cloudformation:DescribeStackResources",
                                "cloudformation:GetTemplate",
                                "cloudformation:ValidateTemplate",
                                "cloudformation:CreateChangeSet",
                                "cloudformation:ExecuteChangeSet",
                                "cloudformation:DescribeChangeSet",
                                "cloudformation:DeleteChangeSet",
                                "cloudformation:ListStacks",
                                "cloudformation:GetStackPolicy",
                                "cloudformation:SetStackPolicy",
                            ],
                            resources=["*"],
                        ),
                        # IAM permissions for CDK bootstrap and stack roles
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "iam:CreateRole",
                                "iam:DeleteRole",
                                "iam:AttachRolePolicy",
                                "iam:DetachRolePolicy",
                                "iam:PutRolePolicy",
                                "iam:DeleteRolePolicy",
                                "iam:GetRole",
                                "iam:GetRolePolicy",
                                "iam:PassRole",
                                "iam:ListRolePolicies",
                                "iam:ListAttachedRolePolicies",
                                "iam:TagRole",
                                "iam:UntagRole",
                                "iam:CreateInstanceProfile",
                                "iam:DeleteInstanceProfile",
                                "iam:AddRoleToInstanceProfile",
                                "iam:RemoveRoleFromInstanceProfile",
                            ],
                            resources=["*"],
                        ),
                        # SSM parameter access
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "ssm:GetParameter",
                                "ssm:GetParameters",
                                "ssm:PutParameter",
                                "ssm:DeleteParameter",
                            ],
                            resources=[
                                f"arn:aws:ssm:{self.region}:{self.account}:parameter/cdk-bootstrap/*",
                                f"arn:aws:ssm:{self.region}:{self.account}:parameter/hospital-system/*",
                            ],
                        ),
                        # ECR access for CDK assets
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "ecr:GetAuthorizationToken",
                                "ecr:BatchCheckLayerAvailability",
                                "ecr:GetDownloadUrlForLayer",
                                "ecr:BatchGetImage",
                            ],
                            resources=["*"],
                        ),
                        # STS for CDK role assumption
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=["sts:AssumeRole"],
                            resources=[
                                f"arn:aws:iam::{self.account}:role/cdk-*",
                            ],
                        ),
                    ]
                )
            },
        )

    def _create_synth_project(self) -> codebuild.Project:
        """Create CodeBuild project for CDK synth"""
        role = self._create_codebuild_role("SynthRole")

        return codebuild.Project(
            self,
            "SynthProject",
            project_name=f"hospital-system-cdk-synth-{self.env_name}",
            description="CDK synth for Hospital Management System infrastructure",
            role=role,
            environment=codebuild.BuildEnvironment(
                build_image=codebuild.LinuxBuildImage.STANDARD_7_0,
                compute_type=codebuild.ComputeType.SMALL,
                environment_variables={
                    "ENV_NAME": codebuild.BuildEnvironmentVariable(value=self.env_name),
                },
            ),
            build_spec=codebuild.BuildSpec.from_object({
                "version": "0.2",
                "phases": {
                    "install": {
                        "runtime-versions": {"python": "3.11"},
                        "commands": ["pip install -r requirements.txt"],
                    },
                    "build": {
                        "commands": ["cdk synth"],
                    },
                },
                "artifacts": {
                    "base-directory": "cdk.out",
                    "files": ["**/*"],
                },
            }),
            timeout=Duration.minutes(30),
        )

    def _create_deploy_project(self) -> codebuild.Project:
        """Create CodeBuild project for CDK deploy"""
        role = self._create_codebuild_role("DeployRole")

        return codebuild.Project(
            self,
            "DeployProject",
            project_name=f"hospital-system-cdk-deploy-{self.env_name}",
            description="CDK deploy for Hospital Management System infrastructure",
            role=role,
            environment=codebuild.BuildEnvironment(
                build_image=codebuild.LinuxBuildImage.STANDARD_7_0,
                compute_type=codebuild.ComputeType.SMALL,
                environment_variables={
                    "ENV_NAME": codebuild.BuildEnvironmentVariable(value=self.env_name),
                },
            ),
            build_spec=codebuild.BuildSpec.from_object({
                "version": "0.2",
                "phases": {
                    "install": {
                        "runtime-versions": {"python": "3.11"},
                        "commands": ["pip install -r requirements.txt"],
                    },
                    "build": {
                        "commands": [
                            "cdk deploy --all --require-approval never -c env=$ENV_NAME"
                        ],
                    },
                },
            }),
            timeout=Duration.minutes(60),
        )

    def _create_pipeline(self) -> codepipeline.Pipeline:
        """Create CodePipeline for CDK deployments"""

        # Pipeline role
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
                                "s3:GetBucketVersioning",
                            ],
                            resources=[
                                self.artifacts_bucket.bucket_arn,
                                f"{self.artifacts_bucket.bucket_arn}/*",
                            ],
                        ),
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=[
                                "codebuild:BatchGetBuilds",
                                "codebuild:StartBuild",
                            ],
                            resources=[
                                self.synth_project.project_arn,
                                self.deploy_project.project_arn,
                            ],
                        ),
                        iam.PolicyStatement(
                            effect=iam.Effect.ALLOW,
                            actions=["sns:Publish"],
                            resources=["*"],
                        ),
                    ]
                )
            },
        )

        source_output = codepipeline.Artifact("SourceOutput")
        synth_output = codepipeline.Artifact("SynthOutput")

        # Build pipeline stages
        stages = [
            # Source stage: poll S3 for source.zip
            codepipeline.StageProps(
                stage_name="Source",
                actions=[
                    codepipeline_actions.S3SourceAction(
                        action_name="Source",
                        bucket=self.artifacts_bucket,
                        bucket_key="source.zip",
                        output=source_output,
                        trigger=codepipeline_actions.S3Trigger.POLL,
                    )
                ],
            ),
            # Synth stage: run cdk synth
            codepipeline.StageProps(
                stage_name="Synth",
                actions=[
                    codepipeline_actions.CodeBuildAction(
                        action_name="CdkSynth",
                        project=self.synth_project,
                        input=source_output,
                        outputs=[synth_output],
                    )
                ],
            ),
        ]

        # Manual approval stage for production
        if self.env_name == "prod":
            stages.append(
                codepipeline.StageProps(
                    stage_name="ManualApproval",
                    actions=[
                        codepipeline_actions.ManualApprovalAction(
                            action_name="ApproveDeployment",
                            additional_information=(
                                "Please review the CDK synth output and approve "
                                "the production deployment."
                            ),
                        )
                    ],
                )
            )

        # Deploy stage: run cdk deploy --all
        stages.append(
            codepipeline.StageProps(
                stage_name="Deploy",
                actions=[
                    codepipeline_actions.CodeBuildAction(
                        action_name="CdkDeploy",
                        project=self.deploy_project,
                        input=source_output,
                    )
                ],
            )
        )

        return codepipeline.Pipeline(
            self,
            "Pipeline",
            pipeline_name=f"hospital-system-cdk-{self.env_name}",
            role=pipeline_role,
            artifact_bucket=self.artifacts_bucket,
            stages=stages,
            # Retain previous pipeline executions to support rollback
            restart_execution_on_update=False,
        )

    def _create_outputs(self) -> None:
        """Create CloudFormation outputs"""
        CfnOutput(
            self,
            "PipelineName",
            value=self.pipeline.pipeline_name,
            description="CDK deployment pipeline name",
        )
        CfnOutput(
            self,
            "SynthProjectName",
            value=self.synth_project.project_name,
            description="CDK synth CodeBuild project name",
        )
        CfnOutput(
            self,
            "DeployProjectName",
            value=self.deploy_project.project_name,
            description="CDK deploy CodeBuild project name",
        )
        CfnOutput(
            self,
            "ArtifactsBucketName",
            value=self.artifacts_bucket.bucket_name,
            description="CDK pipeline artifacts bucket name",
        )
