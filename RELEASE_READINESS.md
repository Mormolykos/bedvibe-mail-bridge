# Release Readiness — BedVibe Mail Bridge

**Version:** v0.1.0 — **local developer preview / portfolio release.**
**Scope:** Gmail only, read-first, run-from-source. Not a consumer installer.

---

## What this release IS
- A working, inspectable **local Windows** app + **MCP bridge** demonstrating a safe AI-email design.
- Honest about its boundaries: AI prepares, the human executes; nothing destructive is automatic.
- **Publishable safely**: the repo contains no production credential (see audit below).

## What this release is NOT
- ❌ **Not clone-and-connect.** The repo ships the *public* BedVibe Client ID but **not** the client
  secret (it lives DPAPI-encrypted on the maintainer's machine, gitignored). A random cloner therefore
  **cannot connect Gmail with the bundled identity.** To run it, you create your **own** free Google
  "Desktop app" OAuth client and use development mode (`app_config.json`). This is documented, not hidden.
- ❌ Not a packaged/installable consumer product. That is a **separate distribution build** (embed the
  secret at build time, PyInstaller, code-signing, Google verification) — out of scope for this repo.
- ❌ Not Google-verified. Restricted Gmail scopes (`gmail.readonly`, `gmail.modify`) require OAuth
  verification + an annual **CASA** security assessment before *public* distribution. Until then a
  Google project runs in Testing mode (≤100 listed test users).

## What works (verified)
- OAuth desktop flow (PKCE + loopback, threaded), DPAPI token + secret storage.
- Read / search / threads; cleanup plan + GUI-confirmed Trash; draft + GUI-confirmed Send.
- Subscription scan + RFC 8058 one-click (GUI-confirmed); injection detector; telemetry.
- Read-only-MCP / GUI-gated-execute **import wall** (checked).
- Self-test green; all modules compile.

## Privacy / security posture
- No secret, token, DPAPI file, Gmail DB, log, or real message content is committed (`.gitignore` +
  data lives in `%APPDATA%`). The only credential in source is the **public** desktop Client ID.
- Telemetry: domain hashes + categories + outcomes only.
- Public maintainer contact: **Panos Gkilis / BedVibe Studios <bedvibe@bedvibe.studio>**.
- Public screenshots: redacted (sender domains masked). The Gmail *connection* screenshot may show
  the connected-account address (a personal Gmail) — that is the signed-in account, **not** the
  public maintainer contact.

## Required work for a paid/consumer distribution (separate project)
1. OAuth verification + CASA for restricted scopes.
2. Secret provisioning at build time (not in source) + PyInstaller + Inno Setup + code signing.
3. GUI onboarding wizard, auto-update, licensing, multi-account.
4. Cross-provider connectors (Outlook/Yahoo/Zoho/Drive) — each its own OAuth app + verification.

## Recommendation
Ship as an **open, source-available developer preview / portfolio piece.** It demonstrates real,
secure engineering without exposing any production credential, and it sets accurate expectations.
