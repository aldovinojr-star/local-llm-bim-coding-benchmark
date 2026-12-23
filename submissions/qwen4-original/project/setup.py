"""Setup configuration for bim_qa package."""

from setuptools import setup, find_packages

setup(
    name="bim_qa",
    version="1.0.0",
    description="BIM Quality Assurance/Quality Control validation engine",
    author="BIM QA Team",
    packages=find_packages(),
    python_requires=">=3.11",
    install_requires=[],
    extras_require={
        "dev": ["pytest>=7.0.0"],
    },
    entry_points={
        "console_scripts": [
            "bimqa=bim_qa.cli:main",
        ],
    },
)