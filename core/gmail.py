"""
Gmail REST read client. Used by BOTH the MCP bridge and the GUI.

This module is READ-ONLY by construction: it never calls trash, delete, modify, or
send. Destructive actions live exclusively in core/execute.py, which the MCP server
does not import. (Defense in depth for the prompt-injection threat model.)
"""
import base64
from email.utils import parseaddr

from .config import GMAIL_API
from . import oauth


def _get(path: str, params: dict | None = None) -> dict:
    import requests
    tok = oauth.get_access_token()
    r = requests.get(f"{GMAIL_API}{path}", params=params or {},
                     headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    if not r.ok:
        raise RuntimeError(f"Gmail API error {r.status_code} on GET {path}")
    return r.json()


def get_profile() -> dict:
    return _get("/users/me/profile")


def _header(headers: list[dict], name: str) -> str:
    for h in headers or []:
        if h.get("name", "").lower() == name.lower():
            return h.get("value", "")
    return ""


def _decode_b64url(data: str) -> str:
    if not data:
        return ""
    pad = "=" * (-len(data) % 4)
    try:
        return base64.urlsafe_b64decode(data + pad).decode("utf-8", "replace")
    except Exception:
        return ""


def _extract_plain(payload: dict) -> str:
    """Best-effort plain-text body from a Gmail payload tree."""
    if not payload:
        return ""
    mime = payload.get("mimeType", "")
    body = payload.get("body", {})
    if mime == "text/plain" and body.get("data"):
        return _decode_b64url(body["data"])
    for part in payload.get("parts", []) or []:
        txt = _extract_plain(part)
        if txt:
            return txt
    # fall back to HTML stripped
    if mime == "text/html" and body.get("data"):
        import re
        html = _decode_b64url(body["data"])
        return re.sub(r"<[^>]+>", " ", html)
    return ""


def _summarize(msg: dict, with_body: bool = False) -> dict:
    payload = msg.get("payload", {})
    headers = payload.get("headers", [])
    out = {
        "message_id": msg.get("id"),
        "thread_id": msg.get("threadId"),
        "subject": _header(headers, "Subject"),
        "from": _header(headers, "From"),
        "from_email": parseaddr(_header(headers, "From"))[1],
        "to": _header(headers, "To"),
        "date": _header(headers, "Date"),
        "label_ids": msg.get("labelIds", []),
        "internal_date_ms": msg.get("internalDate"),
        "snippet": msg.get("snippet", ""),
        "has_attachments": _has_attachments(payload),
    }
    if with_body:
        out["body"] = _extract_plain(payload)
        out["attachments"] = _attachment_meta(payload)
    return out


def _has_attachments(payload: dict) -> bool:
    for part in payload.get("parts", []) or []:
        if part.get("filename"):
            return True
        if _has_attachments(part):
            return True
    return False


def _attachment_meta(payload: dict) -> list[dict]:
    out = []

    def walk(p):
        if p.get("filename"):
            out.append({"filename": p["filename"], "mimeType": p.get("mimeType"),
                        "size": p.get("body", {}).get("size")})
        for c in p.get("parts", []) or []:
            walk(c)

    walk(payload)
    return out


def list_messages(q: str = "", label_ids: list[str] | None = None, max_results: int = 25) -> list[dict]:
    params = {"maxResults": max_results}
    if q:
        params["q"] = q
    if label_ids:
        params["labelIds"] = label_ids
    data = _get("/users/me/messages", params)
    out = []
    for stub in data.get("messages", [])[:max_results]:
        full = _get(f"/users/me/messages/{stub['id']}", {"format": "metadata",
                    "metadataHeaders": ["Subject", "From", "To", "Date"]})
        out.append(_summarize(full))
    return out


def list_recent(max_results: int = 25) -> list[dict]:
    return list_messages(label_ids=["INBOX"], max_results=max_results)


def search(q: str, max_results: int = 25) -> list[dict]:
    return list_messages(q=q, max_results=max_results)


def read_message(message_id: str) -> dict:
    full = _get(f"/users/me/messages/{message_id}", {"format": "full"})
    return _summarize(full, with_body=True)


def list_ids(q: str = "", label_ids: list[str] | None = None, max_results: int = 40) -> list[str]:
    """Just the message ids for a query (one API call). Read-only."""
    params = {"maxResults": max_results}
    if q:
        params["q"] = q
    if label_ids:
        params["labelIds"] = label_ids
    data = _get("/users/me/messages", params)
    return [m["id"] for m in data.get("messages", [])[:max_results]]


def get_headers(message_id: str, names: list[str]) -> dict:
    """Fetch ONLY the named metadata headers (+ labels/date) for one message. Read-only;
    no body is requested."""
    data = _get(f"/users/me/messages/{message_id}",
                {"format": "metadata", "metadataHeaders": names})
    payload = data.get("payload", {})
    hs = payload.get("headers", [])
    out = {n: _header(hs, n) for n in names}
    out["label_ids"] = data.get("labelIds", [])
    out["internal_date_ms"] = data.get("internalDate")
    return out


def list_threads(q: str = "", max_results: int = 25) -> list[dict]:
    params = {"maxResults": max_results}
    if q:
        params["q"] = q
    data = _get("/users/me/threads", params)
    out = []
    for t in data.get("threads", [])[:max_results]:
        out.append({"thread_id": t.get("id"), "snippet": t.get("snippet", "")})
    return out
