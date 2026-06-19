"""
Local SQLite store shared between the MCP bridge (writes plans/drafts/queued requests)
and the desktop GUI (reads them, and is the ONLY actor that executes Trash/Send).

This file IS the IPC channel between the two processes — no port, no server.
Stored in %APPDATA%\\BedVibeMailBridge\\bridge.db (gitignored).
"""
import json
import sqlite3
import time
from contextlib import contextmanager

from .config import db_path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS plans (
  id TEXT PRIMARY KEY, created_at REAL, status TEXT DEFAULT 'proposed', summary TEXT
);
CREATE TABLE IF NOT EXISTS plan_items (
  plan_id TEXT, message_id TEXT, thread_id TEXT, category TEXT, reason TEXT,
  subject TEXT, sender TEXT, date TEXT, protected INTEGER DEFAULT 0,
  protected_reasons TEXT, hard_block INTEGER DEFAULT 0, selected INTEGER DEFAULT 0,
  policy_selectable INTEGER DEFAULT 0, select_reason TEXT
);
CREATE TABLE IF NOT EXISTS drafts (
  id TEXT PRIMARY KEY, created_at REAL, status TEXT DEFAULT 'drafted',
  thread_id TEXT, to_addrs TEXT, cc TEXT, bcc TEXT, subject TEXT, body TEXT
);
CREATE TABLE IF NOT EXISTS pending_actions (
  id TEXT PRIMARY KEY, created_at REAL, kind TEXT, ref_id TEXT,
  status TEXT DEFAULT 'pending', payload TEXT
);
CREATE TABLE IF NOT EXISTS review_later (
  message_id TEXT PRIMARY KEY, thread_id TEXT, subject TEXT, sender TEXT,
  reason TEXT, added_at REAL
);
CREATE TABLE IF NOT EXISTS telemetry (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, provider TEXT, tool TEXT,
  safety_decision TEXT, approved INTEGER, sender_domain_hash TEXT,
  injection_flag INTEGER DEFAULT 0, injection_category TEXT, note TEXT
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


@contextmanager
def _conn():
    c = sqlite3.connect(str(db_path()), timeout=30)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init_db():
    with _conn() as c:
        c.executescript(_SCHEMA)
        # migrate older DBs that pre-date the cleanup-policy columns
        cols = [r[1] for r in c.execute("PRAGMA table_info(plan_items)")]
        if "policy_selectable" not in cols:
            c.execute("ALTER TABLE plan_items ADD COLUMN policy_selectable INTEGER DEFAULT 0")
        if "select_reason" not in cols:
            c.execute("ALTER TABLE plan_items ADD COLUMN select_reason TEXT")


def _id(prefix):
    return f"{prefix}_{int(time.time()*1000)}_{int.from_bytes(__import__('os').urandom(3),'big')}"


# ---- plans ----
def add_plan(summary: str, items: list[dict]) -> str:
    pid = _id("plan")
    with _conn() as c:
        c.execute("INSERT INTO plans(id, created_at, status, summary) VALUES (?,?,?,?)",
                  (pid, time.time(), "proposed", summary))
        for it in items:
            c.execute(
                "INSERT INTO plan_items(plan_id,message_id,thread_id,category,reason,subject,sender,date,"
                "protected,protected_reasons,hard_block,selected,policy_selectable,select_reason) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (pid, it.get("message_id"), it.get("thread_id"), it.get("category"), it.get("reason"),
                 it.get("subject"), it.get("sender"), it.get("date"),
                 1 if it.get("protected") else 0, json.dumps(it.get("protected_reasons", [])),
                 1 if it.get("hard_block") else 0, 1 if it.get("selected") else 0,
                 1 if it.get("policy_selectable") else 0, it.get("select_reason", "")))
    return pid


def get_plan(plan_id: str) -> dict | None:
    with _conn() as c:
        p = c.execute("SELECT * FROM plans WHERE id=?", (plan_id,)).fetchone()
        if not p:
            return None
        items = [dict(r) for r in c.execute("SELECT rowid,* FROM plan_items WHERE plan_id=?", (plan_id,))]
        return {"plan": dict(p), "items": items}


