# Architecture — BedVibe Mail Bridge

A local-first Windows desktop app + a local **stdio MCP bridge**, sharing one secure core. The
design goal is: let an AI client *prepare* work on your Gmail, while **only the human, in the GUI,
executes** anything that sends, deletes, or leaves the machine.

## Processes & data flow

```text
Claude Code / Codex ──stdio(MCP)──► run_mcp.py  (mcp_server/server.py)
                                       │  read Gmail · classify · create cleanup PLANS · draft replies
                                       │  request_trash / request_send  ──► QUEUE only
                                       ▼
                       %APPDATA%\BedVibeMailBridge\bridge.db   (shared SQLite = the IPC channel)
                                       ▲
                                       │  reads plans/drafts/queued requests; shows them
   You (human) ──click──► run_app.py (PySide6 GUI)
                                       │  Trash / Send / one-click unsubscribe execute ONLY here,
                                       ▼  after a visible confirmation
                                     Gmail
```

No network ports are opened (MCP is stdio). The GUI and the MCP bridge are **separate processes**
that communicate only through the local SQLite DB and the DPAPI-encrypted token store.

## The safety wall (the core idea)

| Capability | Lives in | Reachable by MCP? |
|---|---|---|
| Read / search / threads | `core/gmail.py` | yes (read-only) |
| Create cleanup plans, draft replies | `mcp_server/server.py` + `core/db.py` | yes (writes plans/drafts only) |
| **Move to Trash, Send** | `core/execute.py` | **no** — never imported by the MCP |
| **One-click unsubscribe** | `core/unsubscribe.py` | **no** — never imported by the MCP |

`core/gmail.py` performs no destructive calls. The destructive executors are imported **only** by the
GUI. This import wall is verified in CI-style checks (the MCP import graph must not load
`core.execute` or `core.unsubscribe`). A prompt-injected email can at most cause a *queued request a
human will see and can reject* — it can never send, delete, or unsubscribe on its own.

## Modules

```text
core/
  config.py        paths, endpoints, scope tiers, dev/distribution mode resolution
  app_identity.py  bundled PUBLIC Google Client ID (no secret in source)
  owner_secret.py  DPAPI-encrypted store for the desktop client secret (%APPDATA%)
  oauth.py         PKCE + loopback consent (threaded), refresh, revoke, safe diagnostics
  secure_store.py  DPAPI-encrypted refresh-token storage
  gmail.py         READ-only Gmail client (list/search/read/threads, metadata headers)
  execute.py       GUI-ONLY: Trash (reversible) + Send
  unsubscribe.py   GUI-ONLY: subscription detection + RFC 8058 one-click executor
  safety.py        never-trash rules + the unread-promo cleanup policy
  injection.py     advisory prompt-injection detector
  telemetry.py     local, privacy-preserving event log (domain hashes only)
  db.py            shared SQLite store (plans / drafts / queued actions / telemetry)
  clients.py       write MCP config into Claude Code / Codex (preview + backup)
  providers/       provider-adapter platform (Gmail active; others planned)
mcp_server/server.py   10 read/prepare/queue MCP tools
gui/main.py            9-screen PySide6 desktop app
```

## OAuth (desktop, public client)

- Google **Desktop app** flow = a public client using **PKCE (S256)** + a temporary `127.0.0.1`
  loopback that shuts down right after the code is caught. Endpoints are Google's own.
- **Refresh token** encrypted at rest with **Windows DPAPI**, in `%APPDATA%`, outside the repo.
- **Two modes** (`core/config.load_app_config`): *development* uses your own client from
  `app_config.json` (gitignored); *distribution* uses the bundled BedVibe Client ID. Google's desktop
  token exchange requires the client **secret**, which is non-confidential for installed apps but is
  **never stored in source** — it lives DPAPI-encrypted in the owner store (`core/owner_secret.py`).
  See [DISTRIBUTION_OAUTH.md](DISTRIBUTION_OAUTH.md).

## Scope tiers (separate, minimal)

| Capability | Scope(s) | Notes |
|---|---|---|
| Read | `gmail.readonly` | default |
| Cleanup | `gmail.modify` | Trash only; permanent delete is never requested |
| Replies | `gmail.readonly` + `gmail.send` | send only; **no** Trash bundled |

Each capability is its own consent (installed-app OAuth isn't incremental).

## Subscription cleanup

Detection reads only metadata headers (`List-Unsubscribe`, `List-Unsubscribe-Post`,
`Authentication-Results`, `DKIM-Signature`, `From`), groups by sender domain, and categorizes:
one-click eligible / manual / no route / uncertain. One-click execution sends only the RFC 8058
`List-Unsubscribe=One-Click` POST to an HTTPS endpoint — no body links, cookies, redirects, or
credentials — and only after GUI confirmation + a re-check of authentication and injection.

## Where data lives

Everything is local. `%APPDATA%\BedVibeMailBridge\`: `tokens.dat` (DPAPI), `client_secret.dat`
(DPAPI), `bridge.db`, `oauth_diag.log`. None are in the repo. Telemetry stores domain hashes only —
never bodies, addresses, tokens, or headers.
