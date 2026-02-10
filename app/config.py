from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    """
    Centralized configuration management using Pydantic Settings.
    This file reads from your .env and provides type safety for the rest of the app.
    """
    # Vapi Configuration
    VAPI_API_KEY: str
    VAPI_SECRET: str
    
    # LLM & AI Services
    OPENAI_API_KEY: str
    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL: str = "openai/gpt-oss-20b"
    ELEVENLABS_API_KEY: Optional[str] = None
    CARTESIA_API_KEY: Optional[str] = None
    
    # Google Calendar
    GOOGLE_CALENDAR_ID: Optional[str] = None
    GOOGLE_SERVICE_ACCOUNT_FILE: str = "service-account.json"
    
    # Database & RAG
    POSTGRES_URL: str
    PINECONE_API_KEY: str
    PINECONE_INDEX_NAME: str
    PINECONE_ENVIRONMENT: str = "us-east-1"  # Default to us-east-1
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Supabase
    SUPABASE_URL: Optional[str] = None
    SUPABASE_KEY: Optional[str] = None
    
    # App Settings
    PORT: int = 8000
    DEBUG: bool = False
    
    # Load .env file automatically
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
