"""
MailPilot AI - Email Tool Implementations
============================================
Concrete implementations of every tool the agent can call. These operate
directly on the database (which is populated by whichever EmailProvider is
active) so the agent's tool layer never needs to know whether the data
originally came from the local demo provider or Gmail.

Every function returns a plain JSON-serializable dict so results can be
logged in AgentExecution.steps and returned directly to the frontend.
"""
from __future__ import annotations

import ast
import datetime
import operator
import os
from typing import Any, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

import models
from prompts import action_extraction_prompt, analysis_prompt, classification_prompt, reply_generation_prompt
from provider_router import get_router
from schemas import EmailAnalysisResult, EmailClassification, ExtractedActions, ReplyDraft


def _utc_now() -> datetime.datetime:
    """Naive UTC "now", as the deprecated datetime.utcnow() returned."""
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# search_emails
# ---------------------------------------------------------------------------
def search_emails(
    db: Session,
    *,
    query: Optional[str] = None,
    sender: Optional[str] = None,
    recipient: Optional[str] = None,
    subject: Optional[str] = None,
    category: Optional[str] = None,
    priority: Optional[str] = None,
    is_read: Optional[bool] = None,
    requires_reply: Optional[bool] = None,
    is_answered: Optional[bool] = None,
    is_archived: Optional[bool] = False,
    limit: int = 20,
) -> dict[str, Any]:
    q = db.query(models.Email)
    if is_archived is not None:
        q = q.filter(models.Email.is_archived == is_archived)
    if query:
        like = f"%{query}%"
        q = q.filter(or_(models.Email.subject.ilike(like), models.Email.body.ilike(like)))
    if sender:
        q = q.filter(or_(models.Email.sender_email.ilike(f"%{sender}%"), models.Email.sender_name.ilike(f"%{sender}%")))
    if recipient:
        q = q.filter(models.Email.recipient_email.ilike(f"%{recipient}%"))
    if subject:
        q = q.filter(models.Email.subject.ilike(f"%{subject}%"))
    if category:
        q = q.filter(models.Email.category == category)
    if priority:
        q = q.filter(models.Email.priority == priority)
    if is_read is not None:
        q = q.filter(models.Email.is_read == is_read)
    if requires_reply is not None:
        q = q.filter(models.Email.requires_reply == requires_reply)
    if is_answered is not None:
        q = q.filter(models.Email.is_answered == is_answered)

    results = q.order_by(models.Email.received_at.desc()).limit(min(limit, 100)).all()
    return {"count": len(results), "emails": [e.to_dict() for e in results]}


# ---------------------------------------------------------------------------
# get_email
# ---------------------------------------------------------------------------
def get_email(db: Session, email_id: str) -> dict[str, Any]:
    email = db.get(models.Email, email_id)
    if not email:
        return {"error": "Email not found"}
    return email.to_dict()


# ---------------------------------------------------------------------------
# classify_email
# ---------------------------------------------------------------------------
def classify_email(db: Session, email_id: str) -> dict[str, Any]:
    email = db.get(models.Email, email_id)
    if not email:
        return {"error": "Email not found"}

    router = get_router()
    system, user = classification_prompt(email.subject, email.body, email.sender_email)
    result = router.run_json_task("classification", system, user, db_session=db)
    if not result.success:
        return {"error": result.error}

    try:
        classification = EmailClassification(**result.data)
    except Exception:
        classification = EmailClassification()

    email.category = classification.category
    email.priority = classification.priority
    email.urgency = classification.urgency
    email.requires_reply = classification.requires_reply
    email.sentiment = classification.sentiment
    email.intent = classification.intent
    email.ai_processed = True
    email.ai_provider_used = result.provider
    db.commit()

    return {
        "email_id": email_id,
        "classification": classification.model_dump(),
        "provider": result.provider,
        "fallback_used": result.fallback_used,
    }


