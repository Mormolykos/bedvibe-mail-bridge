# Distribution OAuth Architecture

How Gmail sign-in works in a shipped copy of BedVibe Mail Bridge — and why **normal users never
create keys, never see a Client ID or Client Secret, and never open Google Cloud Console.**

## Who owns the Google app

**BedVibe owns the Google OAuth app registration.** There is one BedVibe-owned Google Cloud
project with one **Desktop app** OAuth client. Its **Client ID** is the app's public identity.

- That Client ID is **bundled** with the app (`core/app_identity.py`).
- A desktop/installed OAuth client is a **public client**: the Client ID is *not* confidential, so
  shipping it is correct and intended.
- The Desktop client's **client secret is required** by Google's token exchange, but is **never
  stored in source.** It lives DPAPI-encrypted in a local owner store
  (`%APPDATA%\BedVibeMailBridge\client_secret.dat`, see `core/owner_secret.py`), provisioned by the
  owner-only `setup_secret.py`. It is a **non-confidential installed-app credential**, never a user
  secret. See "The desktop client secret" below.

## The desktop client secret (non-confidential, bundled for compatibility)

Google's **"Desktop app"** OAuth client is issued *with* a client secret, and Google's token
endpoint **requires it** in the authorization-code exchange — even with PKCE. We verified this
empirically: a provably-clean PKCE request with no secret returned `client_secret is missing` from
`https://oauth2.googleapis.com/token`.

The secret is required, but it is **never committed to source** (this repo will go to GitHub). It is
provisioned **locally**, DPAPI-encrypted, into `%APPDATA%\BedVibeMailBridge\client_secret.dat` via the
owner-only `setup_secret.py`, and loaded at runtime. Source carries only the public Client ID. This
does **not** make the secret a confidential credential:

- For installed/desktop clients the secret is **non-confidential by Google's own model** (their
  `google-auth` libraries embed it). Here it is kept out of source and out of logs/telemetry entirely.
- **Packaging note (deferred):** a shipped build for *other* users would embed the secret at build
  time. Today it is provisioned only on the owner's machine, which is all this build needs.
- It grants nothing on its own: an attacker also needs the matching `code` from a live PKCE flow tied
  to the temporary `127.0.0.1` redirect. **PKCE `code_verifier` is the real protection**, not the secret.
- It is **not** a user secret. Normal users never see, create, or paste it. There are no credential
  fields in the app.
- It is **only** included in the token POST for this Google Desktop flow. A *Web application* secret
  must never be used here.

Token request (distribution) sends exactly:
`client_id, client_secret, code, code_verifier, redirect_uri, grant_type=authorization_code`
over `application/x-www-form-urlencoded`, with **no** `Authorization`/Basic header.

## What a normal user experiences

```
Open app  →  Connect Gmail  →  Google's own browser consent page  →  Connected.
```

That's the entire flow. The user:
- never creates a Google Cloud project,
- never pastes a Client ID or Client Secret,
- never configures OAuth,
- signs in **only on Google's own page** (BedVibe never sees the password),
- has their resulting token stored locally, encrypted with **Windows DPAPI**.

The app shows **no developer credential fields** anywhere.

## Two modes (resolved automatically)

| Mode | When | Client used |
|---|---|---|
| **Development** | `app_config.json` exists with a real `client_id` | the *developer's own* Google test client (gitignored, optional, never shipped) |
| **Distribution** | no `app_config.json` | the **bundled BedVibe Client ID** (`core/app_identity.py`) |

Resolution lives in `core/config.load_app_config()`. Shipped builds have no `app_config.json`, so
they always use the bundled BedVibe identity.

## The real gate: Google provider approval (not user setup)

Whether a given person can connect depends on the **state of the BedVibe Google app**, set by
BedVibe with Google — **never** by the user:

1. **Testing** — While the BedVibe Google app is in *Testing*, **only test users explicitly added in
   the BedVibe Google Cloud console can connect.** Everyone else is blocked by Google. (Up to 100
   test users, a lifetime cap per project.) Those users still complete the same one-click flow — they
   just must be on BedVibe's allow-list.
2. **Public / Verified** — To let *anyone* connect with no "unverified app" warning, the BedVibe app
   must pass **Google publishing/verification** for the requested Gmail scopes:
   - `gmail.readonly`, `gmail.modify` are **restricted** scopes → OAuth verification **+ annual CASA
     security assessment**.
   - `gmail.send` is **sensitive** → sensitive-scope verification.

   This is a **provider-approval requirement between BedVibe and Google.** It is **not** a user setup
   requirement. Users never do any of it.

## Setup checklist (BedVibe / developer, one-time)

1. Create the BedVibe-owned Google Cloud project; enable the Gmail API.
2. Configure the OAuth consent screen (External). Keep **Testing** for the tester build.
3. Add tester Gmail addresses under **Test users** (for the limited tester build).
4. Create an **OAuth client ID → Desktop app**; copy its **Client ID**.
5. Paste it into `core/app_identity.py` → `BEDVIBE_GOOGLE_CLIENT_ID` (replaces the placeholder).
   **No secret.**
6. For public release: submit the BedVibe app for Google verification + CASA.

> The bundled Client ID is currently a **placeholder** — no real credential was invented. Steps 1–5
> produce the real one. Until then, distribution mode is inert and you test via *development mode*
> (`app_config.json` with your own client).
