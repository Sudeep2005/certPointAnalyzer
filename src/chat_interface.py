"""Chat interface for the certification credit point system."""

import asyncio
import json
from typing import Dict, Any, List, Optional
from datetime import datetime

from .agents import multi_agent_system
from .database import db


class CertificationChatInterface:
    """Interactive chat interface for certification discussions."""
    
    def __init__(self):
        self.session_id = None
        self.chat_history = []
    
    async def start_session(self) -> str:
        """Start a new chat session."""
        self.session_id = f"session_{datetime.now().timestamp()}"
        self.chat_history = []
        
        welcome_message = """
🎓 Welcome to the Certification Credit Point System! 

I can help you with:
• Analyzing Credly badge URLs to determine credit points
• Checking certification expiration status  
• Discussing different certification values
• Answering questions about certification points

Just paste a Credly URL or ask me about any certification!

Examples:
- Paste: https://www.credly.com/badges/your-badge-id
- Ask: "How many points for AWS Solutions Architect Professional?"
- Query: "What's my HashiCorp Terraform Associate worth?"
        """
        
        return welcome_message.strip()
    
    async def process_message(self, user_input: str) -> Dict[str, Any]:
        """Process a user message and return the response."""
        if not self.session_id:
            await self.start_session()
        
        # Add user message to history
        user_message = {
            "role": "user",
            "content": user_input,
            "timestamp": datetime.now().isoformat()
        }
        self.chat_history.append(user_message)
        
        # Process with multi-agent system
        result = await multi_agent_system.chat(user_input, self.chat_history)
        
        # Add assistant response to history
        assistant_message = {
            "role": "assistant", 
            "content": result["response"],
            "timestamp": datetime.now().isoformat(),
            "reasoning": result.get("reasoning", ""),
            "analysis": result.get("analysis", {}),
            "agent": result.get("current_agent", "")
        }
        self.chat_history.append(assistant_message)
        
        # Store in database
        await self._store_chat_interaction(user_input, result)
        
        return {
            "response": result["response"],
            "reasoning": result.get("reasoning", ""),
            "analysis": result.get("analysis", {}),
            "session_id": self.session_id,
            "success": result.get("success", True)
        }
    
    async def _store_chat_interaction(self, user_input: str, result: Dict[str, Any]):
        """Store chat interaction in database."""
        try:
            analysis = result.get("analysis", {})
            points = 0
            
            if "points" in analysis:
                points = analysis["points"]
                # Don't award points if expired
                if analysis.get("is_expired", False):
                    points = 0
            
            await db.log_query(
                query_text=user_input,
                query_type=analysis.get("type", "chat"),
                response=result["response"],
                points_awarded=points
            )
        except Exception as e:
            print(f"Failed to store chat interaction: {e}")
    
    async def get_chat_history(self) -> List[Dict[str, Any]]:
        """Get the current chat history."""
        return self.chat_history
    
    async def get_session_stats(self) -> Dict[str, Any]:
        """Get statistics for the current session."""
        total_messages = len([msg for msg in self.chat_history if msg["role"] == "user"])
        total_points_discussed = 0
        certifications_analyzed = 0
        
        for msg in self.chat_history:
            if msg["role"] == "assistant" and "analysis" in msg:
                analysis = msg["analysis"]
                if "points" in analysis:
                    if not analysis.get("is_expired", False):
                        total_points_discussed += analysis["points"]
                    certifications_analyzed += 1
        
        return {
            "session_id": self.session_id,
            "total_messages": total_messages,
            "certifications_analyzed": certifications_analyzed,
            "total_points_discussed": total_points_discussed,
            "session_duration": len(self.chat_history)
        }
    
    def cleanup(self):
        """Cleanup the chat interface."""
        multi_agent_system.cleanup()


class ConversationDemo:
    """Demo class for testing conversations."""
    
    @staticmethod
    async def run_sample_conversations():
        """Run the sample conversations from the homework requirements."""
        chat = CertificationChatInterface()
        
        print("🚀 Starting Certification Credit Point System Demo")
        print("=" * 60)
        
        # Start session
        welcome = await chat.start_session()
        print(f"System: {welcome}")
        print()
        
        # Sample conversations from homework
        test_cases = [
            {
                "input": "https://www.credly.com/badges/e192db17-f8c5-46aa-8f99-8a565223f1d6",
                "description": "Expired HashiCorp Terraform Cert"
            },
            {
                "input": "https://www.credly.com/badges/90ee2ee9-f6cf-4d9b-8a52-f631d8644d58", 
                "description": "Valid AWS AI Practitioner Cert"
            },
            {
                "input": "If I clear AWS Solution Architect Professional how many points will I get?",
                "description": "AWS Professional Certification Query"
            },
            {
                "input": "What about HashiCorp Terraform Associate?",
                "description": "HashiCorp Associate Query"
            },
            {
                "input": "How many points is Microsoft Azure Administrator Associate worth?",
                "description": "Microsoft Associate Query"
            }
        ]
        
        for i, test_case in enumerate(test_cases, 1):
            print(f"📋 Test Case {i}: {test_case['description']}")
            print("-" * 50)
            print(f"User: {test_case['input']}")
            
            try:
                result = await chat.process_message(test_case['input'])
                
                print(f"System: {result['response']}")
                
                if result.get('analysis'):
                    analysis = result['analysis']
                    print(f"📊 Analysis:")
                    print(f"   • Certification: {analysis.get('cert_name', 'N/A')}")
                    print(f"   • Issuer: {analysis.get('issuer', 'N/A')}")
                    print(f"   • Points: {analysis.get('points', 'N/A')}")
                    print(f"   • Expired: {analysis.get('is_expired', 'N/A')}")
                
                if result.get('reasoning'):
                    print(f"🧠 Reasoning: {result['reasoning']}")
                
                print("✅ Success" if result.get('success') else "❌ Failed")
                
            except Exception as e:
                print(f"❌ Error: {str(e)}")
            
            print("-" * 50)
            print()
        
        # Show session stats
        stats = await chat.get_session_stats()
        print("📈 Session Statistics:")
        print(f"   • Total Messages: {stats['total_messages']}")
        print(f"   • Certifications Analyzed: {stats['certifications_analyzed']}")
        print(f"   • Total Points Discussed: {stats['total_points_discussed']}")
        
        # Cleanup
        chat.cleanup()
        print("\n🏁 Demo completed!")


# For testing
async def main():
    """Main function for testing the chat interface."""
    await ConversationDemo.run_sample_conversations()

if __name__ == "__main__":
    asyncio.run(main())