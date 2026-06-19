# BedVibe Mail Bridge — User Guide

A friendly app that lets your AI assistant help with Gmail — **without ever sending or deleting
anything on its own.** You stay in control: the AI prepares, you press the button.

## What it can and can't do

- ✅ Search and read your mail.
- ✅ Suggest a **cleanup plan** (what looks like clutter, and why).
- ✅ **Draft replies** you describe in plain language.
- ❌ It can **never** send, forward, or delete by itself.
- The only "delete" is **Move to Trash** (you can restore it from Gmail for 30 days). There is **no
  permanent delete** in this version.

## 1. Install & open

1. Open **BedVibe Mail Bridge** (or, from source, run `python run_app.py`).
2. You'll land on the **Welcome** screen.

## 2. Connect Gmail

1. Go to **Connections → Connect Gmail (read)**.
2. Your normal browser opens **Google's own sign-in/consent page**. (BedVibe never sees your
   password — Google handles that.)
3. If you see an "unverified app" notice during early access, it's because the app is still in
   Google's review pipeline; continue if you trust this build.
4. Done — the app shows your connected account.
5. Want the AI to help **tidy up** or **reply**? Click **Enable Cleanup** or **Enable Replies** —
   each asks Google for just the extra permission needed.

## 3. Connect your AI assistant

Go to **AI Client Connections**:

- **Connect Claude Code…** → pick a project folder. The app shows the exact config it will write
  (and backs up any existing file) before you approve.
- **Connect Codex…** → same, for Codex's config.

Then reopen your AI client so it picks up the **bedvibe-mail-bridge** tools.

## 4. Ask the AI to help

In Claude Code / Codex, just ask in plain words:

- **"Analyze my Gmail clutter and make a cleanup plan."**
  → The AI looks through your mail and prepares a plan. **Nothing is deleted.**
  → Open **Cleanup Review** in this app to see every item, why it was flagged, and what's protected.
  Uncheck anything you want to keep; **uncertain** items are never trashable and go to **Review-Later**.
  → Press **Move selected to Trash** to apply. (Reversible.)

- **"Reply to the email from Maria and tell her I'll send the file Monday."**
  → The AI writes a draft. Open **Draft Review**, check the recipient and wording —
  an **EXTERNAL RECIPIENT** warning appears if it's outside your domain — then press **Send**.

## 5. Your privacy & control

The **Privacy & Permissions** screen always shows:

- which Google account is connected,
- exactly which permissions you granted,
- where your login token is stored on your PC (the token itself is never shown),
- and a **Revoke** button that signs out and deletes the local token instantly.

Your email stays on your computer except the specific content you ask your AI client to work with.

---
**Support / contact:** Panos Gkilis · BedVibe Studios · <bedvibe@bedvibe.studio>
