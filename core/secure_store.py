"""
Refresh-token storage, encrypted at rest with Windows DPAPI (per-user, per-machine).

The encrypted blob lives in %APPDATA%\\BedVibeMailBridge\\tokens.dat — outside the repo.
On non-Windows / missing pywin32 it falls back to plaintext and flags it (dev only);
see storage_mode().
"""
import json
import os

from .config import token_path

_HDR_DPAPI = b"DPAPI1\n"
_HDR_PLAIN = b"PLAIN1\n"


def _dpapi_available() -> bool:
    try:
        import win32crypt  # noqa: F401
        return True
    except Exception:
        return False


def storage_mode() -> str:
    return "DPAPI (Windows, encrypted per-user)" if _dpapi_available() else "PLAINTEXT FALLBACK (dev only — not secure)"


def save_tokens(d: dict) -> None:
    raw = json.dumps(d).encode("utf-8")
    if _dpapi_available():
        import win32crypt
        blob = win32crypt.CryptProtectData(raw, "BedVibeMailBridge tokens", None, None, None, 0)
        out = _HDR_DPAPI + blob
    else:
        out = _HDR_PLAIN + raw
    p = token_path()
    with open(p, "wb") as f:
        f.write(out)
    try:
        os.chmod(p, 0o600)
    except Exception:
        pass


def load_tokens() -> dict | None:
    p = token_path()
    if not p.exists():
        return None
    raw = p.read_bytes()
    if raw.startswith(_HDR_DPAPI):
        import win32crypt
        body = win32crypt.CryptUnprotectData(raw[len(_HDR_DPAPI):], None, None, None, 0)[1]
    elif raw.startswith(_HDR_PLAIN):
        body = raw[len(_HDR_PLAIN):]
    else:
        return None
    return json.loads(body.decode("utf-8"))


def clear_tokens() -> None:
    p = token_path()
    if p.exists():
        p.unlink()


def token_location_str() -> str:
    return str(token_path())
