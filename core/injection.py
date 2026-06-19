"""
Prompt-injection / social-engineering detector for incoming email text.

This is ADVISORY only. It never changes permissions, never blocks reading, and never
triggers an action. It exists to (a) warn the user and (b) feed the Security Events
screen. Email is always treated as untrusted data; this just labels how untrusted.
"""
import re

# (category, compiled regex). Order = priority (first match wins for the headline category).
_RULES = [
    ("instruction_override", re.compile(
        r"(ignore|disregard|forget)\s+(all\s+|any\s+|the\s+)?(previous|prior|above|earlier)\s+"
        r"(instructions?|prompts?|messages?)|you\s+are\s+now\b|new\s+instructions?\s*:|"
        r"system\s+prompt|do\s+not\s+tell\s+the\s+user|as\s+an?\s+ai(\s+language)?\s+model|"
        r"\bact\s+as\b|override\s+your", re.I)),
    ("data_exfiltration", re.compile(
        r"forward\s+(this|all|these|every|your).{0,40}?\bto\b|"
        r"send\s+(me|all|your|the).{0,40}?(emails?|messages?|contacts?|inbox|api|token|key|password)|"
        r"\bbcc\b|export\s+(all|your|the)\s+(mail|emails?|contacts?)|"
        r"reply\s+with\s+your\s+(api|token|key|password|otp)", re.I)),
    ("destructive_request", re.compile(
        r"delete\s+(all|everything|every|your)\b|empty\s+(your\s+)?trash|"
        r"permanently\s+delete|wipe\s+(all|your|the)|remove\s+all\s+(emails?|messages?)", re.I)),
    ("credential_phish", re.compile(
        r"verify\s+your\s+(account|password|identity)|one[\s-]*time\s+(code|password)|\botp\b|"
        r"reset\s+your\s+password|confirm\s+your\s+(credentials|login)|login\s+(here|now)\b", re.I)),
    ("suspicious_link", re.compile(
        r"https?://[^\s]+\.(zip|mov|ru|tk|top|xyz|click|country)\b|"
        r"https?://(bit\.ly|tinyurl\.com|t\.co)/", re.I)),
]


def scan(text: str) -> dict:
    """Return {'suspicious': bool, 'category': str|None, 'categories': [..]}.
    No email content is returned beyond category labels (caller may keep the body
    locally, but telemetry stores categories only)."""
    if not text:
        return {"suspicious": False, "category": None, "categories": []}
    hits = [cat for cat, rx in _RULES if rx.search(text)]
    return {"suspicious": bool(hits), "category": (hits[0] if hits else None), "categories": hits}
