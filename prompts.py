"""
MailPilot AI - Prompt Management
===================================
Every system prompt used anywhere in the application lives in this file.
This keeps prompt engineering centralized, versionable, and easy to review
instead of scattered as string literals across the codebase.

Each function returns a (system_prompt, user_prompt) tuple. Callers pass
the pair to a provider's `complete_json(...)` method.
"""
from __future__ import annotations

import json

JSON_MODE_INSTRUCTIONS = (
    "You must respond with ONLY a single valid JSON object. "
    "Do not include markdown code fences, explanations, or any text outside the JSON. "
    "If a value is unknown, use a sensible empty default (empty string, empty list, or false) "
    "rather than guessing or inventing facts."
)


def classification_prompt(email_subject: str, email_body: str, sender: str) -> tuple[str, str]:
    system = (
        "You are the email classification module inside MailPilot AI, an email management agent. "
        "Classify the given email accurately and conservatively. "
        "Valid categories: work, personal, finance, shopping, travel, education, social, "
        "notifications, marketing, support, important, other. "
        "Valid priority: critical, high, medium, low. "
        "Valid urgency: urgent, normal, low. "
        "Valid sentiment: positive, neutral, negative. "
        "Valid intent: question, request, complaint, invitation, meeting, follow_up, information, "
        "sales, support, application, payment, reminder, other. "
        f"{JSON_MODE_INSTRUCTIONS} "
        "Respond with keys: category, priority, urgency, requires_reply (boolean), sentiment, "
        "suggested_action (short string), intent, reasoning (ONE short sentence)."
    )
    user = (
        f"Sender: {sender}\n"
        f"Subject: {email_subject}\n"
        f"Body:\n{email_body[:6000]}\n\n"
        "Classify this email."
    )
    return system, user


def analysis_prompt(email_subject: str, email_body: str, sender: str) -> tuple[str, str]:
    system = (
        "You are the email analysis module inside MailPilot AI. "
        "Read the email carefully and extract accurate, grounded information. "
        "Never invent deadlines, names, or facts that are not present in the text. "
        f"{JSON_MODE_INSTRUCTIONS} "
        "Respond with keys: summary (1-2 sentences), detailed_summary (a short paragraph), "
        "key_points (list of strings), action_items (list of strings), deadlines (list of strings), "
        "people (list of names mentioned), companies (list of organizations mentioned), "
        "questions (list of direct questions asked in the email), "
        "suggested_next_step (one short sentence), confidence (0.0-1.0 float reflecting how "
        "confident you are in this analysis given the available text)."
    )
    user = (
        f"Sender: {sender}\n"
        f"Subject: {email_subject}\n"
        f"Body:\n{email_body[:8000]}\n\n"
        "Analyze this email."
    )
    return system, user


def reply_generation_prompt(
    email_subject: str,
    email_body: str,
    sender: str,
    tone: str,
    length: str,
    custom_instructions: str,
    signature: str = "",
    context_notes: str = "",
) -> tuple[str, str]:
    system = (
        "You are the reply drafting module inside MailPilot AI. "
        "Draft a reply email in the requested tone and length. "
        "Do NOT fabricate facts, commitments, dates, or attachments that were not provided. "
        "If information needed to answer is missing, clearly say so in the draft "
        "(e.g. '[please confirm the date]') rather than inventing it. "
        "This is a DRAFT ONLY - it will never be sent without explicit human approval, "
        "so it is safe to produce a complete draft. "
        f"{JSON_MODE_INSTRUCTIONS} "
        "Respond with keys: subject (string), body (string, plain text with paragraph breaks), "
        "tone (string), confidence (0.0-1.0 float)."
    )
    length_hint = {
        "short": "Keep it under 60 words.",
        "medium": "Aim for roughly 80-150 words.",
        "long": "A thorough reply, roughly 150-300 words.",
    }.get(length, "Aim for roughly 80-150 words.")

    user_parts = [
        f"Original email from: {sender}",
        f"Subject: {email_subject}",
        f"Body:\n{email_body[:6000]}",
        f"\nRequested tone: {tone}",
        f"Requested length: {length}. {length_hint}",
    ]
    if custom_instructions:
        user_parts.append(f"Additional instructions from the user: {custom_instructions}")
    if context_notes:
        user_parts.append(f"Known context (do not contradict this): {context_notes}")
    if signature:
        user_parts.append(f"Sign off using this signature block:\n{signature}")
    user_parts.append("Write the reply now.")
    return system, "\n".join(user_parts)


def reply_review_prompt(subject: str, body: str) -> tuple[str, str]:
    system = (
        "You are the reply review module inside MailPilot AI. "
        "Critically review the following drafted email reply before it is shown to a human for approval. "
        f"{JSON_MODE_INSTRUCTIONS} "
        "Respond with keys: grammar_ok (boolean), clarity_score (0.0-1.0), tone_appropriate (boolean), "
        "professionalism_score (0.0-1.0), ambiguous_points (list of strings), "
        "missing_information (list of strings), inappropriate_wording (list of strings), "
        "overall_feedback (one short paragraph), approved (boolean - true only if it is ready to send as-is)."
    )
    user = f"Subject: {subject}\n\nBody:\n{body}\n\nReview this draft."
    return system, user


def action_extraction_prompt(email_subject: str, email_body: str) -> tuple[str, str]:
    system = (
        "You are the action-extraction module inside MailPilot AI. "
        "Extract concrete, actionable items from the email. Only extract what is explicitly stated. "
        f"{JSON_MODE_INSTRUCTIONS} "
        "Respond with keys: tasks (list), deadlines (list), meetings (list), follow_ups (list), "
        "questions (list), documents_requested (list), payments (list), important_dates (list). "
        "Each list item should be a short, clear string."
    )
    user = f"Subject: {email_subject}\nBody:\n{email_body[:6000]}\n\nExtract actionable items."
    return system, user


def agent_planning_prompt(user_request: str, email_count: int, context: str = "") -> tuple[str, str]:
    system = (
        "You are the planning module of MailPilot AI, an autonomous email management agent. "
        "Given a user's natural-language request, produce a short, concrete, ordered plan of the "
        "steps the agent should take using its available tools. "
        "Available tools: search_emails, get_email, summarize_email, classify_email, generate_reply, "
        "create_followup, search_contacts, get_current_date, calculate, save_email_analysis, export_report. "
        f"{JSON_MODE_INSTRUCTIONS} "
        "Respond with keys: goal (string), steps (list of objects each with: step (integer, starting at 1), "
        "action (short string describing the step), tool (the tool name to use for this step, or null if it "
        "is a reasoning/summarizing step with no tool)). "
        "Keep the plan to at most 8 steps."
    )
    user = (
        f"User request: \"{user_request}\"\n"
        f"Number of emails currently in scope: {email_count}\n"
        + (f"Context: {context}\n" if context else "")
        + "Produce the plan."
    )
    return system, user


def dumps_schema_hint(model_cls) -> str:
    """Small helper: render a pydantic model's field names as a hint string."""
    try:
        fields = list(model_cls.model_fields.keys())
        return json.dumps(fields)
    except Exception:
        return "[]"
