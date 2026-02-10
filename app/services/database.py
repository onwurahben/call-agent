"""
Supabase database integration for patient records and appointments.
"""
from supabase import create_client, Client
from app.config import settings
from typing import List, Dict, Optional
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

def get_supabase_client() -> Client:
    """Initialize and return Supabase client."""
    if not settings.SUPABASE_URL or not settings.SUPABASE_KEY:
        logger.warning("Supabase not configured, database operations will be skipped")
        return None
    
    try:
        return create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
    except Exception as e:
        logger.exception(f"Failed to initialize Supabase client: {e}")
        return None


async def save_appointment(
    patient_name: str,
    patient_email: Optional[str],
    patient_phone: Optional[str],
    appointment_date: str,
    appointment_time: str,
    appointment_type: str,
    calendar_event_id: str
) -> Optional[str]:
    """
    Save appointment to database.
    
    Args:
        patient_name: Patient's full name
        patient_email: Patient's email
        patient_phone: Patient's phone number
        appointment_date: Date in "YYYY-MM-DD" format
        appointment_time: Time in "HH:MM" format
        appointment_type: Type of appointment
        calendar_event_id: Google Calendar event ID
    
    Returns:
        appointment_id: UUID of created appointment record, or None if Supabase not configured
    """
    supabase = get_supabase_client()
    if not supabase:
        logger.warning("Supabase not configured, skipping database save")
        return None
    
    try:
        data = {
            "patient_name": patient_name,
            "patient_email": patient_email,
            "patient_phone": patient_phone,
            "appointment_date": appointment_date,
            "appointment_time": appointment_time,
            "appointment_type": appointment_type,
            "calendar_event_id": calendar_event_id,
            "status": "confirmed"
        }
        
        result = supabase.table("appointments").insert(data).execute()
        appointment_id = result.data[0]["id"]
        
        logger.info(f"Saved appointment to database: {appointment_id}")
        return appointment_id
        
    except Exception as e:
        logger.exception(f"Error saving appointment to database: {e}")
        return None


async def get_patient_history(patient_email: str) -> List[Dict]:
    """
    Retrieve patient's appointment history.
    
    Args:
        patient_email: Patient's email address
    
    Returns:
        List of appointment records
    """
    supabase = get_supabase_client()
    if not supabase:
        return []
    
    try:
        result = supabase.table("appointments")\
            .select("*")\
            .eq("patient_email", patient_email)\
            .order("appointment_date", desc=True)\
            .execute()
        
        return result.data
        
    except Exception as e:
        logger.exception(f"Error retrieving patient history: {e}")
        return []


async def cancel_appointment_db(calendar_event_id: str):
    """
    Update appointment status to cancelled in database.
    
Args:
        calendar_event_id: Google Calendar event ID
    """
    supabase = get_supabase_client()
    if not supabase:
        return
    
    try:
        supabase.table("appointments")\
            .update({"status": "cancelled"})\
            .eq("calendar_event_id", calendar_event_id)\
            .execute()
        
        logger.info(f"Cancelled appointment in database: {calendar_event_id}")
        
    except Exception as e:
        logger.exception(f"Error cancelling appointment in database: {e}")
