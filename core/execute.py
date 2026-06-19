"""
Destructive executors: Move-to-Trash and Send.

CRITICAL: This module is imported ONLY by the desktop GUI, and only runs after a
human clicks the visible final confirmation. The MCP bridge (mcp_server/server.py)
NEVER imports this file, so no MCP tool call can reach send/trash. Email content can
never trigger these paths — they are GUI-button-gated only.

V0.1 implements Move-to-Trash (reversible). It deliberately does NOT implement the
Gmail permanent-delete endpoint anywhere.
"""
import base64
from email.mime.text import MIMEText

from .config import GMAIL_API, SCOPE_MODIFY, SCOPE_SEND
from . import oauth, safety


def _require_scope(scope: str, capability: str):
    if scope not in oauth.granted_scopes():
        raise RuntimeError(
            f"Gmail is not connected with the '{capability}' capability yet. "
            f"Use the app's consent step to grant it, then retry."
        )


def trash_messages(items: list[dict]) -> dict:
    """items: plan_item dicts (must carry message_id, category, hard_block).
    Re-checks safety; refuses uncertain/hard-blocked items even if selected."""
    import requests
    _require_scope(SCOPE_MODIFY, "cleanup / move-to-trash")
    tok = oauth.get_access_token()
    result = {"trashed": [], "blocked": [], "failed": []}
    for it in items:
        allowed, reason = safety.enforce_trashable(it)
        if not allowed:
            result["blocked"].append({"message_id": it.get("message_id"), "reason": reason})
            continue
        mid = it.get("message_id")
        r = requests.post(f"{GMAIL_API}/users/me/messages/{mid}/trash",
                          headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        if r.ok:
            result["trashed"].append(mid)
        else:
            result["failed"].append({"message_id": mid, "status": r.status_code})
    return result


def send_email(to_addrs: str, subject: str, body: str, cc: str = "", bcc: str = "",
               thread_id: str | None = None) -> dict:
    """Send a message. GUI-confirmed only."""
    import requests
    _require_scope(SCOPE_SEND, "send")
    tok = oauth.get_access_token()
    msg = MIMEText(body, "plain", "utf-8")
    msg["To"] = to_addrs
    msg["Subject"] = subject
    if cc:
        msg["Cc"] = cc
    if bcc:
        msg["Bcc"] = bcc
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
    payload = {"raw": raw}
    if thread_id:
        payload["threadId"] = thread_id
    r = requests.post(f"{GMAIL_API}/users/me/messages/send", json=payload,
                      headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    if not r.ok:
        raise RuntimeError(f"Send failed (HTTP {r.status_code}).")
    return r.json()
