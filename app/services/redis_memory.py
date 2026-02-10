"""
Redis memory service.
Two options for Redis:
1. Redis Cloud
2. Redis Docker container (Self-hosted in same server as the application)
We will use the Docker container for now. Better latency and more control.
"""

import json
import redis.asyncio as redis
from app.config import settings
from typing import Optional, Dict, Any

# Lazy Redis client
_redis_client: Optional[redis.Redis] = None

def get_redis_client() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.Redis(
            host=getattr(settings, "REDIS_HOST", "localhost"),
            port=getattr(settings, "REDIS_PORT", 6379),
            db=0,
            decode_responses=True,  # store strings instead of bytes
        )
    return _redis_client

async def save_state(call_id: str, state: Dict[str, Any], expire_seconds: int = 3600):
    """
    Save AgentState to Redis as JSON, with optional expiration.
    """
    client = get_redis_client()
    await client.set(call_id, json.dumps(state), ex=expire_seconds)

async def load_state(call_id: str) -> Optional[Dict[str, Any]]:
    """
    Load AgentState from Redis.
    """
    client = get_redis_client()
    data = await client.get(call_id)
    if data:
        return json.loads(data)
    return None

async def delete_state(call_id: str):
    """
    Delete AgentState (optional).
    """
    client = get_redis_client()
    await client.delete(call_id)
