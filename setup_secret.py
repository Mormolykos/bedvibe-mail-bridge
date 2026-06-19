"""
OWNER-ONLY one-time setup — save the Google Desktop client secret to the private, DPAPI-encrypted
owner store (%APPDATA%\\BedVibeMailBridge\\client_secret.dat).

The secret is read with a HIDDEN prompt (not echoed to screen, not passed as a CLI argument, not in
shell history) and is never printed or logged. Normal users never run this and never see a
credential field — it is a developer/owner action only.

Usage:
    python setup_secret.py
"""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import owner_secret  # noqa: E402


def main():
    print("BedVibe Mail Bridge — owner secret setup (local, DPAPI-encrypted).")
    print("Paste the BedVibe Desktop client SECRET (from the Google 'Clients' dialog).")
    try:
        value = getpass.getpass("Secret (hidden, not echoed): ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled — nothing saved.")
        return
    if not value:
        print("No value entered — nothing saved.")
        return
    owner_secret.save_secret(value)
    # The value itself is NEVER printed — only its shape, to catch paste mistakes.
    looks_ok = value.startswith("GOCSPX-") and 28 <= len(value) <= 50
    print(f"Saved (encrypted) to : {owner_secret.secret_path()}")
    print(f"Storage              : {owner_secret.storage_mode()}")
    print(f"Length               : {len(value)}  (expected ~35, prefix 'GOCSPX-')")
    if not looks_ok:
        print("  ⚠ WARNING: that does not look like a single Google client secret.")
        print("    Most likely the paste landed more than once. Re-run and paste EXACTLY ONCE.")
    else:
        print("Next: python run_app.py  ->  Connect Gmail (read)")


if __name__ == "__main__":
    main()
