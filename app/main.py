
import time
import json
import sqlite3
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse

from app.config import settings
from app.graph.orchestrator import run_conversation_turn
from utils.logger import get_logger
from utils.streaming import stream_to_vapi

logger = get_logger("Main")
app = FastAPI(title="SOTA Voice AI Agent")

@app.on_event("startup")
async def startup_event():
    """Warming up services at startup to prevent turn latency."""
    logger.info("Server starting up - warming up RAG service...")
    from app.services.rag import initialize_rag
    initialize_rag()
    logger.info("Services warmed up.")

@app.get("/")
async def health_check():
    """Health check endpoint for the API."""
    logger.info("Health check requested.")
    return {"status": "healthy", "service": "voice-agent-backend"}

@app.post("/chat/completions")
async def vapi_custom_llm(request: Request):
    """
    Custom LLM endpoint for Vapi integration.
    
    Handles single-turn execution:
    - First call (no user message): Return greeting
    - Subsequent calls: Process user message through LangGraph
    """
    try:
        payload = await request.json()
        logger.info("=" * 60)
        logger.info("VAPI CUSTOM LLM REQUEST")
        logger.info("=" * 60)
        
  
        # 1. Extract call ID (REQUIRED for thread persistence)
        call_id = payload.get("call", {}).get("id")
        if not call_id:
            logger.error("Missing call.id in payload")
            raise HTTPException(status_code=400, detail="Missing call.id")

        # 2. Extract messages from payload
        messages = payload.get("messages", [])
        logger.info(f"Call ID: {call_id} | Total messages: {len(messages)}")
        
        model_name = payload.get("model", "gpt-4")
        
        # 3. Handle Greeting (First turn)
        if not messages or messages[-1]["role"] != "user":
            logger.info("First turn detected. Returning greeting.")
            async def greeting_generator():
                yield "Hello! This is Daniel from FamilyHealth. How can I help you today?"

            return StreamingResponse(
                stream_to_vapi(greeting_generator(), call_id, model_name),
                media_type="text/event-stream"
            )
            
        # 4. Process User Message
        user_message = messages[-1]["content"]
        logger.info(f"User message: {user_message}")

        # Run conversation turn with persistence
        langgraph_generator = run_conversation_turn(
            user_message=user_message,
            thread_id=call_id
        )

        return StreamingResponse(
            stream_to_vapi(langgraph_generator, call_id, model_name),
            media_type="text/event-stream"
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("custom_llm: Unhandled exception")
        raise HTTPException(status_code=500, detail="Internal Server Error")


@app.get("/test-vapi", response_class=HTMLResponse)
async def get_test_page():
    with open("test_vapi.html", "r", encoding="utf-8") as f:
        return f.read()