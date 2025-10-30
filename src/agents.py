"""Multi-agent system for certification credit point analysis and discussion."""

import json
import re
from typing import Dict, Any, List, TypedDict, Annotated, Union, Optional
from datetime import datetime

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.prompts import ChatPromptTemplate

try:
    from langgraph.graph import StateGraph, END
    from langgraph.graph.message import add_messages
except ImportError:
    # Fallback for development/testing
    class StateGraph:
        def __init__(self, state_type): pass
        def add_node(self, name, func): pass
        def add_edge(self, from_node, to_node): pass
        def add_conditional_edges(self, from_node, condition, mapping): pass
        def set_entry_point(self, node): pass
        def compile(self): return self
        def ainvoke(self, state, config=None): return state
    
    END = "END"
    def add_messages(x, y): return x + y

from .credly_scraper import CredlyBadgeScraper
from .config import config
from .database import db


class ConversationState(TypedDict):
    """Enhanced state for multi-agent conversation."""
    messages: Annotated[List[Any], add_messages]
    user_input: str
    current_agent: str
    analysis_results: Dict[str, Any]
    chat_history: List[Dict[str, Any]]
    context: Dict[str, Any]
    response: str
    reasoning: str
    next_action: str


class CertificationAnalystAgent:
    """Agent specialized in analyzing certifications and extracting details."""
    
    def __init__(self, llm: ChatGroq):
        self.llm = llm
        self.name = "CertificationAnalyst"
        self.scraper: Optional[CredlyBadgeScraper] = None
    
    async def analyze_certification(self, state: ConversationState) -> ConversationState:
        """Analyze certification from URL or text description."""
        user_input = state["user_input"]
        
        # Check if it's a Credly URL
        credly_pattern = r'https?://(?:www\.)?credly\.com/badges/[a-f0-9\-]+'
        url_match = re.search(credly_pattern, user_input, re.IGNORECASE)
        
        if url_match:
            # Scrape the badge
            if not self.scraper:
                self.scraper = CredlyBadgeScraper()
            
            try:
                result = await self.scraper.scrape_and_analyze_badge(url_match.group(0))
                
                analysis: Dict[str, Any] = {
                    "type": "url_analysis",
                    "cert_name": result.get("cert_name"),
                    "issuer": result.get("issuer"),
                    "expiration_date": result.get("expiration_date"),
                    "is_expired": result.get("is_expired"),
                    "points": result.get("points"),
                    "reasoning": result.get("reasoning"),
                    "url": url_match.group(0)
                }
                
                reasoning = f"Scraped Credly badge and found: {result.get('cert_name')} from {result.get('issuer')}. Expiration status: {'Expired' if result.get('is_expired') else 'Valid'}"
                
            except Exception as exc:
                analysis = {"type": "error", "error": str(exc)}
                reasoning = f"Failed to scrape badge: {str(exc)}"
        
        else:
            # Analyze text description using LLM
            prompt = ChatPromptTemplate.from_messages([
                ("system", """You are a certification expert. Analyze the user's query about certifications.
                
                Extract and identify:
                1. Certification name (normalize it)
                2. Provider/issuer (AWS, Microsoft, Google, HashiCorp, etc.)
                3. Level (Professional, Associate, Specialty, Fundamentals, etc.)
                4. Whether it's a hypothetical question about points
                
                Common certifications:
                - AWS: Solutions Architect (Associate/Professional), Developer Associate, SysOps Associate, DevOps Professional, Security Specialty, etc.
                - Microsoft: Azure Administrator Associate, Azure Solutions Architect Expert, Azure Developer Associate, etc.
                - Google: Professional Cloud Architect, Associate Cloud Engineer, Professional Data Engineer, etc.
                - HashiCorp: Terraform Associate, Vault Associate, Consul Associate, etc.
                
                Respond in JSON format:
                {{
                    "cert_name": "normalized certification name",
                    "issuer": "provider name", 
                    "level": "certification level",
                    "query_type": "points_inquiry|general_question|certification_info"
                }}"""),
                ("human", "{query}")
            ])
            
            try:
                response = await self.llm.ainvoke(prompt.format_messages(query=user_input))
                
                # Handle different response content types
                content = response.content
                if isinstance(content, list):
                    # If content is a list, try to get the first string element
                    content_str = ""
                    for item in content:
                        if isinstance(item, str):
                            content_str = item
                            break
                        elif isinstance(item, dict) and "text" in item:
                            content_str = item["text"]
                            break
                else:
                    content_str = str(content)
                
                cert_info = json.loads(content_str)
                
                # Calculate points
                points, point_reasoning = config.calculate_points(
                    cert_info.get("cert_name", ""),
                    cert_info.get("issuer", "")
                )
                
                analysis = {
                    "type": "text_analysis",
                    "cert_name": cert_info.get("cert_name"),
                    "issuer": cert_info.get("issuer"),
                    "level": cert_info.get("level"),
                    "query_type": cert_info.get("query_type"),
                    "points": points,
                    "reasoning": point_reasoning,
                    "is_expired": False  # Assume not expired for hypothetical
                }
                
                reasoning = f"Analyzed text query and identified: {cert_info.get('cert_name')} from {cert_info.get('issuer')} ({cert_info.get('level')} level)"
                
            except Exception as exc:
                analysis = {"type": "error", "error": str(exc)}
                reasoning = f"Failed to analyze certification query: {str(exc)}"
        
        return {
            **state,
            "current_agent": self.name,
            "analysis_results": analysis,
            "reasoning": reasoning,
            "next_action": "discuss_points" if analysis.get("type") != "error" else "handle_error"
        }
    
    def cleanup(self) -> None:
        """Cleanup resources."""
        if self.scraper:
            self.scraper.close()


