import json
import time
from typing import AsyncGenerator

async def stream_to_vapi(
    langgraph_generator: AsyncGenerator, 
    call_id: str, 
    model: str = "gpt-4"
) -> AsyncGenerator[str, None]:
    """
    Takes an async generator from LangGraph and yields 
    Vapi-formatted Server-Sent Events (SSE) chunks.
    """
    # 0. Send a single space immediately to keep Vapi alive during long processing (e.g. RAG)
    # This prevents Vapi from timing out while classification and search are running.
    initial_chunk = {
        "id": f"chatcmpl-{call_id}",
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "delta": {"content": " "},
                "finish_reason": None
            }
        ]
    }
    yield f"data: {json.dumps(initial_chunk)}\n\n"

    
    async for langgraph_chunk in langgraph_generator:
        # 1. Extract text from the LangGraph chunk
        # Adjust based on your LangGraph structure (e.g., node output)
        content = str(langgraph_chunk)
        
        if content:
            # 2. Format for Vapi
            chunk = {
                "id": f"chatcmpl-{call_id}",
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"content": content},
                        "finish_reason": None
                    }
                ]
            }
            yield f"data: {json.dumps(chunk)}\n\n"
    
    # 3. Finalize the stream for Vapi
    final_chunk = {
        "id": f"chatcmpl-{call_id}",
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "delta": {},
                "finish_reason": "stop"
            }
        ]
    }
    yield f"data: {json.dumps(final_chunk)}\n\n"
    yield "data: [DONE]\n\n"