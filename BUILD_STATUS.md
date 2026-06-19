# BUILD STATUS — BedVibe Mail Bridge (Gmail V0.1)

Honest state of the project. Three buckets: **what works**, **what needs your Google Cloud
configuration**, **what is not yet retail-ready.**

_Last updated: 2026-06-19._

---

## ✅ What works (code complete, runs from source)

- **Architecture & safety model** — read-only MCP bridge + GUI-only executors, separated by an
  import wall (`core/execute.py` is never imported by the MCP server). Verified by inspection.
- **OAuth (PKCE + loopback)** — `core/oauth.py`: S256 PKCE, random-port loopback that shuts down
  after the code is caught, token exchange, refresh, and revoke. Endpoints/params match Google's
  current installed-app docs.
- **DPAPI token storage** — `core/secure_store.py`: refresh token encrypted with Windows DPAPI,
  written outside Git; plaintext fallback is labelled insecure.
- **Gmail read client** — list recent, search (Gmail query syntax), read full message (headers,
  body, attachment metadata), list threads.
- **Cleanup pipeline (plan-only via MCP)** — `create_cleanup_plan` enriches AI-classified items
  with hard safety rules (uncertain → Review-Later; starred/important/unread/labeled/recent →
  protected & unchecked) and stores a plan.
- **Two human gates in the GUI** — Cleanup Review (checkbox table + "Move selected to Trash" +
  confirm dialog) and Draft Review (recipient/subject/body + external-recipient warning + checked
  Send confirmation). Trash = `messages.trash` (reversible); permanent delete is **not** present.
- **8-screen PySide6 GUI** — Welcome, Connections, Inbox, Cleanup Review, Draft Review, Security
  Events, AI Client Connections, Privacy & Permissions.
- **Provider-adapter platform** — GUI/MCP route only through `providers.active()`; Gmail is the
  single active adapter; Zoho/Outlook/Yahoo/Drive are **Planned** cards (inactive, clearly labelled,
  refuse if called). Future connectors = new adapter, no GUI/MCP rewrite.
- **Advisory prompt-injection detector** — `core/injection.py` scans email bodies for
  instruction-override / exfiltration / destructive / phishing / suspicious-link patterns; flags are
  advisory and never change permissions.
- **Privacy-preserving telemetry** — `core/telemetry.py` logs timestamp, provider, tool, safety
  decision, approved/rejected, injection flag+category, and **sender domain hash only**. Never stores
  tokens, bodies, attachments, or raw addresses. Surfaced on the **Security Events** screen.
- **AI-client wiring** — `core/clients.py`: writes `.mcp.json` (Claude Code) / `~/.codex/config.toml`
  (Codex) with **preview + permission + automatic backup** of any existing file.
- **All 10 MCP tools** present and wired.
- **Self-test** (`selftest.py`) — structural checks, never prints bodies or tokens.
- **Release hygiene** — `.gitignore` blocks tokens, `app_config.json`, db, logs, backups, exported
  mail; README / USER_GUIDE / SECURITY written.

## 🏷️ Build stages (distribution architecture)

Users never create keys in any stage. What changes is the **state of the BedVibe Google app**
(set by BedVibe with Google), not anything the user does. See [DISTRIBUTION_OAUTH.md](DISTRIBUTION_OAUTH.md).

| Stage | OAuth mode | Who can connect | Credential source | User setup | Status |
|---|---|---|---|---|---|
| **Private developer test** | development | only you | your own test client in `app_config.json` (gitignored) | none | ✅ ready to run once you add your test client |
| **Limited tester build** | distribution | test users on BedVibe's Google allow-list (≤100) | bundled BedVibe Client ID (`core/app_identity.py`) | none | ◌ needs BedVibe Google app registered + Client ID pasted |
| **Public verified build** | distribution | anyone, no warning | bundled BedVibe Client ID | none | ◌ needs Google publishing/verification + CASA |

- **Code architecture for all three is done.** The difference is account state at Google, not code.
- The bundled BedVibe Client ID is currently a **placeholder** — no real credential invented.

## 🔧 What needs configuration before first real run

### A) Private developer test (do this first — development mode)

These are account steps, not code:

1. Create a Google Cloud project; **enable the Gmail API**.
2. Configure the **OAuth consent screen** (External, Testing) and **add yourself as a Test user**.
3. Create an **OAuth client ID → Desktop app**; copy the **Client ID**.
4. `copy app_config.example.json app_config.json` and paste the Client ID (leave secret blank).
5. `pip install -r requirements.txt`, then `python selftest.py` and `python run_app.py`.

Exact click-path is in [README.md](README.md). Until step 3–4 are done, OAuth cannot run — by
design (the app refuses to start consent without a real `client_id`).

### B) Limited tester build (distribution mode, no user setup)

1. Register the **BedVibe-owned** Google Cloud project + Desktop OAuth client.
2. Paste its Client ID into `core/app_identity.py` (replaces the placeholder). **No secret.**
3. Add tester Gmail addresses under the BedVibe app's **Test users**.
4. Testers install and click **Connect Gmail** — nothing else. They see an "unverified app" screen
   (Testing state) and continue. Full steps in [DISTRIBUTION_OAUTH.md](DISTRIBUTION_OAUTH.md).

### C) Public verified build (distribution mode, no user setup)

Submit the BedVibe app for **Google publishing/verification + CASA** for the restricted Gmail
scopes. This is a **BedVibe↔Google provider-approval** step — not a user step.

## ⛔ What is NOT yet retail-ready

- **Google verification.** `gmail.readonly` / `gmail.modify` are **restricted scopes** → production
  use requires OAuth **app verification + an annual CASA security assessment**. Until then the app
  runs only for **≤100 test users** (a lifetime cap per project) who see an "unverified app" screen.
  This is the real gate to a public product, and it costs time and money.
- **No installer yet.** Runs from source (Python + venv). A native one-click `.exe`/installer is the
  next step (see `packaging/`) — intentionally deferred **until the Gmail connection test succeeds**.
- **No code signing.** Unsigned binaries trigger Windows SmartScreen; a signing certificate is
  needed before wide distribution.
- **GUI is synchronous.** Network calls run on the UI thread, so the window can briefly freeze on
  large mailboxes. Threading/pagination is a polish follow-up.
- **Single Google account**; no multi-account switching yet.
- **No auto-update, licensing, or telemetry opt-in** (fine for alpha; needed for a paid product).
- **Not load-tested** on very large inboxes; cleanup currently fetches per-message metadata
  serially.

## Suggested next milestones

1. You complete the Google Cloud steps and run a **real Gmail connect + read** test.
2. Confirm a **cleanup plan → Trash** round-trip and a **draft → Send** round-trip on a throwaway
   message.
3. Then: PyInstaller build → Inno Setup installer → code signing.
4. In parallel (it's slow): start **Google OAuth verification / CASA** for restricted scopes.