class PointsCalculatorAgent:
    """Agent specialized in calculating and explaining certification points."""
    
    def __init__(self, llm: ChatGroq):
        self.llm = llm
        self.name = "PointsCalculator"
    
    async def calculate_and_explain_points(self, state: ConversationState) -> ConversationState:
        """Calculate points and provide detailed explanation."""
        analysis = state["analysis_results"]
        
        if analysis.get("type") == "error":
            return {
                **state,
                "current_agent": self.name,
                "next_action": "handle_error"
            }
        
        cert_name = analysis.get("cert_name", "")
        issuer = analysis.get("issuer", "")
        points = analysis.get("points", 0)
        is_expired = analysis.get("is_expired", False)
        
        # Create detailed explanation using LLM
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a certification points expert. Explain point calculations clearly and conversationally.
            
            Point System Rules:
            - Professional/Specialty certifications: 10 points
            - Associate/HashiCorp certifications: 5 points  
            - All other certifications: 2.5 points
            
            Key considerations:
            - Expired certifications get 0 points but mention what they would have been worth
            - Professional level includes: Solutions Architect Professional, DevOps Professional, Security Specialty, etc.
            - Associate level includes: Solutions Architect Associate, Developer Associate, SysOps Associate, etc.
            - HashiCorp certifications (Terraform, Vault, Consul) are typically worth 5 points
            
            Be conversational and explain the reasoning behind the point allocation."""),
            ("human", """Explain the point calculation for this certification:
            
            Certification: {cert_name}
            Issuer: {issuer}  
            Points Calculated: {points}
            Expired: {is_expired}
            
            Provide a clear, conversational explanation of why this certification receives these points.""")
        ])
        
        try:
            response = await self.llm.ainvoke(
                prompt.format_messages(
                    cert_name=cert_name,
                    issuer=issuer,
                    points=points,
                    is_expired=is_expired
                )
            )
            
            # Handle different response content types
            content = response.content
            if isinstance(content, list):
                explanation = ""
                for item in content:
                    if isinstance(item, str):
                        explanation = item
                        break
                    elif isinstance(item, dict) and "text" in item:
                        explanation = item["text"]
                        break
            else:
                explanation = str(content).strip()
            
            # Enhanced reasoning with calculation details
            detailed_reasoning = f"Points calculation for {cert_name}: {explanation}"
            
        except Exception as exc:
            explanation = f"This certification would receive {points} points based on our standard point system."
            detailed_reasoning = f"Standard calculation applied: {str(exc)}"
        
        return {
            **state,
            "current_agent": self.name,
            "reasoning": detailed_reasoning,
            "context": {
                **state.get("context", {}),
                "points_explanation": explanation,
                "calculated_points": points,
                "is_expired": is_expired
            },
            "next_action": "generate_response"
        }


class ConversationManagerAgent:
    """Agent that manages the conversation flow and generates final responses."""
    
    def __init__(self, llm: ChatGroq):
        self.llm = llm
        self.name = "ConversationManager"
    
    async def generate_conversational_response(self, state: ConversationState) -> ConversationState:
        """Generate natural, conversational response matching the required format."""
        analysis = state["analysis_results"]
        context = state.get("context", {})
        
        cert_name = analysis.get("cert_name", "Unknown certification")
        issuer = analysis.get("issuer", "")
        points = context.get("calculated_points", 0)
        is_expired = analysis.get("is_expired", False)
        analysis_type = analysis.get("type", "")
        
        # Generate response based on the sample format requirements
        if analysis_type == "url_analysis":
            if is_expired:
                template = f"Sorry, your cert has expired. So you won't get any credit points. But otherwise you would have stood to obtain {points} credit points for your {issuer} {cert_name}"
            else:
                template = f"I see that this is a {issuer} {cert_name} cert. And it is still valid. So you can be granted {points} credit points for it."
        else:
            # For general inquiries about certifications
            template = f"You will get {points} credit points for that cert"
        
        # Use LLM to make the response more natural while maintaining the required format
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a helpful certification credit system assistant. 
            Generate responses that match these exact formats:
            
            For expired badges: "Sorry, your cert has expired. So you won't get any credit points. But otherwise you would have stood to obtain X credit points for your [Issuer] [Cert Name]"
            
            For valid badges: "I see that this is a [Issuer] [Cert Name] cert. And it is still valid. So you can be granted X credit points for it."
            
            For general inquiries: "You will get X credit points for that cert"
            
            Keep the exact format but make it sound natural and conversational."""),
            ("human", f"""Generate a response for this certification query.
            
            Template to follow: {template}
            Certification: {cert_name}
            Issuer: {issuer}
            Points: {points}
            Expired: {is_expired}
            Analysis Type: {analysis_type}
            
            Use the template format but make it sound natural.""")
        ])
        
        try:
            response = await self.llm.ainvoke(prompt.format_messages())
            
            # Handle different response content types
            content = response.content
            if isinstance(content, list):
                final_response = ""
                for item in content:
                    if isinstance(item, str):
                        final_response = item
                        break
                    elif isinstance(item, dict) and "text" in item:
                        final_response = item["text"]
                        break
            else:
                final_response = str(content).strip()
                
        except Exception:
            # Fallback to template
            final_response = template
        
        # Log the conversation to database
        await self._log_conversation(state, final_response)
        
        return {
            **state,
            "current_agent": self.name,
            "response": final_response,
            "messages": state["messages"] + [AIMessage(content=final_response)],
            "next_action": "complete"
        }
    
    async def _log_conversation(self, state: ConversationState, response: str) -> None:
        """Log the conversation to database."""
        try:
            analysis = state["analysis_results"]
            points = state.get("context", {}).get("calculated_points", 0)
            
            await db.log_query(
                query_text=state["user_input"],
                query_type=analysis.get("type", "unknown"),
                response=response,
                points_awarded=points if not analysis.get("is_expired", False) else 0
            )
        except Exception as exc:
            print(f"Failed to log conversation: {exc}")


