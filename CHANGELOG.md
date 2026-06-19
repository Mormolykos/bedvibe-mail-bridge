# Changelog

All notable changes to BedVibe Mail Bridge are documented here.
Format loosely follows [Keep a Changelog](https://keepachangelog.com/). Dates are absolute.

## [0.1.0] — 2026-06-19 — Developer preview (Gmail)

First public developer preview / portfolio release. **Local, Gmail-only, read-first.**

### Added
- **Local desktop app** (PySide6, 9 screens) + a **local stdio MCP bridge** for Claude Code / Codex.
- **Gmail OAuth** desktop flow: public client + **PKCE (S256)**, temporary `127.0.0.1` loopback,
  threaded so the UI never freezes, with safe (redacted) diagnostics.
- **DPAPI** encryption for the refresh token and the desktop client secret (both in `%APPDATA%`,
  never in source).
- **Read workflow**: list recent, Gmail-query search, read message, list threads.
- **Cleanup workflow**: AI creates a *plan only*; GUI shows it; human confirms **Move to Trash**
  (reversible). Never-trash rules for starred/important/unread/manually-labelled/recent/uncertain.
  Optional policy: *include unread promotions & newsletters older than 90 days* (default OFF).
- **Reply workflow**: AI drafts; GUI shows recipient/subject/body + external-recipient warning;
  human presses **Send**.
- **Subscription Cleanup**: header-based detection (`List-Unsubscribe` / `-Post` / auth), four
  categories, and **RFC 8058 one-click** unsubscribe — GUI-confirmed, no body links/cookies/redirects.
- **Provider-adapter platform**: Gmail active; Zoho / Outlook / Yahoo / Drive registered as planned.
- **Security**: read-only-MCP / GUI-gated-execute import wall; advisory **prompt-injection detector**;
  **Security Events** screen; privacy-preserving **telemetry** (domain hashes only).
- **AI-client wiring** with config preview + backup. Self-test. Docs.

### Not included (by design)
- No installer, no auto-update, no code signing (run from source).
- No bundled production secret — a clone cannot connect Gmail without its own OAuth client.
- No Trash/Send/unsubscribe from the AI side — those are GUI-human actions only.
- Permanent delete is implemented nowhere.

### Known limitations
- Gmail only. Restricted-scope Google verification (CASA) is required before public distribution.
- GUI network calls are synchronous (can briefly pause on large mailboxes).
- Single Google account.
