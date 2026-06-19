"""
Owner-only store for the Google Desktop client secret.

DPAPI-encrypted at rest in %APPDATA%\\BedVibeMailBridge\\client_secret.dat — OUTSIDE the repo.
It is NEVER written to source, logs, telemetry, README, or screenshots. The value is a
NON-CONFIDENTIAL installed-app credential required by Google's Desktop token exchange; it is
provisioned locally by the owner (setup_secret.py), not by normal users (who see no credential UI).
"""
import os

from .config import data_dir

_HDR_DPAPI = b"DPAPI1\n"
_HDR_PLAIN = b"PLAIN1\n"


def secret_path():
    return data_dir() / "client_secret.dat"


def _dpapi_available() -> bool:
    try:
        import win32crypt  # noqa: F401
        return True
    except Exception:
        return False


def storage_mode() -> str:
    return "DPAPI (encrypted per-user)" if _dpapi_available() else "PLAINTEXT FALLBACK (dev only)"


def save_secret(value: str) -> None:
    raw = (value or "").encode("utf-8")
    if _dpapi_available():
        import win32crypt
        blob = win32crypt.CryptProtectData(raw, "BedVibeMailBridge client secret", None, None, None, 0)
        out = _HDR_DPAPI + blob
    else:
        out = _HDR_PLAIN + raw
    p = secret_path()
    with open(p, "wb") as f:
        f.write(out)
    try:
        os.chmod(p, 0o600)
    except Exception:
        pass


def load_secret():
    p = secret_path()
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
    s = body.decode("utf-8").strip()
    return s or None


def has_secret() -> bool:
    return load_secret() is not None


def clear_secret() -> None:
    p = secret_path()
    if p.exists():
        p.unlink()
