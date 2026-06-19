"""Provider interface + metadata. The GUI and MCP depend ONLY on this surface."""
from dataclasses import dataclass, field


@dataclass
class ProviderMeta:
    key: str
    display_name: str
    status: str               # "active" | "planned"
    summary: str
    capabilities: list = field(default_factory=list)


class MailProvider:
    """Abstract mail provider. Read/connect methods are used by both the MCP bridge and
    the GUI. The execute methods (trash/send) are GUI-only and lazily import the executor
    so that importing a provider never pulls destructive code into the MCP process."""
    meta: ProviderMeta

    # --- connection ---
    def connect(self, tier: str):
        """Synchronous consent (not for the GUI thread). Prefer begin_consent()."""
        raise NotImplementedError

    def begin_consent(self, tier: str):
        """Return a runnable consent flow (e.g. oauth.OAuthFlow) the GUI executes on a
        worker thread: .build(), .run(timeout)->dict, .cancel(), .verification()."""
        raise NotImplementedError

    def is_connected(self) -> bool:
        return False

    def granted_scopes(self) -> list:
        return []

    def revoke(self):
        raise NotImplementedError

    def get_profile(self) -> dict:
        raise NotImplementedError

    # --- read (safe) ---
    def list_recent(self, n: int = 25) -> list:
        raise NotImplementedError

    def search(self, q: str, n: int = 25) -> list:
        raise NotImplementedError

    def read_message(self, message_id: str) -> dict:
        raise NotImplementedError

    def list_threads(self, q: str = "", n: int = 25) -> list:
        raise NotImplementedError

    # --- execute (GUI-only) ---
    def trash_messages(self, items: list) -> dict:
        raise NotImplementedError

    def send_email(self, to_addrs, subject, body, cc="", bcc="", thread_id=None) -> dict:
        raise NotImplementedError


class PlannedProvider(MailProvider):
    """A registered-but-inactive connector. Every operation refuses clearly."""
    def __init__(self, meta: ProviderMeta):
        self.meta = meta

    def is_connected(self) -> bool:
        return False

    def _planned(self, *a, **k):
        raise RuntimeError(f"{self.meta.display_name} is PLANNED, not active in this build.")

    connect = _planned
    begin_consent = _planned
    revoke = _planned
    get_profile = _planned
    list_recent = _planned
    search = _planned
    read_message = _planned
    list_threads = _planned
    trash_messages = _planned
    send_email = _planned
