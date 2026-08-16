"""
MailPilot AI - Email Provider Abstraction
============================================
Defines the interface both the local demo provider and the Gmail provider
implement. The rest of the application (search, classification, agent
tools) always talks to the Email table in the database - these providers
are only responsible for *syncing* raw messages into that table, and
(for Gmail) actually sending an approved reply. This keeps the app fully
functional with zero credentials via LocalEmailProvider, while allowing a
real Gmail integration to be dropped in later without touching any other
module.
"""
from __future__ import annotations

import abc
from typing import Any


class EmailProviderError(Exception):
    """Raised when an email provider cannot complete an operation."""


class EmailProvider(abc.ABC):
    name: str = "base"

    @abc.abstractmethod
    def is_configured(self) -> bool:
        """Whether this provider has everything it needs to operate."""
        raise NotImplementedError

    @abc.abstractmethod
    def fetch_messages(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return a list of raw message dicts (provider-specific fields normalized)."""
        raise NotImplementedError

    @abc.abstractmethod
    def send_message(self, *, to: str, subject: str, body: str, in_reply_to: str | None = None) -> dict[str, Any]:
        """
        Actually send an email. MUST only ever be called after explicit
        human confirmation at the API layer - providers themselves do not
        enforce this, the /api/drafts/{id}/send endpoint does.
        """
        raise NotImplementedError

    def setup_instructions(self) -> str:
        """Human-readable instructions shown in Settings if not configured."""
        return "This provider requires no additional setup."
