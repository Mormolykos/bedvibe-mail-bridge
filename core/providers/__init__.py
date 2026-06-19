"""
Provider-adapter platform.

Gmail is the only ACTIVE provider this sprint. Zoho, Outlook/Microsoft 365, Yahoo,
and Google Drive are registered as PLANNED metadata only — adding one later means
writing a new adapter, with no change to the GUI or the MCP core, both of which talk
only to `registry.active()` / `registry.list_meta()`.
"""
from . import registry  # noqa: F401
from .base import MailProvider, PlannedProvider, ProviderMeta  # noqa: F401


def active() -> "MailProvider":
    return registry.active()


def get(key: str):
    return registry.get(key)


def list_meta() -> list:
    return registry.list_meta()
