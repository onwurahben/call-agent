from typing import Optional, Dict
from app.graph.state import AgentState
from app.services.llm import (
    extract_patient_details,
    classify_user_intent,
    generate_reply,
)
from app.services.prompts import CONFIRM_BOOKING_PROMPT_TEMPLATE
from app.services.calendar import get_available_slots, create_appointment, cancel_appointment
from app.services.database import save_appointment, cancel_appointment_db
from app.services.rag import search_knowledge_base
import logging
import asyncio
from utils.logger import get_logger
from utils.time import format_time_for_speech, format_date_for_speech

logger = get_logger("Nodes")


# --- Nodes ---


async def classify_intent(state: AgentState) -> AgentState:
    """Classify the user's intent from their latest message."""
    try:
        logger.info("classify_intent: started")
        
        # CRITICAL: Clear assistant_message from prior turn so routing decisions are fresh.
        # Without this, the checkpointer preserves the old message and routing
        # short-circuits to END instead of progressing through the graph.
        state["assistant_message"] = None
        
        # Robustly handle both dicts and BaseMessage (HumanMessage/AIMessage) objects
        raw_messages = state.get("messages", [])
        conversation_history = []
        for msg in raw_messages:
            if isinstance(msg, dict):
                conversation_history.append(msg)
            else:
                # Assuming LangGraph BaseMessage object
                role = "user" if msg.type == "human" else "assistant"
                conversation_history.append({"role": role, "content": msg.content})

        latest_message = conversation_history[-1]["content"] if conversation_history else ""
        
        # Parallel optimization: Trigger RAG search immediately while classifying
        if latest_message:
            logger.info("classify_intent: pre-fetching RAG search")
            state["rag_result"] = asyncio.create_task(search_knowledge_base(latest_message))

        if not latest_message:
            state["user_intent"] = "ask_faq"
            logger.info("classify_intent: defaulting to ask_faq (no message)")
        else:
            intent = await classify_user_intent(conversation_history, latest_message)
            state["user_intent"] = intent
            logger.info(f"classify_intent: intent={intent}")
            
        # CRITICAL: Await the RAG task before this node completes
        # This preserves the parallelization benefit while avoiding serialization errors
        if "rag_result" in state and not isinstance(state["rag_result"], str):
            logger.info("classify_intent: awaiting RAG task to prevent serialization error")
            state["rag_result"] = await state["rag_result"]
            
    except Exception:
        logger.exception("classify_intent failed")
        state["user_intent"] = "none"

    return state


async def capture_details(state: AgentState) -> AgentState:
    """Extract patient and appointment details from the conversation."""
    try:
        logger.info("capture_details: started")
        
        # Format history consistently
        raw_messages = state.get("messages", [])
        conversation_history = []
        for msg in raw_messages:
            if isinstance(msg, dict):
                conversation_history.append(msg)
            else:
                role = "user" if msg.type == "human" else "assistant"
                conversation_history.append({"role": role, "content": msg.content})

        if not conversation_history:
            state["assistant_message"] = "Please provide your appointment details."
            logger.info("capture_details: no messages in history")
            return state

        # Extract details from the entire conversation history to maintain context
        patient_name, appointment_time, patient_phone, patient_email, appointment_date, appointment_type = await extract_patient_details(conversation_history)

        # Update state with extracted details
        if patient_name: state["patient_name"] = patient_name
        if appointment_time: state["appointment_time"] = appointment_time
        if patient_phone: state["patient_phone"] = patient_phone
        if patient_email: state["patient_email"] = patient_email
        if appointment_date: state["appointment_date"] = appointment_date
        if appointment_type: state["appointment_type"] = appointment_type

        # Check if we still need more details
        if not all([state.get("patient_name"), state.get("appointment_time"), 
                   state.get("appointment_date"), state.get("appointment_type")]):
            missing = []
            if not state.get("patient_name"): missing.append("name")
            if not state.get("appointment_date"): missing.append("date")
            if not state.get("appointment_time"): missing.append("time")
            if not state.get("appointment_type"): missing.append("appointment type")
            
            state["assistant_message"] = f"I still need your {', '.join(missing)}. Could you provide that?"
            logger.info(f"capture_details: missing {missing}")
        else:
            logger.info("capture_details: all details captured")

        logger.info(
            f"capture_details: extracted name={bool(state.get('patient_name'))} "
            f"time={bool(state.get('appointment_time'))} phone={bool(state.get('patient_phone'))} "
            f"email={bool(state.get('patient_email'))} date={bool(state.get('appointment_date'))} "
            f"type={bool(state.get('appointment_type'))}"
        )

    except Exception:
        logger.exception("capture_details failed")
        state["assistant_message"] = "Sorry, I couldn't understand. Could you provide your details again?"

    return state


