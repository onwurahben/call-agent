from dateutil import parser
from datetime import datetime

test_cases = [
    ("2026-02-22", "21:00"),
    ("22nd of february", "9pm"),
    ("tomorrow", "morning"),
]

print(f"Today is: {datetime.now().strftime('%Y-%m-%d')}")
print("-" * 30)

for d, t in test_cases:
    try:
        combined = f"{d} {t}"
        dt = parser.parse(combined)
        
        # Simulating the forcing logic in calendar.py
        actual_date = parser.parse(d).date()
        dt = dt.replace(year=actual_date.year, month=actual_date.month, day=actual_date.day)
        
        print(f"Input: '{d}' + '{t}' -> Parsed OS: {dt.isoformat()}")
    except Exception as e:
        print(f"Input: '{d}' + '{t}' -> FAILED: {e}")
