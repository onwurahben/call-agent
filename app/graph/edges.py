from app.graph.state import AgentState
from utils.logger import get_logger
from typing import Literal

logger = get_logger("Routing")

def route_conversation(state: AgentState) -> Literal[
    "capture_details",
    "check_availability",
    "confirm_appointment",
    "handle_cancellation",
    "route_to_rag",
    "ask_for_clarification",
    "end_conversation",
    "handle_greeting",
    "END"
]:
    """
    Decision logic: Determines the next node in the conversation flow.
    
    Routes based on user_intent and state completeness.
    Designed for single-turn execution - each path completes and routes to END.
    """
    intent = state.get("user_intent", "none")
    
    # GUARD: If appointment already booked, handle based on intent.
    if state.get("booked_status"):
        if intent == "book_appointment" or intent == "confirm_details" or intent == "end_conversation":
            # User is done or still in booking context — route to end_conversation
            # node which will generate a proper goodbye message with booking summary.
            logger.info(f"route: booked_status=True + intent={intent}, routing to end_conversation")
            return "end_conversation"
    
    # Handle end_conversation intent (no active booking)
    if intent == "end_conversation":
        return "end_conversation"
    
    # Handle greeting intent
    if intent == "greeting":
        return "handle_greeting"
    
    # Handle cancellation intent
    if intent == "cancel_appointment" or intent == "reschedule_appointment":
        return "handle_cancellation"
    
    # Handle FAQ intent
    if intent == "ask_faq":
        return "route_to_rag"
    
    # Handle booking flow
    if intent == "book_appointment" or intent == "confirm_details":
        # Check if we have all required details
        has_name = bool(state.get("patient_name"))
        has_date = bool(state.get("appointment_date"))
        has_time = bool(state.get("appointment_time"))
        has_type = bool(state.get("appointment_type"))
        
        # If missing details, go to capture_details
        # BUT if assistant_message is set, capture_details already ran this turn
        # (classify_intent clears it at the start), so END instead of looping
        if not (has_name and has_date and has_time and has_type):
            if state.get("assistant_message"):
                return "END"
            return "capture_details"
        
        # All details present, check if we've already checked availability
        if not state.get("available_slots"):
            return "check_availability"
        
        # If we just found slots this turn, assistant_message will be set.
        # We end the turn to give the user a chance to see and pick one.
        if state.get("assistant_message"):
            return "END"
        
        # All details + slots present, no assistant_message yet → book it
        return "confirm_appointment"
    
    # Handle unclear or "none" intent
    if intent == "none" or intent == "clarify":
        return "ask_for_clarification"
    
    # Default: ask for clarification
    return "ask_for_clarification"