class MultiAgentCertificationSystem:
    """Multi-agent system for certification credit point analysis."""
    
    def __init__(self):
        self.llm = self._setup_groq()
        
        # Initialize agents
        self.analyst_agent = CertificationAnalystAgent(self.llm)
        self.calculator_agent = PointsCalculatorAgent(self.llm)
        self.manager_agent = ConversationManagerAgent(self.llm)
        
        # Build the workflow graph
        self.graph = self._build_workflow()
    
    def _setup_groq(self) -> ChatGroq:
        """Setup Groq LLM."""
        import os
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY environment variable is required")
        
        return ChatGroq(
            api_key=api_key,
            model="llama3-70b-8192",
            temperature=0.1,
            max_tokens=1024
        )
    
    def _build_workflow(self) -> StateGraph:
        """Build the multi-agent workflow."""
        workflow = StateGraph(ConversationState)
        
        # Add agent nodes
        workflow.add_node("analyze_certification", self.analyst_agent.analyze_certification)
        workflow.add_node("calculate_points", self.calculator_agent.calculate_and_explain_points)
        workflow.add_node("generate_response", self.manager_agent.generate_conversational_response)
        workflow.add_node("handle_error", self._handle_error)
        
        # Set entry point
        workflow.set_entry_point("analyze_certification")
        
        # Add conditional routing
        workflow.add_conditional_edges(
            "analyze_certification",
            self._route_after_analysis,
            {
                "discuss_points": "calculate_points",
                "handle_error": "handle_error"
            }
        )
        
        workflow.add_conditional_edges(
            "calculate_points", 
            self._route_after_calculation,
            {
                "generate_response": "generate_response",
                "handle_error": "handle_error"
            }
        )
        
        workflow.add_edge("generate_response", END)
        workflow.add_edge("handle_error", END)
        
        return workflow.compile()
    
    def _route_after_analysis(self, state: ConversationState) -> str:
        """Route after certification analysis."""
        return state.get("next_action", "handle_error")
    
    def _route_after_calculation(self, state: ConversationState) -> str:
        """Route after points calculation."""
        return state.get("next_action", "handle_error")
    
    async def _handle_error(self, state: ConversationState) -> ConversationState:
        """Handle errors in the workflow."""
        analysis = state.get("analysis_results", {})
        error_msg = analysis.get("error", "An unknown error occurred")
        
        response = f"I apologize, but I encountered an issue: {error_msg}. Please try again with a valid Credly URL or certification name."
        
        return {
            **state,
            "current_agent": "ErrorHandler",
            "response": response,
            "messages": state["messages"] + [AIMessage(content=response)]
        }
    
    async def chat(self, user_input: str, chat_history: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Main chat interface for the multi-agent system."""
        if chat_history is None:
            chat_history = []
        
        # Initialize conversation state
        initial_state: ConversationState = {
            "messages": [HumanMessage(content=user_input)],
            "user_input": user_input,
            "current_agent": "",
            "analysis_results": {},
            "chat_history": chat_history,
            "context": {},
            "response": "",
            "reasoning": "",
            "next_action": ""
        }
        
        # Run the workflow
        try:
            result = await self.graph.ainvoke(initial_state)
            
            return {
                "response": result.get("response", "I couldn't process your request."),
                "reasoning": result.get("reasoning", ""),
                "analysis": result.get("analysis_results", {}),
                "current_agent": result.get("current_agent", ""),
                "messages": result.get("messages", []),
                "success": True
            }
            
        except Exception as exc:
            return {
                "response": f"I encountered an error: {str(exc)}. Please try again.",
                "reasoning": f"System error: {str(exc)}",
                "analysis": {},
                "current_agent": "ErrorHandler",
                "messages": [HumanMessage(content=user_input), AIMessage(content=f"Error: {str(exc)}")],
                "success": False
            }
    
    def cleanup(self) -> None:
        """Cleanup all agents."""
        self.analyst_agent.cleanup()


# Global multi-agent system instance
multi_agent_system = MultiAgentCertificationSystem()