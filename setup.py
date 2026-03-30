"""Setup script for Hospital Management System"""
from setuptools import setup, find_packages

setup(
    name="hospital-management-system",
    version="0.1.0",
    description="AI-Powered Hospital Management System",
    packages=find_packages(where="lambda/layers/shared/python"),
    package_dir={"": "lambda/layers/shared/python"},
    python_requires=">=3.11",
    install_requires=[
        "boto3>=1.34.0",
        "pydantic>=2.5.0",
        "python-jose[cryptography]>=3.3.0",
        "requests>=2.31.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.4.3",
            "pytest-cov>=4.1.0",
            "pytest-mock>=3.12.0",
            "moto>=4.2.9",
            "black>=23.12.1",
            "flake8>=7.0.0",
            "mypy>=1.7.1",
        ],
    },
)
