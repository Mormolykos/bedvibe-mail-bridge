"""
Local, privacy-preserving telemetry. Single writer for the telemetry table.

HARD RULES (enforced by this module being the only writer):
  * NEVER store tokens, full/partial email bodies, attachments, or raw recipient/sender
    addresses.
  * Sender identity is reduced to a salted-free SHA-256 hash of the DOMAIN ONLY, truncated.
  * Stored fields: timestamp, provider, tool, safety decision, approved/rejected,
    sender_domain_hash, injection flag + category, and a short safe note (counts only).
Everything stays on this PC in bridge.db.
"""
import hashlib

from . import db


def hash_domain(email_or_domain: str | None) -> str | None:
    if not email_or_domain:
        return None
    dom = email_or_domain.split("@")[-1].strip().lower().strip(">")
    if not dom:
        return None
    return "d:" + hashlib.sha256(dom.encode("utf-8")).hexdigest()[:16]


def log(provider: str, tool: str, safety_decision: str, *, approved: bool | None = None,
        sender: str | None = None, injection: dict | None = None, note: str | None = None):
    """Record one event. `note` MUST be counts/labels only — never body/recipient text."""
    inj_flag = bool(injection and injection.get("suspicious"))
    inj_cat = injection.get("category") if injection else None
    appr = None if approved is None else (1 if approved else 0)
    try:
        db.add_telemetry(provider, tool, safety_decision, appr, hash_domain(sender),
                         inj_flag, inj_cat, note)
    except Exception:
        pass  # telemetry must never break the workflow


def recent(limit: int = 200) -> list[dict]:
    return db.list_telemetry(limit)


def security_events(limit: int = 200) -> list[dict]:
    return db.list_security_events(limit)
