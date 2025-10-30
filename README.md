🎓 Certification Credit Point System
A comprehensive multi-agent LangGraph application that scrapes Credly badge URLs, analyzes certifications, and calculates credit points using a configurable point mapping system.

🌟 Features
Multi-Agent Architecture
🔍 CertificationAnalystAgent: Scrapes and analyzes Credly badges
🧮 PointsCalculatorAgent: Calculates and explains point allocations
💬 ConversationManagerAgent: Manages natural language responses
🎯 Interactive Chat Interface: Conversational certification discussions
Core Capabilities
Web Scraping: Selenium-based Credly badge extraction
Point Calculation: Configurable rule-based point system
Expiration Checking: Validates certification status
Database Storage: SQLite for persistence and analytics
LangGraph Workflow: Multi-agent orchestration
LangSmith Tracing: Full observability and debugging
📊 Point System
Certification Type	Points	Examples
Professional/Specialty	10	AWS Solutions Architect Professional, Azure Expert
Associate/HashiCorp	5	AWS Associate, HashiCorp Terraform Associate
All Others	2.5	Cloud Practitioner, Fundamentals
🚀 Quick Start
1. Environment Setup
# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env

# Add your API keys to .env
GROQ_API_KEY=your_groq_key_here
LANGSMITH_API_KEY=your_langsmith_key_here
2. Run Sample Executions
# Test the complete system
python run_langgraph_studio.py

# Run chat interface demo
python -m src.chat_interface

# Test individual components
python test_system.py
3. LangGraph Studio
# Load the studio app
python langgraph_studio_app.py

# Use sample inputs for testing
# Check SAMPLE_INPUTS in langgraph_studio_app.py
💬 Sample Interactions
Expired Certification
User: https://www.credly.com/badges/e192db17-f8c5-46aa-8f99-8a565223f1d6
System: Sorry, your cert has expired. So you won't get any credit points. But otherwise you would have stood to obtain 5 credit points for your Hashicorp Terraform Cert
Valid Certification
User: https://www.credly.com/badges/90ee2ee9-f6cf-4d9b-8a52-f631d8644d58
System: I see that this is an AWS AI Practitioner cert. And it is still valid. So you can be granted 2.5 credit points for it.
Certification Query
User: If I clear AWS Solution Architect Professional how many points will I get?
System: You will get 10 credit points for that cert
🏗️ Architecture
Project Structure
/workspace/
├── config/
│   └── cert_point_mapping.json    # 📋 Point mapping rules (NOT in prompts)
├── src/
│   ├── agents.py                  # 🤖 Multi-agent system
│   ├── chat_interface.py          # 💬 Chat interface
│   ├── credly_scraper.py          # 🕷️ Selenium scraper
│   ├── database.py                # 🗄️ SQLite database
│   └── config.py                  # ⚙️ Configuration management
├── langgraph_studio_app.py        # 🎯 LangGraph Studio entry point
├── run_langgraph_studio.py        # 🚀 Studio runner with samples
└── test_system.py                 # 🧪 Comprehensive tests
Multi-Agent Workflow
User Input

CertificationAnalyst

PointsCalculator

ConversationManager

Response

Credly Scraper

LLM Analysis

Config Rules

Point Calculation

Response Generation

SQLite Database


🔧 Configuration
Point Mapping (config/cert_point_mapping.json)
{
  "point_rules": {
    "professional": {
      "points": 10,
      "keywords": ["professional", "expert", "specialty", "architect professional"]
    },
    "associate": {
      "points": 5, 
      "keywords": ["associate", "hashicorp", "terraform", "vault"]
    },
    "default": {
      "points": 2.5,
      "description": "All other certifications"
    }
  }
}
Environment Variables
# Required
GROQ_API_KEY=your_groq_api_key
LANGSMITH_API_KEY=your_langsmith_api_key

# Optional
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=cert-credit-system
🗄️ Database Schema
Certifications Table
url, cert_name, issuer, expiration_date
is_expired, points, reasoning
scraped_at, updated_at, raw_data
Queries Table
query_text, query_type, response
points_awarded, timestamp
🧪 Testing
Run All Tests
python test_system.py
Test Individual Components
# Test configuration
python -c "from src.config import config; print(config.calculate_points('AWS Solutions Architect Professional', 'AWS'))"

# Test database
python -c "import asyncio; from src.database import db; asyncio.run(db.get_certification_stats())"

# Test scraper (requires Chrome)
python -c "from src.credly_scraper import CredlyBadgeScraper; scraper = CredlyBadgeScraper()"
📸 LangGraph Studio Screenshots
Sample Execution Flow
Input Processing: User provides Credly URL or certification query
Agent Routing: System routes to appropriate specialist agent
Analysis: CertificationAnalyst extracts/analyzes certification details
Point Calculation: PointsCalculator determines credit points with reasoning
Response Generation: ConversationManager creates natural language response
Database Storage: All interactions logged for analytics
Reasoning Traces
LangSmith Integration: Full workflow tracing and debugging
Agent Interactions: Step-by-step agent communication logs
Decision Points: Point calculation reasoning and rule matching
Error Handling: Comprehensive error tracking and recovery
🐳 Docker Support
# Build and run with Docker Compose
docker-compose up --build

# Includes Chrome for Selenium scraping
# Persistent data storage
# Environment variable configuration
🔍 Key Features
✅ Requirements Compliance
[x] Credly URL Scraping: Selenium-based extraction
[x] Point Mapping: Separate config file (NOT in prompts)
[x] LangGraph Application: Multi-agent workflow
[x] Groq Integration: LLM for reasoning and responses
[x] LangSmith Integration: Tracing and monitoring
[x] SQLite Database: Persistent storage and analytics
[x] Sample Executions: Exact homework format matches
[x] LangGraph Studio: Ready for studio deployment
🚀 Enhanced Features
Multi-Agent Architecture: Specialized agents for different tasks
Conversational Interface: Natural language chat about certifications
Caching System: 24-hour cache to avoid re-scraping
Analytics Dashboard: Database statistics and insights
Error Recovery: Robust error handling and fallbacks
Extensible Config: Easy to add new certification mappings
📈 Usage Analytics
The system tracks:

Certification Analysis: Which certs are being queried
Point Distribution: How points are allocated across cert types
Popular Issuers: Most common certification providers
Query Patterns: User interaction trends
Success Rates: System performance metrics
🤝 Contributing
Add New Certifications: Update config/cert_point_mapping.json
Enhance Agents: Modify agent behaviors in src/agents.py
Improve Scraping: Update selectors in src/credly_scraper.py
Extend Database: Add new tables/fields in src/database.py
🎯 Ready for LangGraph Studio deployment with full multi-agent conversational capabilities!

