"""Test script for the certification credit point system."""

import asyncio
import os
import sys
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from dotenv import load_dotenv
from src.langgraph_app import cert_system
from src.database import db

async def test_configuration():
    """Test the configuration system."""
    print("🧪 Testing Configuration System")
    print("-" * 40)
    
    from src.config import config
    
    # Test point calculations
    test_cases = [
        ("AWS Solutions Architect Professional", "AWS", 10),
        ("HashiCorp Terraform Associate", "HashiCorp", 5),
        ("AWS Cloud Practitioner", "AWS", 2.5),
        ("Microsoft Azure Administrator Associate", "Microsoft", 5),
        ("Google Professional Cloud Architect", "Google", 10)
    ]
    
    for cert_name, issuer, expected_points in test_cases:
        points, reasoning = config.calculate_points(cert_name, issuer)
        status = "✅" if points == expected_points else "❌"
        print(f"{status} {cert_name}: {points} points (expected {expected_points})")
        print(f"   Reasoning: {reasoning}")
    
    print()

async def test_database():
    """Test database operations."""
    print("🗄️  Testing Database Operations")
    print("-" * 40)
    
    # Test storing a certification
    test_cert = {
        "url": "https://test.credly.com/test-badge",
        "cert_name": "Test Certification",
        "issuer": "Test Provider",
        "expiration_date": "2025-12-31",
        "is_expired": False,
        "points": 5,
        "reasoning": "Test reasoning"
    }
    
    try:
        cert_id = await db.store_certification(test_cert)
        print(f"✅ Stored certification with ID: {cert_id}")
        
        # Retrieve the certification
        retrieved = await db.get_certification(test_cert["url"])
        if retrieved:
            print(f"✅ Retrieved certification: {retrieved['cert_name']}")
        else:
            print("❌ Failed to retrieve certification")
        
        # Test query logging
        await db.log_query("test query", "test", "test response", 5)
        print("✅ Logged test query")
        
        # Get stats
        stats = await db.get_certification_stats()
        print(f"✅ Database stats: {stats}")
        
    except Exception as e:
        print(f"❌ Database test failed: {e}")
    
    print()

async def test_langgraph_workflow():
    """Test the LangGraph workflow."""
    print("🔄 Testing LangGraph Workflow")
    print("-" * 40)
    
    test_queries = [
        "If I clear AWS Solution Architect Professional how many points will I get?",
        "What about Microsoft Azure Administrator Associate?",
        "How many points for HashiCorp Terraform Associate?"
    ]
    
    try:
        for query in test_queries:
            print(f"Query: {query}")
            result = await cert_system.process_query(query)
            
            if result.get('error'):
                print(f"❌ Error: {result['error']}")
            else:
                print(f"✅ Response: {result.get('response', 'No response')}")
                print(f"   Points: {result.get('points', 'N/A')}")
            print()
    
    except Exception as e:
        print(f"❌ Workflow test failed: {e}")

async def run_all_tests():
    """Run all tests."""
    print("🚀 Starting Certification Credit System Tests")
    print("=" * 60)
    
    # Load environment
    load_dotenv()
    
    if not os.getenv("GROQ_API_KEY"):
        print("⚠️  GROQ_API_KEY not set - some tests may fail")
    
    try:
        await test_configuration()
        await test_database() 
        await test_langgraph_workflow()
        
        print("🏁 All tests completed!")
        
    except Exception as e:
        print(f"❌ Test suite failed: {e}")
    
    finally:
        cert_system.cleanup()

if __name__ == "__main__":
    asyncio.run(run_all_tests())