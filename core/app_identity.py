"""
Bundled BedVibe app identity — DISTRIBUTION MODE.

This is the BedVibe-owned Google OAuth **Desktop app** *Client ID*. It is shipped with
every copy of the app and is a PUBLIC client identifier — for an installed/desktop OAuth
client the client_id is NOT confidential, so bundling/committing it is correct and intended.

HARD RULES:
  * Client ID ONLY. NEVER put a client secret here (desktop clients don't need one; with
    PKCE a secret is not used, and a secret must never ship in a distributed binary).
  * End users never see or edit this. They only click "Connect Gmail" -> Google's own page.

>>> CONFIGURED <<<
The value below is the real BedVibe-owned Google "Desktop app" Client ID — a PUBLIC client
identifier (NOT a secret), set 2026-06-19. Project: bedvibe-mail-bridge. No client secret is
stored or used (PKCE). See DISTRIBUTION_OAUTH.md.
"""

BEDVIBE_GOOGLE_CLIENT_ID = "984061810402-8hfvg0u0si7cgclvis4a2uov4bvkc93p.apps.googleusercontent.com"

# The Desktop client SECRET is intentionally NOT stored in this source file — this file is bundled
# and will reach GitHub, and a secret must never live in source. Google's Desktop token exchange does
# require the secret, so it is provisioned LOCALLY, DPAPI-encrypted, at
# %APPDATA%\BedVibeMailBridge\client_secret.dat  (see core/owner_secret.py), via the owner-only
# script  setup_secret.py.  At runtime, config.load_app_config() loads the public Client ID from here
# and the secret from that private store. Normal users never see any credential field.


def is_configured() -> bool:
    """True only when a real BedVibe client_id has replaced the placeholder."""
    cid = BEDVIBE_GOOGLE_CLIENT_ID or ""
    return bool(cid) and "PLACEHOLDER" not in cid and cid.endswith(".apps.googleusercontent.com")
