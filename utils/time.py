"""
Speech-friendly time formatting utilities.

Converts machine-readable time formats (e.g. "09:00", "14:30") into
natural language suitable for text-to-speech engines.
"""


def format_time_for_speech(time_str: str) -> str:
    """
    Convert 24h time string to speech-friendly 12h format.
    
    Examples:
        "09:00"  → "9 AM"
        "09:30"  → "9:30 AM"
        "14:00"  → "2 PM"
        "14:30"  → "2:30 PM"
        "12:00"  → "12 PM"
        "00:00"  → "12 AM"
    """
    try:
        parts = time_str.strip().split(":")
        hour = int(parts[0])
        minute = int(parts[1]) if len(parts) > 1 else 0

        period = "AM" if hour < 12 else "PM"
        display_hour = hour % 12
        if display_hour == 0:
            display_hour = 12

        if minute == 0:
            return f"{display_hour} {period}"
        return f"{display_hour}:{minute:02d} {period}"
    except (ValueError, IndexError):
        # If parsing fails, return the original string
        return time_str


def format_date_for_speech(date_str: str) -> str:
    """
    Convert ISO date string to speech-friendly format.
    
    Examples:
        "2026-02-22" → "February 22nd, 2026"
    """
    try:
        from datetime import datetime
        dt = datetime.strptime(date_str.strip(), "%Y-%m-%d")
        
        day = dt.day
        if 11 <= day <= 13:
            suffix = "th"
        elif day % 10 == 1:
            suffix = "st"
        elif day % 10 == 2:
            suffix = "nd"
        elif day % 10 == 3:
            suffix = "rd"
        else:
            suffix = "th"
        
        return f"{dt.strftime('%B')} {day}{suffix}, {dt.year}"
    except (ValueError, IndexError):
        return date_str
