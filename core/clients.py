"""
Writers that connect the local MCP bridge to AI clients (Claude Code, Codex).

Every writer is two-phase: preview() returns the exact change + whether a backup is
needed; write() backs up the existing file first, then merges our entry without
touching other servers. The GUI shows the preview and asks permission before write().
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

from .config import project_root

SERVER_NAME = "bedvibe-mail-bridge"


def mcp_command() -> tuple[str, list[str]]:
    """Command + args that launch the stdio MCP bridge (source-run form)."""
    return sys.executable, [str(project_root() / "run_mcp.py")]


def _backup(path: Path) -> str | None:
    if path.exists():
        bak = path.with_suffix(path.suffix + f".bak.{int(time.time())}")
        shutil.copy2(path, bak)
        return str(bak)
    return None


# ---------------- Claude Code (.mcp.json) ----------------
def claude_config_path(target_dir: str) -> Path:
    return Path(target_dir) / ".mcp.json"


def claude_preview(target_dir: str) -> dict:
    cmd, args = mcp_command()
    entry = {"type": "stdio", "command": cmd, "args": args}
    path = claude_config_path(target_dir)
    existing = {}
    unparseable = False
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            existing, unparseable = {}, True
    merged = dict(existing)
    merged.setdefault("mcpServers", {})
    if not isinstance(merged.get("mcpServers"), dict):
        merged["mcpServers"] = {}
    merged["mcpServers"] = dict(merged["mcpServers"])
    merged["mcpServers"][SERVER_NAME] = entry
    return {
        "path": str(path),
        "exists": path.exists(),
        "unparseable_existing": unparseable,
        "after": json.dumps(merged, indent=2),
        "entry": json.dumps({SERVER_NAME: entry}, indent=2),
    }


def claude_write(target_dir: str) -> dict:
    path = claude_config_path(target_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    bak = _backup(path)
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    if not isinstance(data.get("mcpServers"), dict):
        data["mcpServers"] = {}
    cmd, args = mcp_command()
    data["mcpServers"][SERVER_NAME] = {"type": "stdio", "command": cmd, "args": args}
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return {"path": str(path), "backup": bak}


# ---------------- Codex (~/.codex/config.toml) ----------------
def codex_config_path() -> Path:
    return Path(os.path.expanduser("~")) / ".codex" / "config.toml"


def _codex_block() -> str:
    cmd, args = mcp_command()
    args_toml = ", ".join(json.dumps(a) for a in args)
    return (f'[mcp_servers.{SERVER_NAME}]\n'
            f'command = {json.dumps(cmd)}\n'
            f'args = [{args_toml}]\n')


def codex_preview() -> dict:
    path = codex_config_path()
    block = _codex_block()
    present = False
    if path.exists():
        try:
            present = f"[mcp_servers.{SERVER_NAME}]" in path.read_text(encoding="utf-8")
        except Exception:
            present = False
    return {"path": str(path), "exists": path.exists(), "already_present": present, "block": block}


def codex_write() -> dict:
    path = codex_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    bak = _backup(path)
    block = _codex_block()
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if f"[mcp_servers.{SERVER_NAME}]" not in text:
        if text and not text.endswith("\n"):
            text += "\n"
        text += "\n" + block
        path.write_text(text, encoding="utf-8")
    return {"path": str(path), "backup": bak}
