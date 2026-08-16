"""
MailPilot AI - Gmail Provider (OAuth2)
=========================================
Real Gmail integration, designed to be a drop-in replacement for
LocalEmailProvider once OAuth2 credentials are configured. Gmail
credentials are NEVER required to run the project locally - if they are
missing, `is_configured()` returns False and the API layer falls back to
guidance in Settings instead of crashing.

Security notes:
  - Uses OAuth2 (google-auth-oauthlib), never a Gmail password.
  - The OAuth token is cached locally in token.json (gitignored) and is
    never logged or returned to the frontend.
  - Sending email always requires the caller (app.py) to have already
    obtained explicit human confirmation - this module does not decide
    that on its own.
"""
from __future__ import annotations

import base64
import logging
import os
from email.mime.text import MIMEText
from typing import Any

from config import get_settings
from email_provider import EmailProvider, EmailProviderError

logger = logging.getLogger("mailpilot.gmail_provider")

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
]

TOKEN_PATH = "token.json"


class GmailProvider(EmailProvider):
    name = "gmail"

    def __init__(self):
        self.settings = get_settings()
        self._service = None

    def is_configured(self) -> bool:
        return self.settings.gmail_oauth_configured() and os.path.exists(TOKEN_PATH)

    def get_authorization_url(self) -> str:
        """Step 1 of OAuth2: build the consent screen URL for the user to visit."""
        try:
            from google_auth_oauthlib.flow import Flow
        except ImportError as exc:  # pragma: no cover
            raise EmailProviderError("google-auth-oauthlib is not installed") from exc

        if not self.settings.gmail_oauth_configured():
            raise EmailProviderError(
                "Gmail OAuth2 is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env."
            )

        flow = Flow.from_client_config(
            self._client_config(),
            scopes=SCOPES,
            redirect_uri=self.settings.google_redirect_uri,
        )
        auth_url, _ = flow.authorization_url(access_type="offline", prompt="consent")
        return auth_url

    def handle_oauth_callback(self, code: str) -> None:
        """Step 2 of OAuth2: exchange the authorization code for tokens and cache them."""
        from google_auth_oauthlib.flow import Flow

        flow = Flow.from_client_config(
            self._client_config(),
            scopes=SCOPES,
            redirect_uri=self.settings.google_redirect_uri,
        )
        flow.fetch_token(code=code)
        creds = flow.credentials
        with open(TOKEN_PATH, "w", encoding="utf-8") as fh:
            fh.write(creds.to_json())
        logger.info("Gmail OAuth2 token stored (path=%s). Token contents are never logged.", TOKEN_PATH)

    def _client_config(self) -> dict:
        return {
            "web": {
                "client_id": self.settings.google_client_id,
                "client_secret": self.settings.google_client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [self.settings.google_redirect_uri],
            }
        }

    def _get_service(self):
        if self._service is not None:
            return self._service
        if not self.is_configured():
            raise EmailProviderError(
                "Gmail is not connected yet. Go to Settings and complete the Gmail OAuth2 flow."
            )
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(TOKEN_PATH, "w", encoding="utf-8") as fh:
                fh.write(creds.to_json())
        self._service = build("gmail", "v1", credentials=creds)
        return self._service

    def fetch_messages(self, limit: int = 50) -> list[dict[str, Any]]:
        service = self._get_service()
        try:
            results = service.users().messages().list(userId="me", maxResults=limit).execute()
            messages = results.get("messages", [])
            output = []
            for m in messages:
                full = service.users().messages().get(userId="me", id=m["id"], format="full").execute()
                output.append(self._normalize(full))
            return output
        except Exception as exc:
            logger.error("Gmail fetch_messages failed: %s", exc, exc_info=True)
            raise EmailProviderError("Unable to fetch messages from Gmail right now.") from exc

    def _normalize(self, raw: dict) -> dict[str, Any]:
        headers = {h["name"].lower(): h["value"] for h in raw.get("payload", {}).get("headers", [])}
        return {
            "external_id": raw.get("id", ""),
            "sender_name": headers.get("from", "").split("<")[0].strip(),
            "sender_email": headers.get("from", ""),
            "recipient_email": headers.get("to", ""),
            "subject": headers.get("subject", "(no subject)"),
            "body": raw.get("snippet", ""),
            "is_read": "UNREAD" not in raw.get("labelIds", []),
        }

    def send_message(self, *, to: str, subject: str, body: str, in_reply_to: str | None = None) -> dict[str, Any]:
        service = self._get_service()
        message = MIMEText(body)
        message["to"] = to
        message["subject"] = subject
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        try:
            sent = service.users().messages().send(userId="me", body={"raw": raw}).execute()
            return {"status": "sent", "gmail_id": sent.get("id"), "to": to, "subject": subject}
        except Exception as exc:
            logger.error("Gmail send_message failed: %s", exc, exc_info=True)
            raise EmailProviderError("Unable to send this email through Gmail right now.") from exc

    def setup_instructions(self) -> str:
        return (
            "1) Create OAuth2 credentials in Google Cloud Console (APIs & Services > Credentials). "
            "2) Enable the Gmail API. "
            "3) Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env. "
            "4) Restart the app, go to Settings > Gmail, and click 'Connect Gmail' to complete OAuth2. "
            "See INSTRUCTION.md, section 'Configuring Gmail OAuth2', for full step-by-step instructions."
        )
