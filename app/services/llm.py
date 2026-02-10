"""
LLM helper functions.

Use statements (flow):
- This module provides a small set of async helpers used by graph nodes.
- We keep OpenAI and Groq client initialization lazy to avoid import-time failures and to
  centralize key validation.
- We keep prompts in `app/services/prompts.py` for maintainability.
"""

import asyncio
import json
from datetime import datetime
from typing import Any, Dict, Optional, Tuple, List

from openai import OpenAI

from app.config import settings
from app.services.prompts import (
    EXTRACT_PATIENT_DETAILS_SYSTEM,
    EXTRACT_PATIENT_DETAILS_USER_TEMPLATE,
    CLASSIFY_INTENT_SYSTEM,
    CLASSIFY_INTENT_USER_TEMPLATE,
    RECEPTIONIST_SYSTEM_TEMPLATE,
    REPLY_USER_TEMPLATE,
    STATE_SUMMARY_TEMPLATE,
)
from utils.logger import get_logger

logger = get_logger("LLM")

# NOTE: We lazy-load the clients to follow the "helper function" rule.
_OPENAI_CLIENT: Optional[OpenAI] = None
_GROQ_CLIENT: Optional[OpenAI] = None


def get_openai_client() -> OpenAI:
    """
    Lazily instantiate and cache the OpenAI client.

    Use statements (flow):
    - Validate required keys only when the client is actually needed.
    - Cache the client so we don't recreate it per request.
    """
    global _OPENAI_CLIENT

    if _OPENAI_CLIENT is not None:
        return _OPENAI_CLIENT

    try:
        api_key = getattr(settings, "OPENAI_API_KEY", None)
        if not api_key or not str(api_key).strip():
            raise ValueError("OPENAI_API_KEY is missing or empty.")

        logger.info("Initializing OpenAI client (lazy-load).")
        _OPENAI_CLIENT = OpenAI(api_key=api_key)
        return _OPENAI_CLIENT
    except Exception:
        logger.exception("Failed to initialize OpenAI client.")
        raise


def get_groq_client() -> OpenAI:
    """Lazily instantiate and cache the Groq client (OpenAI-compatible)."""
    global _GROQ_CLIENT
    if _GROQ_CLIENT is not None:
        return _GROQ_CLIENT

    try:
        api_key = getattr(settings, "GROQ_API_KEY", None)
        if not api_key or not str(api_key).strip():
            # Fallback to OpenAI if no Groq key, to prevent total failure
            logger.warning("GROQ_API_KEY missing - falling back to OpenAI.")
            return get_openai_client()

        logger.info("Initializing Groq client (OpenAI-compatible).")
        _GROQ_CLIENT = OpenAI(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1"
        )
        return _GROQ_CLIENT
    except Exception:
        logger.exception("Failed to initialize Groq client.")
        return get_openai_client()


