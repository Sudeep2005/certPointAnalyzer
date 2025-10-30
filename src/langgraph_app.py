"""LangGraph application for certification credit point system."""

import os
import re
import asyncio
from typing import Dict, Any, List, Optional, TypedDict, Annotated
from datetime import datetime

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.sqlite import SqliteSaver

from .credly_scraper import CredlyBadgeScraper
from .config import config
from .database import db


class CertificationState(TypedDict):
    """State for the certification analysis workflow."""
    messages: Annotated[List, add_messages]
    user_input: str
    input_type: str  # "url", "cert_name", or "general"
    url: Optional[str]
    cert_name: Optional[str]
    issuer: Optional[str]
    expiration_date: Optional[str]
    is_expired: Optional[bool]
    points: Optional[int]
    reasoning: str
    response: str
    error: Optional[str]


class CertificationCreditSystem:
    """LangGraph-based certification credit point system."""
    
    def __init__(self):
        self.groq_llm = self._setup_groq()
        self.scraper = None
        self.graph = self._build_graph()
    
    def _setup_groq(self) -> ChatGroq:
        """Setup Groq LLM with API key."""
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY environment variable is required")
        
        return ChatGroq(
            groq_api_key=api_key,
            model_name="llama3-70b-8192",
            temperature=0.1,
            max_tokens=1024
        )
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph workflow."""
        workflow = StateGraph(CertificationState)
        
        # Add nodes
        workflow.add_node("classify_input", self.classify_input)
        workflow.add_node("process_url", self.process_url)
        workflow.add_node("process_cert_name", self.process_cert_name)
        workflow.add_node("calculate_points", self.calculate_points)
        workflow.add_node("generate_response", self.generate_response)
        workflow.add_node("handle_error", self.handle_error)
        
        # Set entry point
        workflow.set_entry_point("classify_input")
        
        # Add conditional edges
        workflow.add_conditional_edges(
            "classify_input",
            self.route_input,
            {
                "url": "process_url",
                "cert_name": "process_cert_name",
                "general": "process_cert_name",
                "error": "handle_error"
            }
        )
        
        workflow.add_edge("process_url", "calculate_points")
        workflow.add_edge("process_cert_name", "calculate_points")
        workflow.add_edge("calculate_points", "generate_response")
        workflow.add_edge("generate_response", END)
        workflow.add_edge("handle_error", END)
        
        # Add checkpointer for state persistence
        memory = SqliteSaver.from_conn_string(":memory:")
        
        return workflow.compile(checkpointer=memory)
    
    async def classify_input(self, state: CertificationState) -> CertificationState:
        """Classify the type of user input."""
        user_input = state["user_input"].strip()
        
        # Check if it's a Credly URL
        credly_pattern = r'https?://(?:www\.)?credly\.com/badges/[a-f0-9\-]+'
        if re.search(credly_pattern, user_input, re.IGNORECASE):
            url_match = re.search(credly_pattern, user_input, re.IGNORECASE)
            return {
                **state,
                "input_type": "url",
                "url": url_match.group(0),
                "reasoning": "Detected Credly badge URL"
            }
        
        # Check if it's asking about a specific certification
        cert_patterns = [
            r'aws\s+solution\s*architect\s+professional',
            r'aws\s+.*\s+professional',
            r'hashicorp\s+terraform',
            r'microsoft\s+azure',
            r'google\s+cloud',
            r'how many points.*get',
            r'points.*for.*cert'
        ]
        
        for pattern in cert_patterns:
            if re.search(pattern, user_input, re.IGNORECASE):
                return {
                    **state,
                    "input_type": "cert_name",
                    "cert_name": user_input,
                    "reasoning": f"Detected certification inquiry: {pattern}"
                }
        
        # Default to general processing
        return {
            **state,
            "input_type": "general",
            "cert_name": user_input,
            "reasoning": "General certification inquiry"
        }
    
    def route_input(self, state: CertificationState) -> str:
        """Route based on input type."""
        return state["input_type"]
    
    async def process_url(self, state: CertificationState) -> CertificationState:
        """Process Credly URL and extract certification details."""
        try:
            if not self.scraper:
                self.scraper = CredlyBadgeScraper()
            
            url = state["url"]
            print(f"Processing URL: {url}")
            
            # Scrape and analyze the badge
            result = await self.scraper.scrape_and_analyze_badge(url)
            
            if result.get("error"):
                return {
                    **state,
                    "error": f"Failed to scrape badge: {result['error']}",
                    "reasoning": "Scraping failed"
                }
            
            return {
                **state,
                "cert_name": result.get("cert_name"),
                "issuer": result.get("issuer"),
                "expiration_date": result.get("expiration_date"),
                "is_expired": result.get("is_expired"),
                "points": result.get("points"),
                "reasoning": f"Scraped from URL: {result.get('reasoning', 'Successfully extracted data')}"
            }
            
        except Exception as e:
            return {
                **state,
                "error": f"Error processing URL: {str(e)}",
                "reasoning": "URL processing failed"
            }
    
    async def process_cert_name(self, state: CertificationState) -> CertificationState:
        """Process certification name query using LLM."""
        try:
            user_input = state["cert_name"] or state["user_input"]
            
            # Use LLM to extract certification details from the query
            prompt = ChatPromptTemplate.from_messages([
                ("system", """You are an expert in IT certifications. Extract certification details from user queries.
                
                Given a user query about certifications, extract:
                1. Certification name (normalized)
                2. Issuer/provider (AWS, Microsoft, Google, HashiCorp, etc.)
                3. Level (Professional, Associate, Specialty, Fundamentals, etc.)
                
                Common certifications:
                - AWS: Solution Architect (Associate/Professional), Developer Associate, SysOps Associate, etc.
                - Microsoft: Azure Administrator Associate, Azure Solutions Architect Expert, etc.
                - Google: Professional Cloud Architect, Associate Cloud Engineer, etc.
                - HashiCorp: Terraform Associate, Vault Associate, etc.
                
                Respond in JSON format:
                {
                    "cert_name": "normalized certification name",
                    "issuer": "provider name",
                    "level": "certification level"
                }"""),
                ("human", "{query}")
            ])
            
            response = await self.groq_llm.ainvoke(
                prompt.format_messages(query=user_input)
            )
            
            # Parse LLM response
            import json
            try:
                cert_info = json.loads(response.content)
                cert_name = cert_info.get("cert_name", user_input)
                issuer = cert_info.get("issuer", "")
                
                return {
                    **state,
                    "cert_name": cert_name,
                    "issuer": issuer,
                    "is_expired": False,  # Assume not expired for hypothetical queries
                    "reasoning": f"LLM extracted: {cert_name} from {issuer}"
                }
            except json.JSONDecodeError:
                # Fallback: use the input as-is
                return {
                    **state,
                    "cert_name": user_input,
                    "issuer": "",
                    "is_expired": False,
                    "reasoning": "Used input as-is (LLM parsing failed)"
                }
                
        except Exception as e:
            return {
                **state,
                "cert_name": state["cert_name"] or state["user_input"],
                "issuer": "",
                "is_expired": False,
                "error": f"Error processing cert name: {str(e)}",
                "reasoning": "Cert name processing failed"
            }
    
    async def calculate_points(self, state: CertificationState) -> CertificationState:
        """Calculate points for the certification."""
        try:
            cert_name = state.get("cert_name", "")
            issuer = state.get("issuer", "")
            
            if not cert_name:
                return {
                    **state,
                    "points": 0,
                    "reasoning": "No certification name provided"
                }
            
            # Calculate points using config
            points, reasoning = config.calculate_points(cert_name, issuer)
            
            return {
                **state,
                "points": points,
                "reasoning": f"{state.get('reasoning', '')} | Points calculation: {reasoning}"
            }
            
        except Exception as e:
            return {
                **state,
                "points": 0,
                "error": f"Error calculating points: {str(e)}",
                "reasoning": f"{state.get('reasoning', '')} | Points calculation failed"
            }
    
    async def generate_response(self, state: CertificationState) -> CertificationState:
        """Generate human-like response using LLM."""
        try:
            # Prepare context for response generation
            cert_name = state.get("cert_name", "Unknown certification")
            issuer = state.get("issuer", "")
            points = state.get("points", 0)
            is_expired = state.get("is_expired", False)
            reasoning = state.get("reasoning", "")
            input_type = state.get("input_type", "")
            
            # Create response prompt
            if input_type == "url" and is_expired:
                response_template = f"Sorry, your cert has expired. So you won't get any credit points. But otherwise you would have stood to obtain {points} credit points for your {issuer} {cert_name}"
            elif input_type == "url" and not is_expired:
                response_template = f"I see that this is a {issuer} {cert_name} cert. And it is still valid. So you can be granted {points} credit points for it."
            else:
                # General inquiry about points
                response_template = f"You will get {points} credit points for that cert"
            
            # Use LLM to make the response more natural
            prompt = ChatPromptTemplate.from_messages([
                ("system", """You are a helpful certification credit system assistant. 
                Generate natural, conversational responses about certification credit points.
                
                Keep responses concise and friendly. Use the provided template as a guide but make it sound natural.
                
                Context:
                - Professional/Specialty certs: 10 points
                - Associate/HashiCorp certs: 5 points  
                - All other certs: 2.5 points
                
                Always mention the specific point value and reasoning."""),
                ("human", f"""Generate a response for this certification query.
                
                Template: {response_template}
                Certification: {cert_name}
                Issuer: {issuer}
                Points: {points}
                Expired: {is_expired}
                Input type: {input_type}
                Reasoning: {reasoning}
                
                Make it sound natural and conversational.""")
            ])
            
            response = await self.groq_llm.ainvoke(prompt.format_messages())
            
            # Log the query and response
            await db.log_query(
                query_text=state["user_input"],
                query_type=input_type,
                response=response.content,
                points_awarded=points if not is_expired else 0
            )
            
            return {
                **state,
                "response": response.content.strip(),
                "messages": state["messages"] + [AIMessage(content=response.content)]
            }
            
        except Exception as e:
            fallback_response = f"Based on my analysis, this certification would be worth {points} credit points."
            return {
                **state,
                "response": fallback_response,
                "error": f"Response generation error: {str(e)}",
                "messages": state["messages"] + [AIMessage(content=fallback_response)]
            }
    
    async def handle_error(self, state: CertificationState) -> CertificationState:
        """Handle errors in the workflow."""
        error_msg = state.get("error", "An unknown error occurred")
        response = f"I apologize, but I encountered an error: {error_msg}. Please try again or contact support."
        
        return {
            **state,
            "response": response,
            "messages": state["messages"] + [AIMessage(content=response)]
        }
    
    async def process_query(self, user_input: str) -> Dict[str, Any]:
        """Process a user query through the LangGraph workflow."""
        initial_state = CertificationState(
            messages=[HumanMessage(content=user_input)],
            user_input=user_input,
            input_type="",
            url=None,
            cert_name=None,
            issuer=None,
            expiration_date=None,
            is_expired=None,
            points=None,
            reasoning="",
            response="",
            error=None
        )
        
        # Run the workflow
        config_dict = {"configurable": {"thread_id": f"thread_{datetime.now().timestamp()}"}}
        result = await self.graph.ainvoke(initial_state, config=config_dict)
        
        return result
    
    def cleanup(self):
        """Cleanup resources."""
        if self.scraper:
            self.scraper.close()


# Main application instance
cert_system = CertificationCreditSystem()


async def main():
    """Main function for testing the system."""
    test_queries = [
        "https://www.credly.com/badges/e192db17-f8c5-46aa-8f99-8a565223f1d6",
        "https://www.credly.com/badges/90ee2ee9-f6cf-4d9b-8a52-f631d8644d58",
        "If I clear AWS Solution Architect Professional how many points will I get?",
        "What about HashiCorp Terraform Associate?",
        "How many points for Microsoft Azure Fundamentals?"
    ]
    
    try:
        for query in test_queries:
            print(f"\n{'='*60}")
            print(f"Query: {query}")
            print(f"{'='*60}")
            
            result = await cert_system.process_query(query)
            
            print(f"Response: {result.get('response', 'No response generated')}")
            print(f"Points: {result.get('points', 'N/A')}")
            print(f"Reasoning: {result.get('reasoning', 'N/A')}")
            
            if result.get('error'):
                print(f"Error: {result['error']}")
                
    finally:
        cert_system.cleanup()


if __name__ == "__main__":
    asyncio.run(main())