async def check_availability(state: AgentState) -> AgentState:
    """Check calendar availability for the given date and time."""
    try:
        logger.info("check_availability: started")
        date = state.get("appointment_date", "requested date")
        appt_type = state.get("appointment_type", "checkup")
        
        # Get real available slots from Google Calendar
        available_slots = await get_available_slots(date, appt_type)
        state["available_slots"] = available_slots
        
        if available_slots:
            # Present first 3 available slots in speech-friendly format
            speech_slots = [format_time_for_speech(s) for s in available_slots[:3]]
            slots_text = ", ".join(speech_slots)
            speech_date = format_date_for_speech(date)
            response_text = f"I have openings for a {appt_type} on {speech_date} at {slots_text}. Which time works best for you?"
            state["confirmation_required"] = True
        else:
            response_text = f"I'm sorry, I don't have any openings on {date}. Would you like to try a different date?"
            state["confirmation_required"] = False
        
        state["assistant_message"] = response_text
        state["last_tool_response"] = response_text
        logger.info(f"check_availability: found {len(available_slots)} slots")

    except Exception:
        logger.exception("check_availability failed")
        state["assistant_message"] = "I'm having trouble checking availability right now. Could you try again?"
        state["last_tool_response"] = state["assistant_message"]

    return state


async def confirm_appointment(state: AgentState) -> AgentState:
    """Confirm and book the appointment."""
    try:
        logger.info("confirm_appointment: started")
        
        # Create calendar event
        event_id = await create_appointment(
            patient_name=state.get("patient_name", ""),
            patient_email=state.get("patient_email"),
            patient_phone=state.get("patient_phone"),
            appointment_date=state.get("appointment_date", ""),
            appointment_time=state.get("appointment_time", ""),
            appointment_type=state.get("appointment_type", "checkup")
        )
        state["calendar_event_id"] = event_id
        
        # Save to database
        appointment_id = await save_appointment(
            patient_name=state.get("patient_name", ""),
            patient_email=state.get("patient_email"),
            patient_phone=state.get("patient_phone"),
            appointment_date=state.get("appointment_date", ""),
            appointment_time=state.get("appointment_time", ""),
            appointment_type=state.get("appointment_type", "checkup"),
            calendar_event_id=event_id
        )
        state["appointment_id"] = appointment_id
        
        # Generate confirmation message with speech-friendly formatting
        confirmation_text = CONFIRM_BOOKING_PROMPT_TEMPLATE.format(
            patient_name=state.get("patient_name", ""),
            appointment_date=format_date_for_speech(state.get("appointment_date", "")),
            appointment_time=format_time_for_speech(state.get("appointment_time", "")),
            appointment_type=state.get("appointment_type", "appointment"),
        )
        state["assistant_message"] = confirmation_text
        state["confirmation_required"] = False
        state["booked_status"] = True
        logger.info(f"confirm_appointment: booking complete - event_id: {event_id}")
        
    except Exception:
        logger.exception("confirm_appointment failed")
        state["assistant_message"] = "Sorry, I couldn't confirm your appointment. Could you try again?"

    return state


async def handle_cancellation(state: AgentState) -> AgentState:
    """Handle appointment cancellation."""
    try:
        logger.info("handle_cancellation: started")
        state["booked_status"] = False
        state["assistant_message"] = "Your appointment has been cancelled. Is there anything else I can help you with?"
        logger.info("handle_cancellation: appointment cancelled")
    except Exception:
        logger.exception("handle_cancellation failed")
        state["assistant_message"] = "Sorry, I couldn't cancel your appointment. Could you try again?"

    return state


