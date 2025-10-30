"""Script to run the certification system in LangGraph Studio."""

import asyncio
import os
from dotenv import load_dotenv
from src.langgraph_app import cert_system

async def run_sample_executions():
    """Run sample executions that match the homework requirements."""
    
    print("🚀 Starting Certification Credit Point System")
    print("=" * 60)
    
    # Sample executions from the homework
    sample_queries = [
        {
            "query": "https://www.credly.com/badges/e192db17-f8c5-46aa-8f99-8a565223f1d6",
            "expected": "Sorry, your cert has expired. So you won't get any credit points. But otherwise you would have stood to obtain 5 credit points for your Hashicorp Terraform Cert"
        },
        {
            "query": "https://www.credly.com/badges/90ee2ee9-f6cf-4d9b-8a52-f631d8644d58",
            "expected": "I see that this is an AWS AI Practitioner cert. And it is still valid. So you can be granted 2.5 credit points for it."
        },
        {
            "query": "If I clear AWS Solution Architect Professional how many points will I get?",
            "expected": "You will get 10 credit points for that cert"
        }
    ]
    
    try:
        for i, sample in enumerate(sample_queries, 1):
            print(f"\n📋 Sample Execution {i}")
            print("-" * 40)
            print(f"User: {sample['query']}")
            
            # Process the query
            result = await cert_system.process_query(sample['query'])
            
            print(f"System: {result.get('response', 'No response')}")
            print(f"Points Awarded: {result.get('points', 'N/A')}")
            print(f"Reasoning: {result.get('reasoning', 'N/A')}")
            
            if result.get('error'):
                print(f"❌ Error: {result['error']}")
            else:
                print("✅ Success")
            
            print(f"Expected: {sample['expected']}")
            print("-" * 40)
    
    except Exception as e:
        print(f"❌ Error running samples: {e}")
    
    finally:
        cert_system.cleanup()
        print("\n🏁 Sample executions completed")

def main():
    """Main entry point."""
    # Load environment variables
    load_dotenv()
    
    # Check for required environment variables
    if not os.getenv("GROQ_API_KEY"):
        print("❌ GROQ_API_KEY not found in environment variables")
        print("Please add it to your .env file")
        return
    
    if not os.getenv("LANGSMITH_API_KEY"):
        print("⚠️  LANGSMITH_API_KEY not found - tracing will be limited")
    
    print("🔧 Environment configured successfully")
    
    # Run the sample executions
    asyncio.run(run_sample_executions())

if __name__ == "__main__":
    main()