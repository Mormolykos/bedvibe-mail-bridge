"""Gmail adapter — the only ACTIVE provider. Delegates to the existing core modules.

Note the execute methods lazily `import core.execute`. That keeps the destructive code
OUT of any import graph that does not actually call trash/send (e.g. the MCP bridge),
preserving the read-only-MCP wall while still exposing a uniform provider surface.
"""
from .base import MailProvider, ProviderMeta
from .. import config, gmail, oauth


class GmailProvider(MailProvider):
    meta = ProviderMeta(
        key="gmail",
        display_name="Gmail",
        status="active",
        summary="Google Gmail — search/read, cleanup (Move to Trash), and reply drafts.",
        capabilities=["read", "cleanup_trash", "send"],
    )

    # --- connection ---
    def connect(self, tier: str):
        return oauth.run_consent(config.TIER_NAMES[tier])

    def begin_consent(self, tier: str):
        return oauth.OAuthFlow(config.TIER_NAMES[tier])

    def is_connected(self) -> bool:
        return oauth.is_connected()

    def granted_scopes(self) -> list:
        return oauth.granted_scopes()

    def revoke(self):
        return oauth.revoke_and_disconnect()

    def get_profile(self) -> dict:
        return gmail.get_profile()

    # --- read ---
    def list_recent(self, n: int = 25) -> list:
        return gmail.list_recent(n)

    def search(self, q: str, n: int = 25) -> list:
        return gmail.search(q, n)

    def read_message(self, message_id: str) -> dict:
        return gmail.read_message(message_id)

    def list_threads(self, q: str = "", n: int = 25) -> list:
        return gmail.list_threads(q, n)

    # --- execute (GUI-only; lazy import) ---
    def trash_messages(self, items: list) -> dict:
        from .. import execute
        return execute.trash_messages(items)

    def send_email(self, to_addrs, subject, body, cc="", bcc="", thread_id=None) -> dict:
        from .. import execute
        return execute.send_email(to_addrs, subject, body, cc, bcc, thread_id)
