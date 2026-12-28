from datetime import datetime, timezone
import json
import logging
import sys
from typing import Any

#create a dummy log record to test the logging configuration
dummy_record = logging.makeLogRecord({})

#put all the default field names into a standard set
standard_logging_config = set(dummy_record.__dict__.keys())

#additional fields we want to include in the log records
standard_logging_config.update({"message", "asctime"})

_STANDARD_LOGGING_FIELDS = frozenset(standard_logging_config)

#creating the logger for the module
class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for logging"""

    def format(self, record: logging.LogRecord) -> str:
        log_payload : dict[str, Any] = {
            "timestamp":datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        for key, value in record.__dict__.items():
            if key not in _STANDARD_LOGGING_FIELDS and not key.startswith("_"):
                log_payload[key] = value


        #checking for record exceptions and format it 
        if record.exc_info is not None:
            log_payload["exception"] = self.formatException(record.exc_info)

        #in case, i set default to str, si thar i will not encounter any TypeError
        return json.dumps(log_payload, default=str)


def setup_logging(name: str = "job_runner", level: int = logging.INFO) -> logging.Logger:
    """Configure and return a structured JSON logger."""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    # Prevent duplicate log lines if setup_logging() is called multiple times
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JSONFormatter())
        logger.addHandler(handler)

    return logger

