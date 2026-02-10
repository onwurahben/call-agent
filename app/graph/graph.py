"""
Defines the LangGraph workflow for the voice agent.

Use statements (flow):
- This module uses `langgraph.graph.StateGraph` to define the agent's
  state machine.
- It wires together nodes (from `app.graph.nodes`) and edges
  (from `app.graph.edges`) into a coherent conversational flow.
- The workflow is then compiled by `app.graph.orchestrator` with a 
  scoped async checkpointer.
"""

from langgraph.graph import StateGraph, END

from app.graph.state import AgentState
from app.graph.nodes import (
    classify_intent,
    capture_details,
    check_availability,
    confirm_appointment,
    handle_cancellation,
    route_to_rag,
    ask_for_clarification,
    end_conversation,
    handle_greeting,
)
from app.graph.edges import route_conversation
from utils.logger import get_logger

logger = get_logger("Graph")

def create_agent_workflow():
    """
    Creates the LangGraph StateGraph definition for the voice agent.
    
    Designed for single-turn execution:
    - Entry point: classify_intent
    - Each path executes and routes to END
    """
    logger.info("Creating agent graph definition.")
    workflow = StateGraph(AgentState)

    # Add nodes (individual steps/functions in the conversation)
    workflow.add_node("classify_intent", classify_intent)
    workflow.add_node("capture_details", capture_details)
    workflow.add_node("check_availability", check_availability)
    workflow.add_node("confirm_appointment", confirm_appointment)
    workflow.add_node("handle_cancellation", handle_cancellation)
    workflow.add_node("route_to_rag", route_to_rag)
    workflow.add_node("ask_for_clarification", ask_for_clarification)
    workflow.add_node("end_conversation", end_conversation)
    workflow.add_node("handle_greeting", handle_greeting)

    # Define the entry point for the graph
    workflow.set_entry_point("classify_intent")

    # Define edges (transitions between nodes)
    workflow.add_conditional_edges(
        "classify_intent",
        route_conversation,
        {
            "capture_details": "capture_details",
            "check_availability": "check_availability",
            "confirm_appointment": "confirm_appointment",
            "handle_cancellation": "handle_cancellation",
            "route_to_rag": "route_to_rag",
            "ask_for_clarification": "ask_for_clarification",
            "end_conversation": "end_conversation",
            "handle_greeting": "handle_greeting",
            "END": END,
        },
    )
    
    workflow.add_conditional_edges(
        "capture_details",
        route_conversation,
        {
            "check_availability": "check_availability",
            "confirm_appointment": "confirm_appointment",
            "ask_for_clarification": "ask_for_clarification",
            "end_conversation": "end_conversation",
            "handle_greeting": "handle_greeting",
            "END": END,
        },
    )
    
    workflow.add_conditional_edges(
        "check_availability",
        route_conversation,
        {
            "confirm_appointment": "confirm_appointment",
            "ask_for_clarification": "ask_for_clarification",
            "capture_details": "capture_details",
            "end_conversation": "end_conversation",
            "handle_greeting": "handle_greeting",
            "END": END,
        },
    )
    
    # Static edges
    workflow.add_edge("confirm_appointment", END)
    workflow.add_edge("handle_cancellation", END)
    workflow.add_edge("route_to_rag", END)
    workflow.add_edge("ask_for_clarification", END)
    workflow.add_edge("end_conversation", END)
    workflow.add_edge("handle_greeting", END)

    return workflow

# Export the workflow definition. 
# It will be compiled inside orchestrator.py using an async checkpointer.
agent_workflow = create_agent_workflow()
