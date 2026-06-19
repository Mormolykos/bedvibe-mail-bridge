# Demo — BedVibe Mail Bridge (v0.1 developer preview)

A short walkthrough of the local Gmail workflow. **This is a developer preview**: to run it yourself
you create your **own** free Google "Desktop app" OAuth client (5 minutes) — the maintainer's
production secret is not in this repo. See [README.md](README.md) → *Running it yourself*.

> Screenshots below are from a real run; sender domains are shown masked, and no tokens, secrets, or
> message contents appear.

## 1. Connect Gmail

![Connections screen](docs/images/connections.png)

- One active provider (Gmail). Zoho / Outlook / Yahoo / Drive are shown as **Planned**.
- **Connect Gmail (read)** opens Google's own consent page (PKCE, loopback). The token is stored
  locally with DPAPI. Capabilities are separate, minimal grants: read · cleanup (Trash) · replies (Send).

## 2. Read & search

- **Gmail Inbox** → *Recent* or a Gmail query (e.g. `from:amazon newer_than:30d`,
  `category:promotions older_than:6m`). Opening a message shows it plus an advisory injection scan.

## 3. Cleanup plan (AI prepares, you confirm)

In Claude Code / Codex (wired via **AI Client Connections**):

> "Analyze my Gmail clutter and create a cleanup plan."

The AI classifies and calls `create_cleanup_plan` — **nothing is deleted**. Open **Cleanup Review**:
every candidate, its category, why it's protected, and what's selected. Unread promos are protected by
default; tick **"Include unread promotions and newsletters older than 90 days"** to pre-select the
clearly-safe old ones. Press **Move selected to Trash** to apply (reversible).

## 4. Draft a reply (AI drafts, you send)

> "Reply to the email from Maria and say I'll send the file Monday."

The AI calls `draft_reply` — **nothing is sent**. Open **Draft Review**, check recipient/subject/body
(an **EXTERNAL RECIPIENT** warning appears for outside-domain addresses), then press **Send**.

## 5. Subscription Cleanup

![Subscription Cleanup screen (redacted)](docs/images/subscription-cleanup-redacted.png)

- **Scan (read-only)** groups subscription mail by sender and categorizes it (one-click eligible /
  manual / no route / uncertain) using standard unsubscribe headers — no bodies read.
- **One-click** (RFC 8058) sends only the standardized POST after you confirm; **manual** opens the
  sender's own unsubscribe page; **uncertain/spoofed** are never actioned.
- In the local app the table shows **full domains** so you can identify senders; telemetry, logs, and
  these public screenshots stay redacted.

## What the AI can and cannot do

- ✅ search, read, prepare cleanup plans, draft replies, scan subscriptions.
- ❌ send, forward, Trash, permanently delete, or unsubscribe **on its own** — every one of those is a
  human button-press in the desktop app. Permanent delete is implemented nowhere.