# ---------------------------------------------------------------------------
# summarize_email / analyze
# ---------------------------------------------------------------------------
def summarize_email(db: Session, email_id: str) -> dict[str, Any]:
    email = db.get(models.Email, email_id)
    if not email:
        return {"error": "Email not found"}

    router = get_router()
    system, user = analysis_prompt(email.subject, email.body, email.sender_email)
    result = router.run_json_task("analysis", system, user, db_session=db)
    if not result.success:
        return {"error": result.error}

    try:
        analysis = EmailAnalysisResult(**result.data)
    except Exception:
        analysis = EmailAnalysisResult()

    record = models.EmailAnalysis(
        email_id=email_id,
        summary=analysis.summary,
        detailed_summary=analysis.detailed_summary,
        key_points=analysis.key_points,
        action_items=analysis.action_items,
        deadlines=analysis.deadlines,
        people=analysis.people,
        companies=analysis.companies,
        questions=analysis.questions,
        suggested_next_step=analysis.suggested_next_step,
        provider_used=result.provider,
        model_used=result.model,
        confidence=analysis.confidence,
    )
    db.add(record)
    email.ai_processed = True
    email.ai_provider_used = result.provider
    db.commit()
    db.refresh(record)

    return {"email_id": email_id, "analysis": record.to_dict(), "provider": result.provider, "fallback_used": result.fallback_used}