async def _run_in_thread(fn, *args, **kwargs):
    """Run blocking SDK calls safely from async code."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, lambda: fn(*args, **kwargs))


async def extract_patient_details(conversation_history: List[Dict[str, str]]) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str], Optional[str], Optional[str]]:
    """
    Extract patient details from conversation history.

    Returns: 
        patient_name, appointment_time, patient_phone, patient_email, appointment_date, appointment_type
    """
    try:
        logger.info("extract_patient_details: start")

        current_date_str = datetime.now().strftime("%Y-%m-%d")
        system_prompt = EXTRACT_PATIENT_DETAILS_SYSTEM.format(current_date=current_date_str)
        
        # Format history for extraction
        history_text = "\n".join([
            f"{msg['role']}: {msg['content']}" 
            for msg in conversation_history 
            if isinstance(msg, dict)
        ])
        
        user_prompt = EXTRACT_PATIENT_DETAILS_USER_TEMPLATE.format(
            history=history_text,
            current_date=current_date_str
        )

        def _call() -> str:
            # Use Groq for consistent ultra-fast extraction
            client = get_groq_client()
            model = settings.GROQ_MODEL if client == _GROQ_CLIENT else "gpt-4o-mini"
            
            logger.info("extract_patient_details: calling %s via %s", model, "Groq" if client == _GROQ_CLIENT else "OpenAI")
            
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"}
            )
            return resp.choices[0].message.content

        raw_text = await _run_in_thread(_call)

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError:
            logger.warning("extract_patient_details: model did not return valid JSON.")
            return None, None, None, None, None, None

        # Extract all fields, defaulting to None if missing
        patient_name = data.get("patient_name") or None
        appointment_time = data.get("appointment_time") or None
        patient_phone = data.get("patient_phone") or None
        patient_email = data.get("patient_email") or None
        appointment_date = data.get("appointment_date") or None
        appointment_type = data.get("appointment_type") or None

        # Critical checkpoint: log only presence of fields
        logger.info(
            "extract_patient_details: extracted fields present? name=%s time=%s phone=%s email=%s date=%s type=%s",
            bool(patient_name),
            bool(appointment_time),
            bool(patient_phone),
            bool(patient_email),
            bool(appointment_date),
            bool(appointment_type),
        )

        return patient_name, appointment_time, patient_phone, patient_email, appointment_date, appointment_type

    except Exception:
        logger.exception("extract_patient_details: failed")
        return None, None, None, None, None, None



async def classify_user_intent(
    conversation_history: List[Dict[str, str]],
    latest_message: str,
) -> str:
    """
    Classify the user's intent based on conversation history and the latest message.

    Use statements (flow):
    - Uses `CLASSIFY_INTENT_SYSTEM` and `CLASSIFY_INTENT_USER_TEMPLATE` prompts.
    - Returns a single string representing the classified intent.
    """
    try:
        logger.info("classify_user_intent: started")

        current_date_str = datetime.now().strftime("%Y-%m-%d")
        system_prompt = CLASSIFY_INTENT_SYSTEM.format(current_date=current_date_str)
        
        # Format history for LLM
        history_text = "\n".join([
            f"{msg['role']}: {msg['content']}" 
            for msg in conversation_history 
            if isinstance(msg, dict)
        ])
        
        user_prompt = CLASSIFY_INTENT_USER_TEMPLATE.format(
            conversation_history=history_text,
            latest_message=latest_message,
        )

        def _call() -> str:
            # Use Groq for ultra-low latency intent classification
            client = get_groq_client()
            # If using Groq client, model comes from settings (gpt-oss-20b)
            model = settings.GROQ_MODEL if client == _GROQ_CLIENT else "gpt-4o-mini"
            
            logger.info("classify_user_intent: calling %s via %s", model, "Groq" if client == _GROQ_CLIENT else "OpenAI")
            
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            return resp.choices[0].message.content

        intent = await _run_in_thread(_call)
        intent = (intent or "none").strip().lower()
        logger.info("classify_user_intent: classified as %s", intent)
        return intent
    except Exception:
        logger.exception("classify_user_intent: failed")
        return "none"


async def generate_reply(state: Dict[str, Any], clinic_context: Optional[str] = None) -> str:
    """
    Generate the next assistant reply from current state.

    Use statements (flow):
    - Summarize state into a compact text block for the model.
    - Inject optional clinic context (RAG) into the system prompt.
    - Ask the model for the next natural-language utterance.

    Logging notes:
    - We do not log full conversation text to reduce PHI exposure.
    """
    try:
        logger.info("generate_reply: start")

        messages = state.get("messages", [])
        last_user_message = messages[-1] if messages else ""
        if isinstance(last_user_message, dict):
            last_user_message = last_user_message.get("content", "")

        system_prompt = RECEPTIONIST_SYSTEM_TEMPLATE.format(
            clinic_type="dental/vision",
            clinic_context=clinic_context or "N/A",
        )
        state_summary = STATE_SUMMARY_TEMPLATE.format(
            patient_name=state.get("patient_name"),
            patient_phone=state.get("patient_phone"),
            patient_email=state.get("patient_email"),
            appointment_date=state.get("appointment_date"),
            appointment_time=state.get("appointment_time"),
            appointment_type=state.get("appointment_type"),
            available_slots=state.get("available_slots"),
            selected_slot=state.get("selected_slot"),
            confirmation_required=state.get("confirmation_required"),
            booked_status=state.get("booked_status"),
            user_intent=state.get("user_intent"),
            last_tool_response=state.get("last_tool_response"),
        )
        user_prompt = REPLY_USER_TEMPLATE.format(
            last_user_message=last_user_message,
            state_summary=state_summary,
        )

        # Format history for LLM (last 10 messages to keep context window manageable)
        history_messages = []
        raw_messages = state.get("messages", [])
        
        # We take all but the last message for history, as the last one is handled in user_prompt
        # This prevents duplication while providing full context.
        context_window = raw_messages[-11:-1] if len(raw_messages) > 1 else []
        for msg in context_window:
            if hasattr(msg, "type"): # LangChain BaseMessage
                role = "user" if msg.type == "human" else "assistant"
                history_messages.append({"role": role, "content": msg.content})
            elif isinstance(msg, dict):
                history_messages.append(msg)

        def _call() -> str:
            # Use Groq for ultra-low latency response generation
            client = get_groq_client()
            model = settings.GROQ_MODEL if client == _GROQ_CLIENT else "gpt-4o-mini"
            
            logger.info("generate_reply: calling %s via %s", model, "Groq" if client == _GROQ_CLIENT else "OpenAI")
            
            # Construct message list: System -> History -> Current Turn
            full_messages = [{"role": "system", "content": system_prompt}]
            full_messages.extend(history_messages)
            full_messages.append({"role": "user", "content": user_prompt})
            
            resp = client.chat.completions.create(
                model=model,
                messages=full_messages,
            )
            return resp.choices[0].message.content

        reply = await _run_in_thread(_call)
        reply = (reply or "").strip()

        logger.info("generate_reply: success (reply_len=%s)", len(reply))
        return reply or "Sorry—could you repeat that?"
    except Exception:
        logger.exception("generate_reply: failed")
        return "Sorry—I'm having trouble right now. Could you try again?"