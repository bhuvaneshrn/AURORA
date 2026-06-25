"""
PII Redaction
-------------
Strips personally identifiable information from situation reports
and public-facing outputs. Uses regex patterns for speed.
"""

import re

# Patterns to detect and redact
_PATTERNS = [
    (re.compile(r'\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b'), "[PHONE REDACTED]"),
    (re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'), "[EMAIL REDACTED]"),
    (re.compile(r'\b\d{3}-\d{2}-\d{4}\b'), "[SSN REDACTED]"),
    (re.compile(r'\bTC\s?\d{11}\b'), "[TC-ID REDACTED]"),          # Turkish national ID
    (re.compile(r'\b(?:Name|Caller|Victim|Patient):\s*[A-Z][a-z]+\s+[A-Z][a-z]+', re.I), "[NAME REDACTED]"),
    (re.compile(r'\b\d{1,5}\s+[A-Z][a-z]+\s+(?:Street|St|Avenue|Ave|Road|Rd|Blvd)\b', re.I), "[ADDRESS REDACTED]"),
]


def redact(text: str) -> str:
    """Apply all PII redaction patterns to a string."""
    if not text:
        return text
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def redact_dict(data: dict) -> dict:
    """Recursively redact PII from a dict (for JSON payloads)."""
    result = {}
    for key, value in data.items():
        if isinstance(value, str):
            result[key] = redact(value)
        elif isinstance(value, dict):
            result[key] = redact_dict(value)
        elif isinstance(value, list):
            result[key] = [
                redact(v) if isinstance(v, str)
                else redact_dict(v) if isinstance(v, dict)
                else v
                for v in value
            ]
        else:
            result[key] = value
    return result
