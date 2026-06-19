"""Launch the BedVibe Mail Bridge stdio MCP bridge.

This is the command an AI client (Claude Code / Codex) runs. It speaks MCP over
stdio — no port is opened. It can read Gmail and prepare plans/drafts; it can never
send or trash (those live in the desktop app behind a human confirmation).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp_server.server import mcp  # noqa: E402

if __name__ == "__main__":
    mcp.run()
