"""LangGraph Studio application entry point for the certification credit system."""

import os
import asyncio
from typing import Dict, Any, List, TypedDict, Annotated
from datetime import datetime

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.sqlite import SqliteSaver

from src.agents import multi_agent_system, ConversationState
from src.chat_interface import CertificationChatInterface
from src.database import db

# Load environment variables
load_dotenv()

class StudioState(TypedDict):
    """State for LangGraph Studio interface."""
    messages: Annotated[List, add_messages]
    user_input: str
    response: str
    session_data: Dict[str, Any]


class LangGraphStudioApp:
    """LangGraph Studio application wrapper."""
    
    def __init__(self):
        self.chat_interface = CertificationChatInterface()
        self.graph = self._build_studio_graph()
    
    def _build_studio_graph(self) -> StateGraph:
        """Build the graph for LangGraph Studio."""
        workflow = StateGraph(StudioState)
        
        # Add nodes
        workflow.add_node("process_input", self._process_user_input)
        workflow.add_node("generate_response", self._generate_response)
        
        # Set entry point and edges
        workflow.set_entry_point("process_input")
        workflow.add_edge("process_input", "generate_response")
        workflow.add_edge("generate_response", END)
        
        # Add SQLite checkpointer for state persistence
        memory = SqliteSaver.from_conn_string("studio_checkpoints.db")
        
        return workflow.compile(checkpointer=memory)
    
    async def _process_user_input(self, state: StudioState) -> StudioState:
        """Process user input and extract relevant information."""
        user_input = state["user_input"]
        
        # Initialize session if needed
        if not hasattr(self.chat_interface, 'session_id') or not self.chat_interface.session_id:
            await self.chat_interface.start_session()
        
        return {
            **state,
            "session_data": {
                "session_id": self.chat_interface.session_id,
                "timestamp": datetime.now().isoformat(),
                "input_length": len(user_input)
            }
        }
    
    async def _generate_response(self, state: StudioState) -> StudioState:
        """Generate response using the multi-agent system."""
        user_input = state["user_input"]
        
        try:
            # Process with chat interface
            result = await self.chat_interface.process_message(user_input)
            
            response = result["response"]
            
            # Add detailed session data
            session_data = {
                **state.get("session_data", {}),
                "success": result.get("success", True),
                "reasoning": result.get("reasoning", ""),
                "analysis": result.get("analysis", {}),
                "response_length": len(response)
            }
            
        except Exception as e:
            response = f"I apologize, but I encountered an error: {str(e)}. Please try again."
            session_data = {
                **state.get("session_data", {}),
                "success": False,
                "error": str(e)
            }
        
        return {
            **state,
            "response": response,
            "session_data": session_data,
            "messages": state["messages"] + [AIMessage(content=response)]
        }
    
    async def invoke(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Main invoke method for LangGraph Studio."""
        # Extract user input from various possible formats
        user_input = ""
        if "messages" in input_data and input_data["messages"]:
            last_message = input_data["messages"][-1]
            if hasattr(last_message, 'content'):
                user_input = last_message.content
            elif isinstance(last_message, dict):
                user_input = last_message.get('content', '')
        elif "user_input" in input_data:
            user_input = input_data["user_input"]
        elif "input" in input_data:
            user_input = input_data["input"]
        
        if not user_input:
            user_input = str(input_data)
        
        # Create initial state
        initial_state = StudioState(
            messages=[HumanMessage(content=user_input)],
            user_input=user_input,
            response="",
            session_data={}
        )
        
        # Run the graph
        config = {"configurable": {"thread_id": f"studio_{datetime.now().timestamp()}"}}
        result = await self.graph.ainvoke(initial_state, config=config)
        
        return result
    
    def cleanup(self):
        """Cleanup resources."""
        self.chat_interface.cleanup()


# Create the studio app instance
studio_app = LangGraphStudioApp()

# Export the graph for LangGraph Studio
graph = studio_app.graph

# Configuration for LangGraph Studio
STUDIO_CONFIG = {
    "title": "Certification Credit Point System",
    "description": "Multi-agent system for analyzing Credly badges and calculating certification credit points",
    "version": "1.0.0",
    "tags": ["certification", "credly", "multi-agent", "credit-points"],
    "graph": graph
}

# Sample inputs for LangGraph Studio testing
SAMPLE_INPUTS = [
    {
        "name": "Expired HashiCorp Terraform Badge",
        "description": "Test with expired certification badge",
        "input": {
            "messages": [HumanMessage(content="https://www.credly.com/badges/e192db17-f8c5-46aa-8f99-8a565223f1d6")],
            "user_input": "https://www.credly.com/badges/e192db17-f8c5-46aa-8f99-8a565223f1d6"
        }
    },
    {
        "name": "Valid AWS AI Practitioner Badge", 
        "description": "Test with valid certification badge",
        "input": {
            "messages": [HumanMessage(content="https://www.credly.com/badges/90ee2ee9-f6cf-4d9b-8a52-f631d8644d58")],
            "user_input": "https://www.credly.com/badges/90ee2ee9-f6cf-4d9b-8a52-f631d8644d58"
        }
    },
    {
        "name": "AWS Professional Certification Query",
        "description": "Ask about AWS Solutions Architect Professional points",
        "input": {
            "messages": [HumanMessage(content="If I clear AWS Solution Architect Professional how many points will I get?")],
            "user_input": "If I clear AWS Solution Architect Professional how many points will I get?"
        }
    },
    {
        "name": "HashiCorp Associate Question",
        "description": "Ask about HashiCorp Terraform Associate",
        "input": {
            "messages": [HumanMessage(content="What about HashiCorp Terraform Associate?")],
            "user_input": "What about HashiCorp Terraform Associate?"
        }
    },
    {
        "name": "Microsoft Azure Certification",
        "description": "Ask about Microsoft Azure certification points",
        "input": {
            "messages": [HumanMessage(content="How many points for Microsoft Azure Administrator Associate?")],
            "user_input": "How many points for Microsoft Azure Administrator Associate?"
        }
    }
]

async def test_studio_app():
    """Test the studio app with sample inputs."""
    print("🧪 Testing LangGraph Studio App")
    print("=" * 50)
    
    for i, sample in enumerate(SAMPLE_INPUTS, 1):
        print(f"\n📋 Test {i}: {sample['name']}")
        print(f"Description: {sample['description']}")
        print("-" * 30)
        
        try:
            result = await studio_app.invoke(sample['input'])
            
            print(f"Input: {sample['input']['user_input']}")
            print(f"Response: {result.get('response', 'No response')}")
            
            session_data = result.get('session_data', {})
            if session_data.get('analysis'):
                analysis = session_data['analysis']
                print(f"Analysis: {analysis.get('cert_name', 'N/A')} - {analysis.get('points', 'N/A')} points")
            
            print(f"Success: {'✅' if session_data.get('success', False) else '❌'}")
            
        except Exception as e:
            print(f"❌ Error: {str(e)}")
        
        print("-" * 30)
    
    studio_app.cleanup()
    print("\n🏁 Studio app testing completed!")

# Main execution for testing
if __name__ == "__main__":
    asyncio.run(test_studio_app())

# Print configuration info
print(f"📊 LangGraph Studio Configuration Loaded:")
print(f"   • Title: {STUDIO_CONFIG['title']}")
print(f"   • Version: {STUDIO_CONFIG['version']}")
print(f"   • Sample Inputs: {len(SAMPLE_INPUTS)}")
print(f"   • Graph Nodes: {list(graph.nodes.keys()) if hasattr(graph, 'nodes') else 'N/A'}")