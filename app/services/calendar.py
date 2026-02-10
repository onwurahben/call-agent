"""
Google Calendar integration for appointment scheduling.
"""
from google.oauth2 import service_account
from googleapiclient.discovery import build
from datetime import datetime, timedelta
from dateutil import parser
from typing import List, Optional
import logging
from app.config import settings

logger = logging.getLogger(__name__)

SCOPES = ['https://www.googleapis.com/auth/calendar']

def get_calendar_service():
    """Initialize and return Google Calendar API service."""
    try:
        credentials = service_account.Credentials.from_service_account_file(
            settings.GOOGLE_SERVICE_ACCOUNT_FILE,
            scopes=SCOPES
        )
        return build('calendar', 'v3', credentials=credentials)
    except Exception as e:
        logger.exception(f"Failed to initialize calendar service: {e}")
        raise


async def get_available_slots(
    date: str, 
    appointment_type: str = "checkup"
) -> List[str]:
    """
    Returns available time slots for a given date.
    
    Args:
        date: Date in "YYYY-MM-DD" format
        appointment_type: Type of appointment (checkup, cleaning, emergency)
    
    Returns:
        List of available time slots in "HH:MM" format (e.g., ["09:00", "10:30"])
    """
    try:
        service = get_calendar_service()
        
        # Parse date robustly
        try:
            base_date = parser.parse(date)
            date_str = base_date.strftime("%Y-%m-%d")
        except Exception:
            logger.warning(f"Failed to parse date '{date}', using original")
            date_str = date

        # Define business hours (9 AM to 5 PM)
        start_datetime = parser.parse(f"{date_str} 09:00:00")
        end_datetime = parser.parse(f"{date_str} 17:00:00")
        
        # Get existing events for the day
        if settings.GOOGLE_CALENDAR_ID:
            events_result = service.events().list(
                calendarId=settings.GOOGLE_CALENDAR_ID,
                timeMin=start_datetime.isoformat() + 'Z',
                timeMax=end_datetime.isoformat() + 'Z',
                singleEvents=True,
                orderBy='startTime'
            ).execute()
            
            events = events_result.get('items', [])
        else:
            logger.warning("GOOGLE_CALENDAR_ID not configured, returning mock slots")
            events = []
        
        # Determine appointment duration based on type
        duration_map = {
            "checkup": 30,
            "cleaning": 60,
            "emergency": 45,
            "consultation": 30
        }
        duration_minutes = duration_map.get(appointment_type.lower(), 30)
        
        # Generate all possible 30-minute slots
        all_slots = []
        current_time = start_datetime
        while current_time < end_datetime:
            all_slots.append(current_time)
            current_time += timedelta(minutes=30)
        
        # Filter out booked slots
        available_slots = []
        for slot in all_slots:
            slot_end = slot + timedelta(minutes=duration_minutes)
            
            # Check if this slot overlaps with any existing event
            is_available = True
            for event in events:
                event_start = parser.parse(event['start'].get('dateTime', event['start'].get('date')))
                event_end = parser.parse(event['end'].get('dateTime', event['end'].get('date')))
                
                # Check for overlap
                if (slot < event_end and slot_end > event_start):
                    is_available = False
                    break
            
            if is_available:
                available_slots.append(slot.strftime("%H:%M"))
        
        logger.info(f"Found {len(available_slots)} available slots for {date}")
        return available_slots[:5]  # Return first 5 available slots
        
    except Exception as e:
        logger.exception(f"Error getting available slots: {e}")
        # Return mock data if calendar API fails
        return ["09:00", "10:30", "14:00"]


async def create_appointment(
    patient_name: str,
    patient_email: Optional[str],
    patient_phone: Optional[str],
    appointment_date: str,
    appointment_time: str,
    appointment_type: str
) -> str:
    """
    Creates a calendar event for an appointment.
    
    Args:
        patient_name: Patient's full name
        patient_email: Patient's email (optional)
        patient_phone: Patient's phone (optional)
        appointment_date: Date in "YYYY-MM-DD" format
        appointment_time: Time in "HH:MM" format
        appointment_type: Type of appointment
    
    Returns:
        event_id: Google Calendar event ID
    """
    try:
        service = get_calendar_service()
        
        # Determine duration based on type
        duration_map = {
            "checkup": 30,
            "cleaning": 60,
            "emergency": 45,
            "consultation": 30
        }
        duration = duration_map.get(appointment_type.lower(), 30)
        
        # Parse datetime robustly
        try:
            # Combine if they are separate components, or just parse if one is already a full datetime
            combined_str = f"{appointment_date} {appointment_time}"
            start_datetime = parser.parse(combined_str)
            
            # If time was like "9pm" it might not have the right date if parsed in isolation
            # but combining them usually works. We force the date component if possible.
            actual_date = parser.parse(appointment_date).date()
            start_datetime = start_datetime.replace(year=actual_date.year, month=actual_date.month, day=actual_date.day)
            
        except Exception as e:
            logger.error(f"Failed to parse datetime '{appointment_date} {appointment_time}': {e}")
            # Fallback to existing logic if parser fails
            start_datetime = datetime.fromisoformat(f"{appointment_date}T{appointment_time}")
        end_datetime = start_datetime + timedelta(minutes=duration)
        
        # Build event description
        description_parts = [f"Patient: {patient_name}"]
        if patient_phone:
            description_parts.append(f"Phone: {patient_phone}")
        if patient_email:
            description_parts.append(f"Email: {patient_email}")
        
        event = {
            'summary': f'{appointment_type.title()} - {patient_name}',
            'description': '\n'.join(description_parts),
            'start': {
                'dateTime': start_datetime.isoformat(),
                'timeZone': 'America/New_York',  # TODO: Make configurable
            },
            'end': {
                'dateTime': end_datetime.isoformat(),
                'timeZone': 'America/New_York',
            },
        }
        
        # Add attendee if email provided
        if patient_email:
            event['attendees'] = [{'email': patient_email}]
        
        if not settings.GOOGLE_CALENDAR_ID:
            logger.warning("GOOGLE_CALENDAR_ID not configured, returning mock event ID")
            return "mock-event-id-12345"
        
        created_event = service.events().insert(
            calendarId=settings.GOOGLE_CALENDAR_ID,
            body=event,
            sendUpdates='all' if patient_email else 'none'
        ).execute()
        
        event_id = created_event['id']
        logger.info(f"Created calendar event {event_id} for {patient_name} on {appointment_date} at {appointment_time}")
        
        return event_id
        
    except Exception as e:
        logger.exception(f"Error creating appointment: {e}")
        raise


async def cancel_appointment(event_id: str):
    """
    Cancels a calendar event.
    
    Args:
        event_id: Google Calendar event ID
    """
    try:
        if not settings.GOOGLE_CALENDAR_ID:
            logger.warning("GOOGLE_CALENDAR_ID not configured, skipping cancellation")
            return
        
        service = get_calendar_service()
        service.events().delete(
            calendarId=settings.GOOGLE_CALENDAR_ID,
            eventId=event_id,
            sendUpdates='all'
        ).execute()
        
        logger.info(f"Cancelled calendar event {event_id}")
        
    except Exception as e:
        logger.exception(f"Error cancelling appointment: {e}")
        raise
