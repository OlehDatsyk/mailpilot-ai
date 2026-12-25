"""
MailPilot AI - Local Demo Email Provider
===========================================
Ships a small, realistic-but-fictional set of demo emails so the entire
application works immediately with zero external credentials. This is
what powers the "local" EMAIL_PROVIDER mode.

None of the people, companies, or addresses below are real.
"""
from __future__ import annotations

import datetime
from typing import Any

from email_provider import EmailProvider

_NOW = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)  # naive UTC, as utcnow() gave


def _hours_ago(hours: int) -> datetime.datetime:
    return _NOW - datetime.timedelta(hours=hours)


def _days_ago(days: int, hours: int = 0) -> datetime.datetime:
    return _NOW - datetime.timedelta(days=days, hours=hours)


DEMO_EMAILS: list[dict[str, Any]] = [
    {
        "external_id": "demo-001",
        "sender_name": "Priya Nair",
        "sender_email": "priya.nair@northgate-consulting.example",
        "recipient_email": "me@mailpilot.example",
        "subject": "Q3 project report - need your sign-off by Friday",
        "body": (
            "Hi,\n\nAttached is the draft Q3 project report for the Northgate account. "
            "Could you review the budget section and send your sign-off by Friday so we can "
            "submit it to the client on Monday? Let me know if the numbers on page 3 look "
            "right to you - I want to double check the revised timeline before it goes out.\n\n"
            "Thanks,\nPriya"
        ),
        "received_at": _hours_ago(3),
        "is_read": False,
    },
    {
        "external_id": "demo-002",
        "sender_name": "Calendly Notifications",
        "sender_email": "notifications@calendly-invites.example",
        "recipient_email": "me@mailpilot.example",
        "subject": "Meeting confirmed: Product sync with Daniel Osei - Thu 10:00",
        "body": (
            "Your meeting 'Product sync' with Daniel Osei has been confirmed for "
            "Thursday at 10:00 AM (30 minutes). Location: Google Meet.\n\n"
            "Agenda: Review sprint priorities and blockers for the mobile release."
        ),
        "received_at": _hours_ago(5),
        "is_read": True,
    },
    {
        "external_id": "demo-003",
        "sender_name": "Marcus Webb",
        "sender_email": "marcus.webb@brightline-support.example",
        "recipient_email": "me@mailpilot.example",
        "subject": "Re: Login issue on staging environment",
        "body": (
            "Hi team,\n\nJust checking in - I still can't log into the staging environment "
            "since yesterday's deploy. I get a 500 error after entering my credentials. "
            "This is blocking QA for the release, so it would be great to get an update as "
            "soon as possible. Is anyone looking into this?\n\nThanks,\nMarcus"
        ),
        "received_at": _hours_ago(8),
        "is_read": False,
    },
    {
        "external_id": "demo-004",
        "sender_name": "Aiko Tanaka - Riverstone University",
        "sender_email": "a.tanaka@riverstone-university.example",
        "recipient_email": "me@mailpilot.example",
        "subject": "Guest lecture invitation - AI in Industry course",
        "body": (
            "Dear colleague,\n\nI hope this finds you well. I'm reaching out to ask whether "
            "you'd be willing to give a 45-minute guest lecture for our 'AI in Industry' "
            "course on the 12th of next month. Students would love to hear about real-world "
            "AI agent development. Please let me know if you're available and if you have "
            "any topic preference.\n\nBest regards,\nDr. Aiko Tanaka"
        ),
        "received_at": _days_ago(1, 2),
        "is_read": False,
    },
    {
        "external_id": "demo-005",
        "sender_name": "Nova Cloud Billing",
        "sender_email": "billing@novacloud-hosting.example",
        "recipient_email": "me@mailpilot.example",
        "subject": "Invoice #INV-88213 due in 5 days ($214.00)",
        "body": (
            "This is a reminder that invoice #INV-88213 for $214.00 is due on the 21st. "
            "Please make sure your payment method on file is up to date to avoid any "
            "service interruption. You can view the full invoice from your billing dashboard."
        ),
        "received_at": _days_ago(1, 6),
        "is_read": True,
    },
    {
        "external_id": "demo-006",
        "sender_name": "Leo Fischer",
        "sender_email": "leo.fischer@personal-mail.example",
        "recipient_email": "me@mailpilot.example",
        "subject": "Weekend hiking trip?",
        "body": (
            "Hey! A few of us are planning a hike up Bell Ridge this Saturday morning, "
            "weather permitting. Would you be up for joining? We're meeting at the trailhead "
            "at 8am. Let me know if you're in so I can get a headcount for carpooling."
        ),
        "received_at": _days_ago(1, 10),
        "is_read": False,
    },
    {
        "external_id": "demo-007",
        "sender_name": "TalentBridge Careers",
        "sender_email": "careers@talentbridge-jobs.example",
        "recipient_email": "me@mailpilot.example",
        "subject": "Your application for Senior AI Engineer - next steps",
        "body": (
            "Thank you for applying to the Senior AI Engineer role at Solace Robotics. "
            "We were impressed with your background and would like to schedule a technical "
            "interview. Could you share your availability for the week of the 24th? The "
            "interview would be approximately 60 minutes with two members of the engineering team."
        ),
        "received_at": _days_ago(2),
        "is_read": False,
    },
    {
        "external_id": "demo-008",
        "sender_name": "Horizon Retail",
        "sender_email": "deals@horizon-retail-newsletter.example",
        "recipient_email": "me@mailpilot.example",
        "subject": "48-hour flash sale: 30% off everything",
        "body": (
            "Our biggest sale of the season is here! For the next 48 hours, enjoy 30% off "
            "sitewide, including new arrivals. Use code FLASH30 at checkout. Shop now before "
            "it's gone!"
        ),
        "received_at": _days_ago(2, 4),
        "is_read": True,
    },
    {
        "external_id": "demo-009",
        "sender_name": "Sofia Delgado",
        "sender_email": "sofia.delgado@brightline-support.example",
        "recipient_email": "me@mailpilot.example",
        "subject": "Contract renewal - a few questions before we sign",
        "body": (
            "Hi,\n\nOur legal team reviewed the renewal contract you sent over and has a "
            "couple of questions before we can sign: 1) Can the auto-renewal clause be "
            "changed from 12 months to 6 months? 2) Is there flexibility on the payment "
            "terms (currently net-30, we'd prefer net-45)? We'd like to finalize this before "
            "the end of the month if possible.\n\nBest,\nSofia"
        ),
        "received_at": _days_ago(3),
        "is_read": False,
    },
    {
        "external_id": "demo-010",
        "sender_name": "Jonas Weber",
        "sender_email": "jonas.weber@skylinetravel.example",
        "recipient_email": "me@mailpilot.example",
        "subject": "Flight itinerary confirmed - Berlin conference trip",
        "body": (
            "Your flight itinerary is confirmed. Departure Tuesday 07:20 from Gate 14, "
            "returning Friday 19:45. Your hotel reservation at the Lindengarten Hotel is "
            "also confirmed for 3 nights. Let us know if you need to make any changes."
        ),
        "received_at": _days_ago(3, 5),
        "is_read": True,
    },
    {
        "external_id": "demo-011",
        "sender_name": "GitPipeline CI",
        "sender_email": "ci-bot@gitpipeline.example",
        "recipient_email": "me@mailpilot.example",
        "subject": "Build failed: main branch (mailpilot-ai #482)",
        "body": (
            "The build for commit a91f3c2 on branch 'main' failed during the test stage. "
            "3 tests failed in test_provider_router.py. View the full log in the pipeline dashboard."
        ),
        "received_at": _hours_ago(1),
        "is_read": False,
    },
    {
        "external_id": "demo-012",
        "sender_name": "Amara Chukwu",
        "sender_email": "amara.chukwu@northgate-consulting.example",
        "recipient_email": "me@mailpilot.example",
        "subject": "Quick question about the pricing tiers",
        "body": (
            "Hi, could you clarify whether the Pro tier includes the API access add-on, or "
            "is that billed separately? Trying to finalize our budget proposal internally "
            "this week."
        ),
        "received_at": _days_ago(4),
        "is_read": True,
    },
]


class LocalEmailProvider(EmailProvider):
    """Zero-configuration provider used by default so the app works immediately."""

    name = "local"

    def is_configured(self) -> bool:
        return True

    def fetch_messages(self, limit: int = 50) -> list[dict[str, Any]]:
        return DEMO_EMAILS[:limit]

    def send_message(self, *, to: str, subject: str, body: str, in_reply_to: str | None = None) -> dict[str, Any]:
        # The local provider simulates sending - nothing leaves the machine.
        # This lets the human-in-the-loop "Send" flow be tested end-to-end
        # without a real mailbox.
        return {
            "status": "simulated_sent",
            "to": to,
            "subject": subject,
            "note": "Local demo mode: no real email was sent. Configure Gmail to send real emails.",
        }

    def setup_instructions(self) -> str:
        return "No setup required - the local demo provider is active by default."
