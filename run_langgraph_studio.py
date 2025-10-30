"""Script to run the certification system in LangGraph Studio with full tracing."""

import os
import asyncio
import json
from datetime import datetime
from dotenv import load_dotenv

# Import the studio app
from langgraph_studio_app import studio_app, SAMPLE_INPUTS
from src.database import db

async def setup_environment():
    """Setup environment and verify configuration."""
    load_dotenv()
    
    print("🔧 Environment Setup")
    print("=" * 40)
    
    # Check required environment variables
    required_vars = {
        "GROQ_API_KEY": "Groq LLM API key",
        "LANGSMITH_API_KEY": "LangSmith tracing key"
    }
    
    missing_vars = []
    for var, description in required_vars.items():
        if os.getenv(var):
            print(f"✅ {var}: Configured")
        else:
            print(f"❌ {var}: Missing ({description})")
            missing_vars.append(var)
    
    # Set LangSmith configuration
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_PROJECT"] = "cert-credit-system"
    
    if missing_vars:
        print(f"\n⚠️  Missing environment variables: {missing_vars}")
        print("Please add them to your .env file for full functionality")
    else:
        print("\n✅ All environment variables configured!")
    
    print()

async def run_homework_samples():
    """Run the exact sample executions from the homework."""
    print("📚 Running Homework Sample Executions")
    print("=" * 50)
    
    # Homework samples with expected outputs
    homework_samples = [
        {
            "input": "https://www.credly.com/badges/e192db17-f8c5-46aa-8f99-8a565223f1d6",
            "expected": "Sorry, your cert has expired. So you won't get any credit points. But otherwise you would have stood to obtain 5 credit points for your Hashicorp Terraform Cert",
            "description": "Expired HashiCorp Terraform Certification"
        },
        {
            "input": "https://www.credly.com/badges/90ee2ee9-f6cf-4d9b-8a52-f631d8644d58",
            "expected": "I see that this is an AWS AI Practitioner cert. And it is still valid. So you can be granted 2.5 credit points for it.",
            "description": "Valid AWS AI Practitioner Certification"
        },
        {
            "input": "If I clear AWS Solution Architect Professional how many points will I get?",
            "expected": "You will get 10 credit points for that cert",
            "description": "AWS Professional Certification Query"
        }
    ]
    
    for i, sample in enumerate(homework_samples, 1):
        print(f"\n🎯 Sample Execution {i}")
        print(f"Description: {sample['description']}")
        print("-" * 40)
        print(f"User: {sample['input']}")
        
        try:
            # Prepare input in LangGraph Studio format
            studio_input = {
                "user_input": sample['input'],
                "messages": []
            }
            
            # Run through the studio app
            result = await studio_app.invoke(studio_input)
            
            print(f"System: {result.get('response', 'No response generated')}")
            
            # Show analysis details
            session_data = result.get('session_data', {})
            if 'analysis' in session_data:
                analysis = session_data['analysis']
                print(f"\n📊 Analysis Details:")
                print(f"   • Certification: {analysis.get('cert_name', 'N/A')}")
                print(f"   • Issuer: {analysis.get('issuer', 'N/A')}")
                print(f"   • Points: {analysis.get('points', 'N/A')}")
                print(f"   • Expired: {analysis.get('is_expired', 'N/A')}")
                print(f"   • Type: {analysis.get('type', 'N/A')}")
            
            # Show reasoning
            if 'reasoning' in session_data:
                print(f"\n🧠 Reasoning: {session_data['reasoning']}")
            
            # Compare with expected
            print(f"\n📋 Expected: {sample['expected']}")
            
            # Success indicator
            success = session_data.get('success', False)
            print(f"Status: {'✅ Success' if success else '❌ Failed'}")
            
        except Exception as e:
            print(f"❌ Error: {str(e)}")
            print(f"Expected: {sample['expected']}")
        
        print("-" * 40)
    
    print()

async def demonstrate_multi_agent_workflow():
    """Demonstrate the multi-agent workflow with detailed tracing."""
    print("🤖 Multi-Agent Workflow Demonstration")
    print("=" * 50)
    
    workflow_samples = [
        "https://www.credly.com/badges/example-badge-id",
        "How many points for Google Professional Cloud Architect?",
        "What about Microsoft Azure Developer Associate?",
        "Tell me about HashiCorp Vault Associate certification"
    ]
    
    for i, query in enumerate(workflow_samples, 1):
        print(f"\n🔄 Workflow {i}: Multi-Agent Processing")
        print(f"Query: {query}")
        print("-" * 30)
        
        try:
            studio_input = {"user_input": query, "messages": []}
            result = await studio_app.invoke(studio_input)
            
            print(f"Response: {result.get('response', 'No response')}")
            
            # Show workflow details
            session_data = result.get('session_data', {})
            print(f"Session ID: {session_data.get('session_id', 'N/A')}")
            print(f"Processing Time: {session_data.get('timestamp', 'N/A')}")
            
        except Exception as e:
            print(f"❌ Workflow error: {str(e)}")
        
        print("-" * 30)
    
    print()

async def show_database_statistics():
    """Show database statistics and stored data."""
    print("📈 Database Statistics")
    print("=" * 30)
    
    try:
        stats = await db.get_certification_stats()
        
        print(f"Total Certifications: {stats.get('total_certifications', 0)}")
        print(f"Active Certifications: {stats.get('active_certifications', 0)}")
        print(f"Expired Certifications: {stats.get('expired_certifications', 0)}")
        
        points_dist = stats.get('points_distribution', {})
        if points_dist:
            print("\nPoints Distribution:")
            for points, count in points_dist.items():
                print(f"   • {points} points: {count} certifications")
        
        top_issuers = stats.get('top_issuers', {})
        if top_issuers:
            print("\nTop Issuers:")
            for issuer, count in list(top_issuers.items())[:5]:
                print(f"   • {issuer}: {count} certifications")
        
        # Recent queries
        recent_queries = await db.get_recent_queries(5)
        if recent_queries:
            print("\nRecent Queries:")
            for query in recent_queries:
                print(f"   • {query.get('query_text', 'N/A')[:50]}...")
    
    except Exception as e:
        print(f"❌ Database error: {str(e)}")
    
    print()

async def main():
    """Main execution function."""
    print("🚀 LangGraph Studio Certification Credit System")
    print("=" * 60)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    try:
        # Setup environment
        await setup_environment()
        
        # Run homework samples
        await run_homework_samples()
        
        # Demonstrate multi-agent workflow
        await demonstrate_multi_agent_workflow()
        
        # Show database stats
        await show_database_statistics()
        
        print("🏁 LangGraph Studio demonstration completed successfully!")
        print("\n📝 Next Steps:")
        print("   1. Open LangGraph Studio")
        print("   2. Load the langgraph_studio_app.py file")
        print("   3. Use the SAMPLE_INPUTS for testing")
        print("   4. Monitor traces in LangSmith dashboard")
        
    except Exception as e:
        print(f"❌ Main execution error: {str(e)}")
    
    finally:
        # Cleanup
        studio_app.cleanup()
        print("\n🧹 Cleanup completed")

if __name__ == "__main__":
    asyncio.run(main())