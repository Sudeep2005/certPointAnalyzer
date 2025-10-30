"""Setup script for the certification credit point system."""

from setuptools import setup, find_packages

setup(
    name="certification-credit-system",
    version="1.0.0",
    description="LangGraph-based certification credit point system with Credly scraping",
    author="Development Team",
    packages=find_packages(),
    install_requires=[
        "langgraph>=0.2.16",
        "langchain>=0.3.0", 
        "langchain-groq>=0.2.0",
        "langsmith>=0.1.129",
        "selenium>=4.25.0",
        "webdriver-manager>=4.0.2",
        "python-dotenv>=1.0.1",
        "pydantic>=2.9.2",
        "typing-extensions>=4.12.2",
        "aiosqlite>=0.20.0"
    ],
    python_requires=">=3.8",
    entry_points={
        "console_scripts": [
            "cert-system=run_studio:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
)