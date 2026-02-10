"""
Conversation orchestrator for the voice agent.
"""

from typing import Optional, Tuple, AsyncGenerator
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from app.graph.state import AgentState
from app.graph.graph import agent_workflow
from utils.logger import get_logger

logger = get_logger("Orchestrator")


def create_initial_state() -> AgentState:
    """
    Create a fresh AgentState for a new call/session.
    """
    return {
        "patient_name": None,
        "patient_phone": None,
        "patient_email": None,
        "appointment_date": None,
        "appointment_time": None,
        "appointment_type": None,
        "available_slots": None,
        "selected_slot": None,
        "booked_status": False,
        "confirmation_required": False,
        "user_intent": None,
        "assistant_message": None,
        "details_requested": False,
        "clinic_context": None,
        "last_tool_response": None,
        "messages": [],
    }


async def run_conversation_turn(
    user_message: Optional[str],
    thread_id: str,
    clinic_context: Optional[str] = None,
) -> AsyncGenerator[str, None]:
    """
    Run one conversational turn and yield assistant message chunks.
    Uses LangGraph's native checkpointer for state management via thread_id.
    """
    try:
        logger.info(f"run_conversation_turn: thread_id={thread_id}")

        # Proper Async Lifecycle: Open the checkpointer here
        async with AsyncSqliteSaver.from_conn_string("checkpoints.db") as memory:
            
            # Compile graph WITH the active checkpointer
            graph = agent_workflow.compile(checkpointer=memory)

            # 1. Config for checkpointer
            config = {"configurable": {"thread_id": thread_id}}

            # 2. Prepare Input
            input_data = None
            if user_message:
                input_data = {"messages": [{"role": "user", "content": user_message}]}
            
            # 3. Stream through the graph
            yielded_any = False
            
            async for event in graph.astream(
                input_data, 
                config=config, 
                stream_mode="values"
            ):
                assistant_message = event.get("assistant_message")
                # We grab the most recent assistant message from the state
                if assistant_message:
                    last_full_message = assistant_message

            # After the stream completes, we yield the final message content
            final_state = await graph.aget_state(config)
            assistant_message = final_state.values.get("assistant_message")
            
            if assistant_message:
                logger.info(f"Assistant message: {assistant_message}")
                yield assistant_message
                yielded_any = True

            logger.info(f"run_conversation_turn: completed turn. yielded_any={yielded_any}")
            
            # Safety fallback
            if not yielded_any:
                fallback = "How can I help you today?"
                yield fallback

    except Exception:
        logger.exception("run_conversation_turn: unhandled error")
        yield "Sorry—I'm having trouble right now. Could you try again?"
