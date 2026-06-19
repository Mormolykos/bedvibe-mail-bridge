"""Provider registry. One active provider (Gmail) + planned metadata for the rest."""
from .base import PlannedProvider, ProviderMeta
from .gmail_provider import GmailProvider

_GMAIL = GmailProvider()

_PLANNED = [
    PlannedProvider(ProviderMeta(
        "zoho", "Zoho Mail", "planned",
        "Zoho Mail connector — planned (a separate read-only MCP already exists).")),
    PlannedProvider(ProviderMeta(
        "outlook", "Outlook / Microsoft 365", "planned",
        "Microsoft Graph mail connector — planned.")),
    PlannedProvider(ProviderMeta(
        "yahoo", "Yahoo Mail", "planned",
        "Yahoo Mail connector — planned.")),
    PlannedProvider(ProviderMeta(
        "gdrive", "Google Drive", "planned",
        "Google Drive connector — planned. No Drive scopes are requested in this build.")),
]

_BY_KEY = {_GMAIL.meta.key: _GMAIL, **{p.meta.key: p for p in _PLANNED}}


def active() -> GmailProvider:
    return _GMAIL


def get(key: str):
    return _BY_KEY.get(key)


def list_meta() -> list[ProviderMeta]:
    return [_GMAIL.meta] + [p.meta for p in _PLANNED]
