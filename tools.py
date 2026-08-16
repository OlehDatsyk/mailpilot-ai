"""
MailPilot AI - Tool Registry
==============================
Declares every tool available to the agent, in a provider-agnostic schema
(name, description, parameters). email_agent.py uses this registry to
decide which tool to call for a given plan step, and to enforce the
MAX_TOOL_CALLS safety limit. The registry also gives the frontend/API a
place to list "what the agent can do" (see GET /api/tools, used by About).
"""
from __future__ import annotations

from typing import Any, Callable

from sqlalchemy.orm import Session

import email_tools

# ---------------------------------------------------------------------------
# Tool schema definitions (name -> metadata). Mirrors the OpenAI/Anthropic
# "function calling" shape so it can be handed directly to a provider SDK
# in the future if native tool-calling is added.
# ---------------------------------------------------------------------------
TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "search_emails",
        "description": "Search stored emails by sender, subject, category, priority, keyword, read state, or reply status.",
        "parameters": {
            "query": "string, optional free-text search across subject/body",
            "sender": "string, optional",
            "category": "string, optional",
            "priority": "string, optional",
            "is_read": "boolean, optional",
            "requires_reply": "boolean, optional",
            "limit": "integer, optional, default 20",
        },
    },
    {
        "name": "get_email",
        "description": "Retrieve a single email by its ID.",
        "parameters": {"email_id": "string, required"},
    },
    {
        "name": "classify_email",
        "description": "Classify an email's category, priority, urgency, sentiment, and intent using AI.",
        "parameters": {"email_id": "string, required"},
    },
    {
        "name": "summarize_email",
        "description": "Produce a structured AI summary/analysis of an email (key points, action items, deadlines).",
        "parameters": {"email_id": "string, required"},
    },
    {
        "name": "generate_reply",
        "description": "Generate a draft reply to an email. Never sends automatically.",
        "parameters": {
            "email_id": "string, required",
            "tone": "string, optional",
            "length": "string, optional",
            "custom_instructions": "string, optional",
        },
    },
    {
        "name": "create_followup",
        "description": "Create a follow-up task, optionally linked to an email.",
        "parameters": {
            "title": "string, required",
            "description": "string, optional",
            "due_date": "string, optional",
            "priority": "string, optional",
            "email_id": "string, optional",
        },
    },
    {
        "name": "search_contacts",
        "description": "Search known contacts (senders) seen in the inbox.",
        "parameters": {"query": "string, optional"},
    },
    {
        "name": "get_current_date",
        "description": "Return the current date/time, useful for resolving relative deadlines.",
        "parameters": {},
    },
    {
        "name": "calculate",
        "description": "Safely evaluate a basic arithmetic expression.",
        "parameters": {"expression": "string, required"},
    },
    {
        "name": "save_email_analysis",
        "description": "Persist ad-hoc analysis notes about an email.",
        "parameters": {"email_id": "string, required", "notes": "object, required"},
    },
    {
        "name": "export_report",
        "description": "Export the current email set as a markdown/html/txt/json report.",
        "parameters": {"format": "string, optional", "email_ids": "array of strings, optional"},
    },
    {
        "name": "extract_actions",
        "description": "Extract concrete tasks, deadlines, meetings, and questions from an email.",
        "parameters": {"email_id": "string, required"},
    },
]

TOOL_NAMES = {t["name"] for t in TOOL_DEFINITIONS}


def dispatch(db: Session, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Execute a tool by name with the given arguments. Raises ValueError if unknown."""
    args = args or {}
    handlers: dict[str, Callable[..., dict[str, Any]]] = {
        "search_emails": lambda: email_tools.search_emails(db, **args),
        "get_email": lambda: email_tools.get_email(db, args["email_id"]),
        "classify_email": lambda: email_tools.classify_email(db, args["email_id"]),
        "summarize_email": lambda: email_tools.summarize_email(db, args["email_id"]),
        "generate_reply": lambda: email_tools.generate_reply(
            db, args["email_id"], tone=args.get("tone", "professional"),
            length=args.get("length", "medium"), custom_instructions=args.get("custom_instructions", ""),
        ),
        "create_followup": lambda: email_tools.create_followup(
            db, title=args.get("title", "Follow up"), description=args.get("description", ""),
            due_date=args.get("due_date", ""), priority=args.get("priority", "medium"),
            email_id=args.get("email_id"),
        ),
        "search_contacts": lambda: email_tools.search_contacts(db, args.get("query", "")),
        "get_current_date": lambda: email_tools.get_current_date(),
        "calculate": lambda: email_tools.calculate(args.get("expression", "")),
        "save_email_analysis": lambda: email_tools.save_email_analysis(db, args["email_id"], args.get("notes", {})),
        "export_report": lambda: email_tools.export_report(db, args.get("format", "markdown"), args.get("email_ids")),
        "extract_actions": lambda: email_tools.extract_actions(db, args["email_id"]),
    }
    if tool_name not in handlers:
        raise ValueError(f"Unknown tool: {tool_name}")
    return handlers[tool_name]()