# ---------------------------------------------------------------------------
# generate_reply
# ---------------------------------------------------------------------------
def generate_reply(
    db: Session,
    email_id: str,
    *,
    tone: str = "professional",
    length: str = "medium",
    custom_instructions: str = "",
) -> dict[str, Any]:
    email = db.get(models.Email, email_id)
    if not email:
        return {"error": "Email not found"}

    signature = get_preference(db, "signature", "")
    router = get_router()
    system, user = reply_generation_prompt(
        email.subject, email.body, email.sender_email, tone, length, custom_instructions, signature=signature,
    )
    result = router.run_json_task("reply_generation", system, user, db_session=db, max_tokens=1500)
    if not result.success:
        return {"error": result.error}

    try:
        draft = ReplyDraft(**result.data)
    except Exception:
        draft = ReplyDraft(subject=f"Re: {email.subject}", body="")

    record = models.DraftReply(
        email_id=email_id,
        subject=draft.subject or f"Re: {email.subject}",
        body=draft.body,
        tone=tone,
        length=length,
        custom_instructions=custom_instructions,
        confidence=draft.confidence,
        provider_used=result.provider,
        model_used=result.model,
        status="draft",
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {"draft": record.to_dict(), "provider": result.provider, "fallback_used": result.fallback_used}


# ---------------------------------------------------------------------------
# create_followup
# ---------------------------------------------------------------------------
def create_followup(
    db: Session,
    *,
    title: str,
    description: str = "",
    due_date: str = "",
    priority: str = "medium",
    email_id: Optional[str] = None,
) -> dict[str, Any]:
    task = models.Task(
        title=title, description=description, due_date=due_date, priority=priority, email_id=email_id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return {"task": task.to_dict()}


# ---------------------------------------------------------------------------
# search_contacts
# ---------------------------------------------------------------------------
def search_contacts(db: Session, query: str = "") -> dict[str, Any]:
    q = db.query(models.Email.sender_name, models.Email.sender_email).distinct()
    if query:
        like = f"%{query}%"
        q = q.filter(or_(models.Email.sender_name.ilike(like), models.Email.sender_email.ilike(like)))
    rows = q.limit(25).all()
    contacts = [{"name": r[0], "email": r[1]} for r in rows]
    return {"count": len(contacts), "contacts": contacts}


# ---------------------------------------------------------------------------
# get_current_date
# ---------------------------------------------------------------------------
def get_current_date() -> dict[str, Any]:
    now = _utc_now()
    return {"iso_date": now.date().isoformat(), "iso_datetime": now.isoformat(), "weekday": now.strftime("%A")}


# ---------------------------------------------------------------------------
# calculate - safe arithmetic evaluator (no eval())
# ---------------------------------------------------------------------------
_ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
    ast.Mod: operator.mod,
}


def _safe_eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPERATORS:
        return _ALLOWED_OPERATORS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPERATORS:
        return _ALLOWED_OPERATORS[type(node.op)](_safe_eval(node.operand))
    raise ValueError("Unsupported expression")


def calculate(expression: str) -> dict[str, Any]:
    try:
        tree = ast.parse(expression, mode="eval")
        value = _safe_eval(tree.body)
        return {"expression": expression, "result": value}
    except Exception:
        return {"expression": expression, "error": "Could not evaluate expression"}


# ---------------------------------------------------------------------------
# save_email_analysis - explicit persistence tool (used by the agent when it
# wants to save intermediate findings that are not a full analysis record)
# ---------------------------------------------------------------------------
def save_email_analysis(db: Session, email_id: str, notes: dict) -> dict[str, Any]:
    email = db.get(models.Email, email_id)
    if not email:
        return {"error": "Email not found"}
    record = models.EmailAnalysis(
        email_id=email_id,
        summary=notes.get("summary", ""),
        detailed_summary=notes.get("detailed_summary", ""),
        key_points=notes.get("key_points", []),
        action_items=notes.get("action_items", []),
        deadlines=notes.get("deadlines", []),
        people=notes.get("people", []),
        companies=notes.get("companies", []),
        questions=notes.get("questions", []),
        suggested_next_step=notes.get("suggested_next_step", ""),
        provider_used=notes.get("provider_used", "agent"),
        confidence=notes.get("confidence", 0.0),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {"saved": True, "analysis": record.to_dict()}


# ---------------------------------------------------------------------------
# export_report
# ---------------------------------------------------------------------------
def export_report(db: Session, fmt: str = "markdown", email_ids: Optional[list[str]] = None) -> dict[str, Any]:
    q = db.query(models.Email)
    if email_ids:
        q = q.filter(models.Email.id.in_(email_ids))
    emails = q.order_by(models.Email.received_at.desc()).all()

    if fmt == "json":
        import json
        content = json.dumps([e.to_dict() for e in emails], indent=2, default=str)
    elif fmt == "html":
        rows = "".join(
            f"<tr><td>{e.sender_email}</td><td>{e.subject}</td><td>{e.category}</td>"
            f"<td>{e.priority}</td><td>{e.received_at}</td></tr>" for e in emails
        )
        content = (
            "<html><head><title>MailPilot AI Report</title></head><body>"
            "<h1>MailPilot AI - Email Report</h1>"
            "<table border='1' cellpadding='6'><tr><th>Sender</th><th>Subject</th>"
            f"<th>Category</th><th>Priority</th><th>Date</th></tr>{rows}</table></body></html>"
        )
    elif fmt == "txt":
        lines = [f"{e.received_at} | {e.sender_email} | {e.subject} | {e.category} | {e.priority}" for e in emails]
        content = "\n".join(lines)
    else:  # markdown
        lines = ["# MailPilot AI - Email Report", ""]
        lines.append("| Sender | Subject | Category | Priority | Date |")
        lines.append("|---|---|---|---|---|")
        for e in emails:
            lines.append(f"| {e.sender_email} | {e.subject} | {e.category} | {e.priority} | {e.received_at} |")
        content = "\n".join(lines)

    os.makedirs("data/exports", exist_ok=True)
    ext = {"markdown": "md", "html": "html", "txt": "txt", "json": "json"}.get(fmt, "md")
    filename = f"data/exports/mailpilot_report_{_utc_now().strftime('%Y%m%d_%H%M%S')}.{ext}"
    with open(filename, "w", encoding="utf-8") as fh:
        fh.write(content)

    return {"format": fmt, "path": filename, "email_count": len(emails), "content": content}


# ---------------------------------------------------------------------------
# extract_actions (used by the agent's ANALYZE step)
# ---------------------------------------------------------------------------
def extract_actions(db: Session, email_id: str) -> dict[str, Any]:
    email = db.get(models.Email, email_id)
    if not email:
        return {"error": "Email not found"}
    router = get_router()
    system, user = action_extraction_prompt(email.subject, email.body)
    result = router.run_json_task("action_extraction", system, user, db_session=db)
    if not result.success:
        return {"error": result.error}
    try:
        actions = ExtractedActions(**result.data)
    except Exception:
        actions = ExtractedActions()
    return {"email_id": email_id, "actions": actions.model_dump(), "provider": result.provider}


# ---------------------------------------------------------------------------
# Preferences helper (used by memory.py too, kept here to avoid an import cycle)
# ---------------------------------------------------------------------------
def get_preference(db: Session, key: str, default: str = "") -> str:
    pref = db.get(models.UserPreference, key)
    return pref.value if pref else default
