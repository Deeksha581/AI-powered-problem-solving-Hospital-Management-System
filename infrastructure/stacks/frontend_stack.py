"""
Frontend Stack for AI-Powered Hospital Management System

This stack creates:
- S3 bucket for static website hosting
- CloudFront distribution with S3 origin
- SSL certificate for custom domain
- Cache policies for optimal performance
- Origin Access Control for security
"""

from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    aws_s3 as s3,
    aws_cloudfront as cloudfront,
    aws_cloudfront_origins as origins,
    aws_certificatemanager as acm,
    aws_route53 as route53,
    aws_route53_targets as targets,
    aws_iam as iam,
    CfnOutput
)
from constructs import Construct


class FrontendStack(Stack):
    """CDK Stack for React.js Frontend Deployment Infrastructure"""

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Environment configuration
        self.environment = self.node.try_get_context("environment") or "dev"
        self.domain_name = self.node.try_get_context("domain_name")
        self.certificate_arn = self.node.try_get_context("certificate_arn")

        # Create S3 bucket for static website hosting
        self.website_bucket = self._create_website_bucket()
        
        # Create CloudFront distribution
        self.distribution = self._create_cloudfront_distribution()
        
        # Create Route53 records if domain is provided
        if self.domain_name:
            self._create_route53_records()
        
        # Create outputs
        self._create_outputs()

    def _create_website_bucket(self) -> s3.Bucket:
        """Create S3 bucket for static website hosting"""
        bucket = s3.Bucket(
            self,
            "WebsiteBucket",
            bucket_name=f"hospital-system-frontend-{self.environment}-{self.account}",
            removal_policy=RemovalPolicy.DESTROY if self.environment == "dev" else RemovalPolicy.RETAIN,
            auto_delete_objects=True if self.environment == "dev" else False,
            versioned=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="DeleteIncompleteMultipartUploads",
                    abort_incomplete_multipart_upload_after=Duration.days(7)
                ),
                s3.LifecycleRule(
                    id="TransitionOldVersions",
                    noncurrent_version_transitions=[
                        s3.NoncurrentVersionTransition(
                            storage_class=s3.StorageClass.INFREQUENT_ACCESS,
                            transition_after=Duration.days(30)
                        ),
                        s3.NoncurrentVersionTransition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=Duration.days(90)
                        )
                    ],
                    noncurrent_version_expiration=Duration.days(365)
                )
            ]
        )

        return bucket

    def _create_cloudfront_distribution(self) -> cloudfront.Distribution:
        """Create CloudFront distribution with optimized caching"""
        
        # Create Origin Access Control
        oac = cloudfront.OriginAccessControl(
            self,
            "WebsiteOAC",
            description="OAC for Hospital System Frontend",
            origin_access_control_origin_type=cloudfront.OriginAccessControlOriginType.S3,
            signing=cloudfront.Signing.SIGV4_ALWAYS
        )

        # Create cache policies
        static_cache_policy = cloudfront.CachePolicy(
            self,
            "StaticAssetsCachePolicy",
            cache_policy_name=f"hospital-system-static-{self.environment}",
            comment="Cache policy for static assets (JS, CSS, images)",
            default_ttl=Duration.days(30),
            max_ttl=Duration.days(365),
            min_ttl=Duration.seconds(0),
            cookie_behavior=cloudfront.CacheCookieBehavior.none(),
            header_behavior=cloudfront.CacheHeaderBehavior.none(),
            query_string_behavior=cloudfront.CacheQueryStringBehavior.none(),
            enable_accept_encoding_gzip=True,
            enable_accept_encoding_brotli=True
        )

        html_cache_policy = cloudfront.CachePolicy(
            self,
            "HtmlCachePolicy",
            cache_policy_name=f"hospital-system-html-{self.environment}",
            comment="Cache policy for HTML files",
            default_ttl=Duration.hours(1),
            max_ttl=Duration.days(1),
            min_ttl=Duration.seconds(0),
            cookie_behavior=cloudfront.CacheCookieBehavior.none(),
            header_behavior=cloudfront.CacheHeaderBehavior.none(),
            query_string_behavior=cloudfront.CacheQueryStringBehavior.none(),
            enable_accept_encoding_gzip=True,
            enable_accept_encoding_brotli=True
        )

        # Create response headers policy for security
        response_headers_policy = cloudfront.ResponseHeadersPolicy(
            self,
            "SecurityHeadersPolicy",
            response_headers_policy_name=f"hospital-system-security-{self.environment}",
            comment="Security headers for Hospital System Frontend",
            security_headers_behavior=cloudfront.ResponseSecurityHeadersBehavior(
                content_type_options=cloudfront.ResponseHeadersContentTypeOptions(override=True),
                frame_options=cloudfront.ResponseHeadersFrameOptions(
                    frame_option=cloudfront.HeadersFrameOption.DENY,
                    override=True
                ),
                referrer_policy=cloudfront.ResponseHeadersReferrerPolicy(
                    referrer_policy=cloudfront.HeadersReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN,
                    override=True
                ),
                strict_transport_security=cloudfront.ResponseHeadersStrictTransportSecurity(
                    access_control_max_age=Duration.seconds(31536000),
                    include_subdomains=True,
                    preload=True,
                    override=True
                )
            ),
            custom_headers_behavior=cloudfront.ResponseCustomHeadersBehavior(
                custom_headers=[
                    cloudfront.ResponseCustomHeader(
                        header="X-Content-Type-Options",
                        value="nosniff",
                        override=True
                    ),
                    cloudfront.ResponseCustomHeader(
                        header="X-Frame-Options",
                        value="DENY",
                        override=True
                    ),
                    cloudfront.ResponseCustomHeader(
                        header="Content-Security-Policy",
                        value="default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self' https://api.hospital-system.com;",
                        override=True
                    )
                ]
            )
        )

        # Get certificate if provided
        certificate = None
        if self.certificate_arn:
            certificate = acm.Certificate.from_certificate_arn(
                self, "Certificate", self.certificate_arn
            )

        # Create CloudFront distribution
        distribution = cloudfront.Distribution(
            self,
            "WebsiteDistribution",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3Origin(
                    self.website_bucket,
                    origin_access_control=oac
                ),
                cache_policy=html_cache_policy,
                response_headers_policy=response_headers_policy,
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                allowed_methods=cloudfront.AllowedMethods.ALLOW_GET_HEAD,
                cached_methods=cloudfront.CachedMethods.CACHE_GET_HEAD
            ),
            additional_behaviors={
                "/static/*": cloudfront.BehaviorOptions(
                    origin=origins.S3Origin(
                        self.website_bucket,
                        origin_access_control=oac
                    ),
                    cache_policy=static_cache_policy,
                    response_headers_policy=response_headers_policy,
                    viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                    allowed_methods=cloudfront.AllowedMethods.ALLOW_GET_HEAD,
                    cached_methods=cloudfront.CachedMethods.CACHE_GET_HEAD
                ),
                "*.js": cloudfront.BehaviorOptions(
                    origin=origins.S3Origin(
                        self.website_bucket,
                        origin_access_control=oac
                    ),
                    cache_policy=static_cache_policy,
                    response_headers_policy=response_headers_policy,
                    viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                    allowed_methods=cloudfront.AllowedMethods.ALLOW_GET_HEAD,
                    cached_methods=cloudfront.CachedMethods.CACHE_GET_HEAD
                ),
                "*.css": cloudfront.BehaviorOptions(
                    origin=origins.S3Origin(
                        self.website_bucket,
                        origin_access_control=oac
                    ),
                    cache_policy=static_cache_policy,
                    response_headers_policy=response_headers_policy,
                    viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                    allowed_methods=cloudfront.AllowedMethods.ALLOW_GET_HEAD,
                    cached_methods=cloudfront.CachedMethods.CACHE_GET_HEAD
                )
            },
            default_root_object="index.html",
            error_responses=[
                cloudfront.ErrorResponse(
                    http_status=404,
                    response_http_status=200,
                    response_page_path="/index.html",
                    ttl=Duration.minutes(5)
                ),
                cloudfront.ErrorResponse(
                    http_status=403,
                    response_http_status=200,
                    response_page_path="/index.html",
                    ttl=Duration.minutes(5)
                )
            ],
            domain_names=[self.domain_name] if self.domain_name else None,
            certificate=certificate,
            minimum_protocol_version=cloudfront.SecurityPolicyProtocol.TLS_V1_2_2021,
            http_version=cloudfront.HttpVersion.HTTP2_AND_3,
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
            enable_ipv6=True,
            comment=f"Hospital System Frontend Distribution - {self.environment}"
        )

        # Grant CloudFront access to S3 bucket
        self.website_bucket.add_to_resource_policy(
            iam.PolicyStatement(
                sid="AllowCloudFrontServicePrincipal",
                effect=iam.Effect.ALLOW,
                principals=[iam.ServicePrincipal("cloudfront.amazonaws.com")],
                actions=["s3:GetObject"],
                resources=[f"{self.website_bucket.bucket_arn}/*"],
                conditions={
                    "StringEquals": {
                        "AWS:SourceArn": f"arn:aws:cloudfront::{self.account}:distribution/{distribution.distribution_id}"
                    }
                }
            )
        )

        return distribution

    def _create_route53_records(self) -> None:
        """Create Route53 records for custom domain"""
        if not self.domain_name:
            return

        # Get hosted zone
        hosted_zone = route53.HostedZone.from_lookup(
            self,
            "HostedZone",
            domain_name=self.domain_name
        )

        # Create A record
        route53.ARecord(
            self,
            "WebsiteARecord",
            zone=hosted_zone,
            record_name=self.domain_name,
            target=route53.RecordTarget.from_alias(
                targets.CloudFrontTarget(self.distribution)
            )
        )

        # Create AAAA record for IPv6
        route53.AaaaRecord(
            self,
            "WebsiteAAAARecord",
            zone=hosted_zone,
            record_name=self.domain_name,
            target=route53.RecordTarget.from_alias(
                targets.CloudFrontTarget(self.distribution)
            )
        )

    def _create_outputs(self) -> None:
        """Create CloudFormation outputs"""
        CfnOutput(
            self,
            "WebsiteBucketName",
            value=self.website_bucket.bucket_name,
            description="S3 bucket name for website hosting"
        )

        CfnOutput(
            self,
            "WebsiteBucketArn",
            value=self.website_bucket.bucket_arn,
            description="S3 bucket ARN for website hosting"
        )

        CfnOutput(
            self,
            "DistributionId",
            value=self.distribution.distribution_id,
            description="CloudFront distribution ID"
        )

        CfnOutput(
            self,
            "DistributionDomainName",
            value=self.distribution.distribution_domain_name,
            description="CloudFront distribution domain name"
        )

        CfnOutput(
            self,
            "WebsiteUrl",
            value=f"https://{self.domain_name}" if self.domain_name else f"https://{self.distribution.distribution_domain_name}",
            description="Website URL"
        )