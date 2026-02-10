import logging
import os
import re
from logging.handlers import RotatingFileHandler

# Ensure logs directory exists
LOG_DIR = "logs"
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

class PHIFilter(logging.Filter):
    """
    A SOTA logging filter that scrubs PII/PHI using high-performance regex.
    Masks phone numbers, emails, and potential health IDs.
    """
    def filter(self, record):
        if not isinstance(record.msg, str):
            return True
            
        # Regex Patterns for PHI
        patterns = {
            r"[\w\.-]+@[\w\.-]+\.\w+": "[EMAIL_REDACTED]",
            r"(\+?\d{1,2}\s?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}": "[PHONE_REDACTED]",
            r"\b\d{3}-\d{2}-\d{4}\b": "[SSN_REDACTED]",  # If applicable
            # Add more patterns like Doctor names or Clinic IDs if needed
        }
        
        for pattern, replacement in patterns.items():
            record.msg = re.sub(pattern, replacement, record.msg)
            
        return True

def get_logger(name: str):
    """
    Centralized logger with RotatingFileHandler and PII scrubbing.
    In production, this should redact names/phones before logging.
    - Max size: 10MB
    - Backup count: 5 files
    """
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    # Prevent duplicate handlers if get_logger is called multiple times
    if not logger.handlers:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )

        # File Handler (Rotating)
        file_handler = RotatingFileHandler(
            os.path.join(LOG_DIR, "app.log"), 
            maxBytes=10*1024*1024, # 10MB
            backupCount=5
        )
        file_handler.setFormatter(formatter)
        
        # Console Handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)

        # Add Handler and Filter
        phi_filter = PHIFilter()
        logger.addFilter(phi_filter)
        
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)

    # Add PII scrubbing middleware here
    return logger