async def route_to_rag(state: AgentState) -> AgentState:
    """Route query to knowledge base / RAG system with conversation awareness."""
    try:
        logger.info("route_to_rag: started")
        
        # Robustly handle both dicts and BaseMessage objects
        raw_messages = state.get("messages", [])
        messages_formatted = []
        for msg in raw_messages:
            if isinstance(msg, dict):
                messages_formatted.append(msg)
            else:
                role = "user" if msg.type == "human" else "assistant"
                messages_formatted.append({"role": role, "content": msg.content})

        # Get the user's last message
        user_query = messages_formatted[-1]["content"] if messages_formatted else ""
        
        # Build conversation history for context-aware retrieval
        chat_history = []
        for msg in messages_formatted[:-1]:  # Exclude current query
            chat_history.append({
                "role": msg.get("role", "user"),
                "content": msg.get("content", "")
            })
        
        # Use pre-fetched RAG answer if available
        rag_task = state.get("rag_result")
        if rag_task and not isinstance(rag_task, str):
            logger.info("route_to_rag: awaiting pre-fetched RAG task")
            rag_answer = await rag_task
            state["rag_result"] = rag_answer # Cache the string result
        else:
            # Fallback to direct search if pre-fetch wasn't triggered
            rag_answer = await search_knowledge_base(
                query=user_query,
                chat_history=chat_history if chat_history else None,
                similarity_threshold=0.7
            )
        
        if rag_answer:
            # Found relevant answer in knowledge base
            state["assistant_message"] = rag_answer
            logger.info("route_to_rag: returned answer from knowledge base")
        else:
            # No good match, fall back to LLM with general context
            logger.info("route_to_rag: no match in KB, using LLM fallback")
            clinic_context = """
            Dental Clinic Information:
            - Office hours: Monday-Friday 9AM-5PM
            - We accept most major insurance plans
            - Services: cleanings, fillings, crowns, root canals, whitening
            - Emergency appointments available
            """
            
            rag_response = await generate_reply(
                state,
                clinic_context=clinic_context
            )
            state["assistant_message"] = rag_response
        
        state["last_tool_response"] = state["assistant_message"]
        
    except Exception:
        logger.exception("route_to_rag failed")
        state["assistant_message"] = "I'm sorry, I'm having trouble accessing that information right now. Could you rephrase your question?"

    return state



async def ask_for_clarification(state: AgentState) -> AgentState:
    """Ask the user for clarification when intent is unclear."""
    try:
        logger.info("ask_for_clarification: started")
        clarification_text = await generate_reply(state, clinic_context="Please clarify your request.")
        state["assistant_message"] = clarification_text
        logger.info("ask_for_clarification: clarification requested")
    except Exception:
        logger.exception("ask_for_clarification failed")
        state["assistant_message"] = "I'm sorry, I didn't understand. Could you please rephrase that?"

    return state


async def end_conversation(state: AgentState) -> AgentState:
    """Handle end-of-conversation. Provides a goodbye message with booking summary if applicable."""
    try:
        logger.info("end_conversation: started")

        if state.get("booked_status"):
            # Summarise the booking and say goodbye
            name = state.get("patient_name", "")
            date = format_date_for_speech(state.get("appointment_date", ""))
            time = format_time_for_speech(state.get("appointment_time", ""))
            appt_type = state.get("appointment_type", "appointment")
            state["assistant_message"] = (
                f"Your appointment is confirmed! "
                f"{name}, {appt_type} on {date} at {time}. "
                f"Thank you for calling, have a great day!"
            )
            # Clear flow-control flags
            state["booked_status"] = False
            state["available_slots"] = None
        else:
            state["assistant_message"] = "Thank you for calling! Have a great day. Goodbye!"

        logger.info("end_conversation: done")
    except Exception:
        logger.exception("end_conversation failed")
        state["assistant_message"] = "Thank you for calling! Goodbye."

    return state

async def handle_greeting(state: AgentState) -> AgentState:
    """Handle simple greetings with a fast, static response."""
    try:
        logger.info("handle_greeting: started")
        
        # Context-aware greeting: Full intro for start of call, short follow-up otherwise.
        messages = state.get("messages", [])
        if len(messages) <= 2: # Call ID + First User Message
            state["assistant_message"] = "Hello! This is Daniel from FamilyHealth. How can I help you today?"
        else:
            state["assistant_message"] = "Hi! I'm still here. How else can I help you?"
            
        logger.info(f"handle_greeting: done (history_len={len(messages)})")
    except Exception:
        logger.exception("handle_greeting failed")
        state["assistant_message"] = "Hello! How can I help you?"

    return state