def latest_plan_id() -> str | None:
    with _conn() as c:
        r = c.execute("SELECT id FROM plans ORDER BY created_at DESC LIMIT 1").fetchone()
        return r["id"] if r else None


def set_item_selected(rowid: int, selected: bool):
    with _conn() as c:
        c.execute("UPDATE plan_items SET selected=? WHERE rowid=?", (1 if selected else 0, rowid))


def set_plan_status(plan_id: str, status: str):
    with _conn() as c:
        c.execute("UPDATE plans SET status=? WHERE id=?", (status, plan_id))


# ---- drafts ----
def add_draft(d: dict) -> str:
    did = _id("draft")
    with _conn() as c:
        c.execute("INSERT INTO drafts(id,created_at,status,thread_id,to_addrs,cc,bcc,subject,body) "
                  "VALUES (?,?,?,?,?,?,?,?,?)",
                  (did, time.time(), "drafted", d.get("thread_id"), d.get("to_addrs"),
                   d.get("cc"), d.get("bcc"), d.get("subject"), d.get("body")))
    return did


def get_draft(draft_id: str) -> dict | None:
    with _conn() as c:
        r = c.execute("SELECT * FROM drafts WHERE id=?", (draft_id,)).fetchone()
        return dict(r) if r else None


def list_drafts(status: str | None = None) -> list[dict]:
    with _conn() as c:
        if status:
            return [dict(r) for r in c.execute(
                "SELECT * FROM drafts WHERE status=? ORDER BY created_at DESC", (status,))]
        return [dict(r) for r in c.execute("SELECT * FROM drafts ORDER BY created_at DESC")]


def set_draft_status(draft_id: str, status: str):
    with _conn() as c:
        c.execute("UPDATE drafts SET status=? WHERE id=?", (status, draft_id))


# ---- pending actions (queued by MCP, executed only by GUI) ----
def queue_action(kind: str, ref_id: str, payload: dict) -> str:
    aid = _id("act")
    with _conn() as c:
        c.execute("INSERT INTO pending_actions(id,created_at,kind,ref_id,status,payload) VALUES (?,?,?,?,?,?)",
                  (aid, time.time(), kind, ref_id, "pending", json.dumps(payload)))
    return aid


def list_pending() -> list[dict]:
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM pending_actions WHERE status='pending' ORDER BY created_at")]


def set_action_status(action_id: str, status: str):
    with _conn() as c:
        c.execute("UPDATE pending_actions SET status=? WHERE id=?", (status, action_id))


# ---- review-later queue (uncertain) ----
def add_review_later(items: list[dict]):
    with _conn() as c:
        for it in items:
            c.execute("INSERT OR REPLACE INTO review_later(message_id,thread_id,subject,sender,reason,added_at) "
                      "VALUES (?,?,?,?,?,?)",
                      (it.get("message_id"), it.get("thread_id"), it.get("subject"),
                       it.get("sender"), it.get("reason"), time.time()))


def list_review_later() -> list[dict]:
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM review_later ORDER BY added_at DESC")]


# ---- telemetry (privacy-preserving; written only via core/telemetry.py) ----
def add_telemetry(provider, tool, safety_decision, approved, sender_domain_hash,
                  injection_flag, injection_category, note):
    with _conn() as c:
        c.execute("INSERT INTO telemetry(ts,provider,tool,safety_decision,approved,"
                  "sender_domain_hash,injection_flag,injection_category,note) VALUES (?,?,?,?,?,?,?,?,?)",
                  (time.time(), provider, tool, safety_decision, approved, sender_domain_hash,
                   1 if injection_flag else 0, injection_category, note))


def list_telemetry(limit: int = 200) -> list[dict]:
    with _conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM telemetry ORDER BY ts DESC LIMIT ?", (limit,))]


def list_security_events(limit: int = 200) -> list[dict]:
    with _conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM telemetry WHERE injection_flag=1 OR safety_decision LIKE '%block%' "
            "OR safety_decision LIKE '%queue%' ORDER BY ts DESC LIMIT ?", (limit,))]


# ---- meta ----
def set_meta(key: str, value: str):
    with _conn() as c:
        c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES (?,?)", (key, value))


def get_meta(key: str, default=None):
    with _conn() as c:
        r = c.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default
