"""
Subscription Cleanup — detect newsletter/promotional subscriptions from Gmail METADATA HEADERS
(read-only) and support RFC 8058 one-click unsubscribe.

Hard rules:
  * Detection inspects only required headers (From, List-Unsubscribe, List-Unsubscribe-Post,
    DKIM-Signature, Authentication-Results). No bodies are read during scan.
  * Execution (execute_one_click) is GUI-confirmed only and is NEVER imported by the MCP bridge.
  * One-click sends ONLY the standardized POST to an HTTPS List-Unsubscribe URI. No email-body
    links, no cookies, no redirects, no credentials, no Gmail send permission.
  * Telemetry records domain hash + category + action + outcome only — never raw addresses,
    full URLs, bodies, headers, or tokens.
"""
import re
from email.utils import parseaddr

HEADER_NAMES = ["From", "List-Unsubscribe", "List-Unsubscribe-Post",
                "DKIM-Signature", "Authentication-Results"]

CATEGORY_LABEL = {
    "one_click": "One-click eligible",
    "manual": "Manual unsubscribe available",
    "none": "No safe unsubscribe route",
    "uncertain": "Uncertain / do not act",
}


def domain_of(from_header: str) -> str:
    addr = parseaddr(from_header or "")[1].lower()
    return addr.split("@")[-1] if "@" in addr else addr


def redact_domain(domain: str) -> str:
    """e.g. 'sportoutlet.as' -> 's*********t.as' (brand obscured, TLD kept)."""
    if not domain:
        return "***"
    parts = domain.split(".")
    head = parts[0]
    if len(head) <= 2:
        rhead = (head[0] + "*") if head else "*"
    else:
        rhead = head[0] + "*" * (len(head) - 2) + head[-1]
    return ".".join([rhead] + parts[1:])


def parse_list_unsubscribe(header: str) -> dict:
    """Return {'https': url|None, 'mailto': addr|None}. Only HTTPS qualifies for one-click."""
    https = mailto = None
    for m in re.findall(r"<([^>]+)>", header or ""):
        u = m.strip()
        if u.lower().startswith("https://") and not https:
            https = u
        elif u.lower().startswith("mailto:") and not mailto:
            mailto = u
    return {"https": https, "mailto": mailto}


def is_one_click(post_header: str) -> bool:
    return bool(post_header) and "list-unsubscribe=one-click" in post_header.lower()


def auth_acceptable(auth_results: str, dkim_sig: str) -> bool:
    """Acceptable iff Authentication-Results shows dkim=pass or dmarc=pass. Absent auth = not OK."""
    ar = (auth_results or "").lower()
    return ("dkim=pass" in ar) or ("dmarc=pass" in ar)


def categorize(headers: dict, is_promo: bool):
    """Return (category, parsed, auth_ok)."""
    parsed = parse_list_unsubscribe(headers.get("List-Unsubscribe", ""))
    auth = auth_acceptable(headers.get("Authentication-Results", ""), headers.get("DKIM-Signature", ""))
    if not is_promo or not auth:
        return "uncertain", parsed, auth
    if parsed["https"] and is_one_click(headers.get("List-Unsubscribe-Post", "")):
        return "one_click", parsed, auth
    if parsed["https"] or parsed["mailto"]:
        return "manual", parsed, auth
    return "none", parsed, auth


def scan_subscriptions(limit: int = 40) -> list[dict]:
    """READ-ONLY. Group subscription mail by sender domain and categorize each.
    Returns [{domain, count, category, https, mailto, sample_message_id}] (raw values kept in
    memory only for the GUI; never logged)."""
    from . import gmail
    ids = gmail.list_ids("category:promotions OR category:updates", max_results=limit)
    by_domain: dict[str, dict] = {}
    for mid in ids:
        try:
            h = gmail.get_headers(mid, HEADER_NAMES)
        except Exception:
            continue
        labels = set(h.get("label_ids", []))
        is_promo = bool({"CATEGORY_PROMOTIONS", "CATEGORY_UPDATES"} & labels)
        dom = domain_of(h.get("From", ""))
        if not dom:
            continue
        cat, parsed, _auth = categorize(h, is_promo)
        if dom not in by_domain:
            by_domain[dom] = {"domain": dom, "count": 0, "category": cat,
                              "https": parsed["https"], "mailto": parsed["mailto"],
                              "sample_message_id": mid}
        by_domain[dom]["count"] += 1
    return sorted(by_domain.values(), key=lambda g: (g["category"], -g["count"]))


def category_counts(groups: list[dict]) -> dict:
    out = {k: 0 for k in CATEGORY_LABEL}
    for g in groups:
        out[g["category"]] = out.get(g["category"], 0) + 1
    return out


def safe_to_execute(sample_message_id: str):
    """Final GUI-side gate before a one-click POST: re-read the sample message, reject if the body
    is injection-flagged or authentication is no longer acceptable. Returns (ok, parsed_https)."""
    from . import gmail, injection
    try:
        m = gmail.read_message(sample_message_id)
        scan = injection.scan(m.get("body", ""))
        h = gmail.get_headers(sample_message_id, HEADER_NAMES)
    except Exception:
        return False, None
    if scan["suspicious"]:
        return False, None
    if not auth_acceptable(h.get("Authentication-Results", ""), h.get("DKIM-Signature", "")):
        return False, None
    return True, parse_list_unsubscribe(h.get("List-Unsubscribe", "")).get("https")


def execute_one_click(https_url: str) -> dict:
    """RFC 8058 one-click POST. GUI-CONFIRMED ONLY. No cookies, no redirects, no credentials."""
    import requests
    if not (https_url and https_url.lower().startswith("https://")):
        return {"outcome": "failed", "reason": "not-https"}
    try:
        r = requests.post(https_url, data="List-Unsubscribe=One-Click",
                          headers={"Content-Type": "application/x-www-form-urlencoded"},
                          allow_redirects=False, timeout=20)
        return {"outcome": "unsubscribed" if r.status_code in (200, 202) else "failed",
                "status": r.status_code}
    except Exception:
        return {"outcome": "failed"}
