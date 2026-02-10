from typing import TypedDict, List, Optional, Dict, Annotated
from langgraph.graph.message import add_messages

class StructuredMessage(TypedDict):
    role: str        # "user" or "assistant"
    content: str

class AgentState(TypedDict):
    """
    Conversation state for LangGraph voicebot.
    Tracks messages, user/assistant data, booking info, and flow control flags.
    """
    # --- Patient info ---
    patient_name: Optional[str]
    patient_phone: Optional[str]
    patient_email: Optional[str]

    # --- Appointment info ---
    appointment_date: Optional[str]
    appointment_time: Optional[str]
    appointment_type: Optional[str]
    available_slots: Optional[List[str]]
    selected_slot: Optional[str]
    booked_status: bool
    confirmation_required: bool

    # --- Conversation control ---
    user_intent: Optional[str]
    assistant_message: Optional[str]
    details_requested: bool

    # --- Context ---
    clinic_context: Optional[str]
    last_tool_response: Optional[str]
    rag_result: Optional[str]               # Stores pre-fetched RAG answer
    
    # --- Message history ---
    messages: Annotated[List[Dict], add_messages]   # each message is {"role": ..., "content": ...}
