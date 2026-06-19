"""Paths, endpoints, scope tiers. No secrets here."""
import json
import os
from pathlib import Path

APP_NAME = "BedVibe Mail Bridge"
APP_DIR_NAME = "BedVibeMailBridge"
VERSION = "0.1.0"

# --- Google OAuth 2.0, Desktop / installed app = PUBLIC client + PKCE ---
AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
REVOKE_ENDPOINT = "https://oauth2.googleapis.com/revoke"
GMAIL_API = "https://gmail.googleapis.com/gmail/v1"

# Scope tiers. Google does NOT support incremental authorization for installed
# apps, so "upgrade capability" = a FRESH full consent with the larger set.
SCOPE_READ = "https://www.googleapis.com/auth/gmail.readonly"      # restricted: read/search
SCOPE_MODIFY = "https://www.googleapis.com/auth/gmail.modify"      # restricted: read + Trash (NOT permanent delete)
SCOPE_SEND = "https://www.googleapis.com/auth/gmail.send"          # sensitive: send

# Three SEPARATE capabilities. Each is its own minimal grant; neither bundles the other.
# (Installed-app OAuth is not incremental, so switching capability re-runs consent for that set.)
TIER_READ = [SCOPE_READ]                 # read / search / threads · NO Gmail modifications
TIER_CLEANUP = [SCOPE_MODIFY]            # read + move-to-Trash ONLY · NO send · NO permanent delete
TIER_SEND = [SCOPE_READ, SCOPE_SEND]     # read + send ONLY · NO Trash/modify bundled

TIER_NAMES = {"read": TIER_READ, "cleanup": TIER_CLEANUP, "send": TIER_SEND}


def data_dir() -> Path:
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    d = Path(base) / APP_DIR_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def db_path() -> Path:
    return data_dir() / "bridge.db"


def token_path() -> Path:
    return data_dir() / "tokens.dat"  # DPAPI-encrypted blob


def log_path() -> Path:
    return data_dir() / "bridge.log"


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def app_config_path() -> Path:
    # DEVELOPMENT-MODE override only: the developer's own Google client, gitignored, optional.
    # Normal users never have this file; distribution mode uses the bundled BedVibe Client ID.
    return project_root() / "app_config.json"


def load_app_config() -> dict:
    """Resolve the OAuth client to use, in two modes:

    1) DEVELOPMENT — if app_config.json exists with a real client_id (the developer's own
       Google client), use it. For local testing only. Never required for normal users.
    2) DISTRIBUTION — otherwise use the bundled BedVibe Client ID (core/app_identity.py).
       Public client, no secret. This is what shipped copies use; users configure nothing.

    Returns {client_id, client_secret, mode}. client_secret is "" in distribution mode.
    """
    # 1) Development override
    p = app_config_path()
    if p.exists():
        try:
            with open(p, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
        cid = str(cfg.get("client_id", ""))
        if cid and "PASTE" not in cid:
            cfg.setdefault("client_secret", "")
            cfg["mode"] = "development"
            return cfg

    # 2) Bundled BedVibe distribution identity. Client ID always; client_secret is EMPTY by
    #    default (omitted from the token exchange). It is non-empty only if the developer chose
    #    to bundle the non-confidential Desktop installed-app secret (see app_identity.py).
    from . import app_identity, owner_secret
    if app_identity.is_configured():
        return {
            "client_id": app_identity.BEDVIBE_GOOGLE_CLIENT_ID,
            # Secret is NOT in source — loaded from the local DPAPI owner store (setup_secret.py).
            "client_secret": owner_secret.load_secret() or "",
            "mode": "distribution",
        }

    # Neither available — developer setup issue, never reached in a shipped build
    raise RuntimeError(
        "No Google OAuth client available.\n"
        " • Distribution: set the BedVibe Client ID in core/app_identity.py (see DISTRIBUTION_OAUTH.md).\n"
        " • Development : create app_config.json from app_config.example.json with your own test client_id."
    )


def oauth_mode() -> str:
    """'development' | 'distribution' | 'unconfigured' — for status display, no secrets."""
    try:
        return load_app_config().get("mode", "unknown")
    except Exception:
        return "unconfigured"
