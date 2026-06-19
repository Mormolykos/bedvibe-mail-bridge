"""
Hard safety rules for cleanup. These are enforced regardless of what an AI classifier
says — defense in depth. The AI proposes; these rules constrain; the human confirms.
"""
import time

CATEGORIES = [
    "promotions",
    "newsletters",
    "automated_notifications",
    "spam_like",
    "receipts_orders",
    "personal_or_work",
    "uncertain",  # never auto-touch; routed to Review Later
]

RECENT_DAYS = 14  # messages newer than this are protected-by-default
PROMO_AGE_DAYS = 90  # the "include unread promos" option only applies to items older than this

# High-signal transactional/security/account terms. If any appears in subject/sender, the item is
# NEVER eligible for the unread-promo option — even if Gmail labelled it Promotions. Belt + braces.
RISKY_TERMS = {
    "invoice", "receipt", "payslip", "payroll", "statement", "refund",
    "password", "verification code", "one-time", "otp", "2fa", "security alert",
    "account recovery", "recover your", "reset your password", "unauthorized",
    "your order", "order confirmation", "payment confirmation", "payment received",
    "contract", "bank statement", "wire transfer",
}

# Gmail system labels that protect a message from default selection.
_PROTECT_LABELS = {"STARRED", "IMPORTANT", "UNREAD"}
# Gmail's own system labels (anything else applied by the user is a "manual label")
_SYSTEM_LABELS = {
    "INBOX", "SENT", "DRAFT", "SPAM", "TRASH", "UNREAD", "STARRED", "IMPORTANT",
    "CHAT", "CATEGORY_PERSONAL", "CATEGORY_SOCIAL", "CATEGORY_PROMOTIONS",
    "CATEGORY_UPDATES", "CATEGORY_FORUMS",
}


def has_manual_label(label_ids: list[str]) -> bool:
    return any(lid not in _SYSTEM_LABELS for lid in (label_ids or []))


def is_recent(internal_date_ms) -> bool:
    try:
        return (time.time() * 1000 - float(internal_date_ms)) < RECENT_DAYS * 86400 * 1000
    except Exception:
        return False


def _age_days(internal_date_ms) -> int:
    try:
        return int((time.time() * 1000 - float(internal_date_ms)) / 86400000)
    except Exception:
        return 0


def _older_than(internal_date_ms, days: int) -> bool:
    return _age_days(internal_date_ms) > days


def _singular(category: str) -> str:
    return {"promotions": "promotion", "newsletters": "newsletter"}.get(category, category)


def eligible_unread_promo(category, label_ids, internal_date_ms,
                          has_attachments=False, subject="", sender="") -> bool:
    """True iff this item MAY be pre-selected under the 'include unread promotions and
    newsletters older than 90 days' option. EVERY condition must hold."""
    labset = set(label_ids or [])
    if category not in {"promotions", "newsletters"}:
        return False
    # Gmail's own category must agree (confidence); never touch Personal.
    if category == "promotions" and "CATEGORY_PROMOTIONS" not in labset:
        return False
    if category == "newsletters" and not ({"CATEGORY_PROMOTIONS", "CATEGORY_UPDATES"} & labset):
        return False
    if "CATEGORY_PERSONAL" in labset:
        return False
    if {"STARRED", "IMPORTANT"} & labset:
        return False
    if has_manual_label(label_ids):
        return False
    if {"SENT", "DRAFT", "TRASH", "SPAM"} & labset:
        return False
    if has_attachments:
        return False
    if not _older_than(internal_date_ms, PROMO_AGE_DAYS):
        return False
    text = (str(subject) + " " + str(sender)).lower()
    if any(term in text for term in RISKY_TERMS):
        return False
    return True


def assess(category, label_ids, internal_date_ms, has_attachments=False, subject="", sender="") -> dict:
    """Protection + selection assessment for one message.
    - hard_block        : never trashable (uncertain) -> Review-Later.
    - protected         : not selected by DEFAULT (option OFF); user may include it.
    - selected          : DEFAULT pre-selection (option OFF) — read clutter only.
    - policy_selectable : would be pre-selected under the unread-promo option (ON).
    - select_reason     : human-readable reason when selected or policy_selectable.
    """
    label_ids = label_ids or []
    labset = set(label_ids)
    reasons = []
    hard_block = (category == "uncertain")
    for lab in _PROTECT_LABELS:
        if lab in labset:
            reasons.append(lab.lower())
    if has_manual_label(label_ids):
        reasons.append("manual_label")
    if is_recent(internal_date_ms):
        reasons.append(f"recent(<{RECENT_DAYS}d)")
    protected = bool(reasons) or hard_block

    safe_cats = {"promotions", "newsletters", "automated_notifications", "spam_like"}
    selected = (not protected) and (not hard_block) and (category in safe_cats)

    policy_selectable = (not selected) and (not hard_block) and eligible_unread_promo(
        category, label_ids, internal_date_ms, has_attachments, subject, sender)

    select_reason = ""
    if selected:
        select_reason = f"{_singular(category)}, read, no star/important/manual label"
    elif policy_selectable:
        select_reason = (f"Unread {_singular(category)}, ~{_age_days(internal_date_ms)} days old, "
                         f"no star/important/manual label")

    return {
        "hard_block": hard_block,
        "protected": protected,
        "protected_reasons": reasons,
        "selected": selected,
        "policy_selectable": policy_selectable,
        "select_reason": select_reason,
    }


def enforce_trashable(item: dict) -> tuple[bool, str]:
    """Final gate before the GUI trashes an item. Returns (allowed, reason_if_blocked).
    Hard-blocks uncertain items even if somehow selected."""
    if item.get("hard_block") or item.get("category") == "uncertain":
        return False, "uncertain — routed to Review Later, never trashed"
    return True, ""
