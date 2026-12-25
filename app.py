"""
MailPilot AI - FastAPI Application
=====================================
Main entry point. Exposes the REST API consumed by the vanilla JS
frontend, serves the frontend itself, and wires together the database,
AI provider router, email provider, agent, and tools.

Run locally with:
    uvicorn app:app --host 127.0.0.1 --port 8000 --reload

In production (Render/Railway):
    uvicorn app:app --host 0.0.0.0 --port $PORT
"""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session

import email_tools
import memory
import models
import tools as tool_registry
from config import get_settings
from database import get_db, init_db
from email_agent import EmailAgent
from email_provider import EmailProviderError
from gmail_provider import GmailProvider
from local_email_provider import DEMO_EMAILS, LocalEmailProvider
from provider_router import get_router
from schemas import (
    AgentRunRequest,
    AnalyzeRequest,
    ClassifyRequest,
    DraftCreateRequest,
    DraftUpdateRequest,
    EmailUpdateRequest,
    ExportRequest,
    ImproveReplyRequest,
    ReplyRequest,
    ReviewReplyRequest,
    SendDraftRequest,
    SettingsUpdateRequest,
    TaskCreateRequest,
    TaskUpdateRequest,
)

# ---------------------------------------------------------------------------
# Logging - structured, and explicitly never logs secrets.
# ---------------------------------------------------------------------------
settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("mailpilot.app")

@asynccontextmanager
async def lifespan(_app: FastAPI):
    on_startup()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="MailPilot AI",
    description="An AI-powered email agent that classifies, analyzes, summarizes, and drafts replies to email.",
    version=settings.app_version,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if not settings.is_production else [],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    start = time.monotonic()
    response = await call_next(request)
    duration_ms = int((time.monotonic() - start) * 1000)
    logger.info("%s %s -> %s (%dms)", request.method, request.url.path, response.status_code, duration_ms)
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    # Never leak internal error detail (which could include stack traces or
    # provider error text) to the client - log it server-side instead.
    logger.error("Unhandled exception on %s %s: %s", request.method, request.url.path, exc, exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "An unexpected server error occurred."})


# ---------------------------------------------------------------------------
# Startup: create tables + seed demo data
# ---------------------------------------------------------------------------
def on_startup() -> None:
    init_db()
    if settings.email_provider == "local":
        _seed_demo_data()
    logger.info("MailPilot AI started. Email provider=%s", settings.email_provider)


def _seed_demo_data() -> None:
    from database import db_session

    with db_session() as db:
        existing = db.query(func.count(models.Email.id)).scalar()
        if existing and existing > 0:
            return
        provider = LocalEmailProvider()
        for raw in provider.fetch_messages(limit=100):
            email = models.Email(
                external_id=raw["external_id"],
                source="local",
                sender_name=raw.get("sender_name", ""),
                sender_email=raw.get("sender_email", ""),
                recipient_email=raw.get("recipient_email", ""),
                subject=raw.get("subject", ""),
                body=raw.get("body", ""),
                snippet=raw.get("body", "")[:180],
                received_at=raw.get("received_at"),
                is_read=raw.get("is_read", False),
            )
            db.add(email)
        logger.info("Seeded %d demo emails.", len(DEMO_EMAILS))


# ===========================================================================
# Health & Providers
# ===========================================================================
@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    try:
        db.query(func.count(models.Email.id)).scalar()
        db_status = "connected"
    except Exception:
        db_status = "error"
    return {
        "status": "ok",
        "application": settings.app_name,
        "version": settings.app_version,
        "database": db_status,
        "email_provider": settings.email_provider,
        "ai_providers": settings.masked_status(),
    }


@app.get("/api/providers")
def list_providers():
    router = get_router()
    return {
        "providers": settings.masked_status(),
        "primary": settings.primary_ai_provider,
        "fallback": settings.fallback_ai_provider,
        "secondary_fallback": settings.secondary_fallback_ai_provider,
        "configured": router.configured_providers(),
        "preferred": router.user_preferred_provider,
        "task_routing": {
            "classification": settings.task_provider_classification,
            "analysis": settings.task_provider_analysis,
            "reply_generation": settings.task_provider_reply_generation,
            "reply_review": settings.task_provider_reply_review,
            "planning": settings.task_provider_planning,
        },
    }


@app.get("/api/tools")
def list_tools():
    return {"tools": tool_registry.TOOL_DEFINITIONS}


# ===========================================================================
# Emails
# ===========================================================================
@app.get("/api/emails")
def get_emails(
    query: Optional[str] = None,
    sender: Optional[str] = None,
    category: Optional[str] = None,
    priority: Optional[str] = None,
    is_read: Optional[bool] = None,
    requires_reply: Optional[bool] = None,
    is_archived: Optional[bool] = False,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    return email_tools.search_emails(
        db, query=query, sender=sender, category=category, priority=priority,
        is_read=is_read, requires_reply=requires_reply, is_archived=is_archived, limit=limit,
    )


@app.get("/api/emails/{email_id}")
def get_email(email_id: str, db: Session = Depends(get_db)):
    result = email_tools.get_email(db, email_id)
    if "error" in result:
        raise HTTPException(404, result["error"])
    return result


@app.patch("/api/emails/{email_id}")
def update_email(email_id: str, payload: EmailUpdateRequest, db: Session = Depends(get_db)):
    email = db.get(models.Email, email_id)
    if not email:
        raise HTTPException(404, "Email not found")
    for field_name, value in payload.model_dump(exclude_unset=True).items():
        setattr(email, field_name, value)
    db.commit()
    return email.to_dict()


@app.get("/api/emails/{email_id}/analyses")
def get_email_analyses(email_id: str, db: Session = Depends(get_db)):
    rows = (
        db.query(models.EmailAnalysis)
        .filter(models.EmailAnalysis.email_id == email_id)
        .order_by(models.EmailAnalysis.created_at.desc())
        .all()
    )
    return {"analyses": [r.to_dict() for r in rows]}


@app.get("/api/emails/{email_id}/drafts")
def get_email_drafts(email_id: str, db: Session = Depends(get_db)):
    rows = (
        db.query(models.DraftReply)
        .filter(models.DraftReply.email_id == email_id)
        .order_by(models.DraftReply.created_at.desc())
        .all()
    )
    return {"drafts": [r.to_dict() for r in rows]}


@app.post("/api/emails/classify")
def classify_email(payload: ClassifyRequest, db: Session = Depends(get_db)):
    result = email_tools.classify_email(db, payload.email_id)
    if "error" in result:
        raise HTTPException(502, result["error"])
    return result


@app.post("/api/emails/analyze")
def analyze_email(payload: AnalyzeRequest, db: Session = Depends(get_db)):
    result = email_tools.summarize_email(db, payload.email_id)
    if "error" in result:
        raise HTTPException(502, result["error"])
    return result


@app.post("/api/emails/extract-actions")
def extract_actions(payload: AnalyzeRequest, db: Session = Depends(get_db)):
    result = email_tools.extract_actions(db, payload.email_id)
    if "error" in result:
        raise HTTPException(502, result["error"])
    return result


@app.post("/api/emails/reply")
def generate_reply(payload: ReplyRequest, db: Session = Depends(get_db)):
    result = email_tools.generate_reply(
        db, payload.email_id, tone=payload.tone, length=payload.length,
        custom_instructions=payload.custom_instructions,
    )
    if "error" in result:
        raise HTTPException(502, result["error"])
    return result


@app.post("/api/emails/review-reply")
def review_reply(payload: ReviewReplyRequest, db: Session = Depends(get_db)):
    from prompts import reply_review_prompt
    from schemas import ReplyReview

    subject, body = payload.subject or "", payload.body or ""
    if payload.draft_id:
        draft = db.get(models.DraftReply, payload.draft_id)
        if not draft:
            raise HTTPException(404, "Draft not found")
        subject, body = draft.subject, draft.body

    if not body:
        raise HTTPException(400, "No draft content to review")

    router = get_router()
    system, user = reply_review_prompt(subject, body)
    result = router.run_json_task("reply_review", system, user, db_session=db)
    if not result.success:
        raise HTTPException(502, result.error)
    try:
        review = ReplyReview(**result.data)
    except Exception:
        review = ReplyReview()

    if payload.draft_id:
        draft = db.get(models.DraftReply, payload.draft_id)
        draft.review_feedback = review.model_dump()
        db.commit()

    return {"review": review.model_dump(), "provider": result.provider, "fallback_used": result.fallback_used}


# ===========================================================================
# Agent
# ===========================================================================
@app.post("/api/agent/run")
def run_agent(payload: AgentRunRequest, db: Session = Depends(get_db)):
    agent = EmailAgent(db)
    return agent.run(payload.request, email_ids=payload.email_ids, max_emails=payload.max_emails)


@app.get("/api/agent/executions")
def list_agent_executions(limit: int = 20, db: Session = Depends(get_db)):
    rows = db.query(models.AgentExecution).order_by(models.AgentExecution.created_at.desc()).limit(limit).all()
    return {"executions": [r.to_dict() for r in rows]}


@app.get("/api/agent/executions/{execution_id}")
def get_agent_execution(execution_id: str, db: Session = Depends(get_db)):
    row = db.get(models.AgentExecution, execution_id)
    if not row:
        raise HTTPException(404, "Execution not found")
    return row.to_dict()


# ===========================================================================
# Drafts
# ===========================================================================
@app.get("/api/drafts")
def list_drafts(status: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(models.DraftReply)
    if status:
        q = q.filter(models.DraftReply.status == status)
    rows = q.order_by(models.DraftReply.created_at.desc()).all()
    return {"drafts": [r.to_dict() for r in rows]}


@app.post("/api/drafts")
def create_draft(payload: DraftCreateRequest, db: Session = Depends(get_db)):
    email = db.get(models.Email, payload.email_id)
    if not email:
        raise HTTPException(404, "Email not found")
    draft = models.DraftReply(
        email_id=payload.email_id,
        subject=payload.subject or f"Re: {email.subject}",
        body=payload.body,
        tone=payload.tone,
        length=payload.length,
        status="draft",
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return draft.to_dict()


@app.get("/api/drafts/{draft_id}")
def get_draft(draft_id: str, db: Session = Depends(get_db)):
    draft = db.get(models.DraftReply, draft_id)
    if not draft:
        raise HTTPException(404, "Draft not found")
    return draft.to_dict()


@app.patch("/api/drafts/{draft_id}")
def update_draft(draft_id: str, payload: DraftUpdateRequest, db: Session = Depends(get_db)):
    draft = db.get(models.DraftReply, draft_id)
    if not draft:
        raise HTTPException(404, "Draft not found")
    if payload.subject is not None:
        draft.subject = payload.subject
    if payload.body is not None:
        draft.body = payload.body
    if payload.status is not None:
        draft.status = payload.status
    db.commit()
    db.refresh(draft)
    return draft.to_dict()


@app.delete("/api/drafts/{draft_id}")
def delete_draft(draft_id: str, db: Session = Depends(get_db)):
    draft = db.get(models.DraftReply, draft_id)
    if not draft:
        raise HTTPException(404, "Draft not found")
    db.delete(draft)
    db.commit()
    return {"deleted": True, "id": draft_id}


@app.post("/api/drafts/{draft_id}/improve")
def improve_draft(draft_id: str, payload: ImproveReplyRequest, db: Session = Depends(get_db)):
    from prompts import reply_generation_prompt

    draft = db.get(models.DraftReply, draft_id)
    if not draft:
        raise HTTPException(404, "Draft not found")
    email = db.get(models.Email, draft.email_id)
    if not email:
        raise HTTPException(404, "Related email not found")

    instruction_map = {
        "regenerate": "Write a fresh draft from scratch.",
        "improve": "Improve clarity, grammar, and professionalism while keeping the same meaning.",
        "shorten": "Make this significantly shorter and more concise while preserving key information.",
        "expand": "Expand this with more helpful detail and context, while staying accurate.",
        "more_professional": "Rewrite in a more formal, professional register.",
        "friendlier": "Rewrite in a warmer, friendlier register while staying professional.",
    }
    base_instruction = instruction_map.get(payload.action, "Improve this draft.")
    combined_instructions = f"{base_instruction} Current draft:\n{draft.body}\n\n{payload.custom_instructions}".strip()

    router = get_router()
    system, user = reply_generation_prompt(
        email.subject, email.body, email.sender_email, draft.tone, draft.length, combined_instructions,
        signature=memory.get(db, "signature", ""),
    )
    result = router.run_json_task("reply_generation", system, user, db_session=db, max_tokens=1500)
    if not result.success:
        raise HTTPException(502, result.error)

    from schemas import ReplyDraft
    try:
        new_draft = ReplyDraft(**result.data)
    except Exception:
        raise HTTPException(502, "AI returned an unreadable draft")

    draft.subject = new_draft.subject or draft.subject
    draft.body = new_draft.body
    draft.confidence = new_draft.confidence
    draft.provider_used = result.provider
    db.commit()
    db.refresh(draft)
    return {"draft": draft.to_dict(), "provider": result.provider, "fallback_used": result.fallback_used}


@app.post("/api/drafts/{draft_id}/send")
def send_draft(draft_id: str, payload: SendDraftRequest, db: Session = Depends(get_db)):
    """
    Human-in-the-loop gate: this endpoint will refuse to send unless the
    caller explicitly passes confirm=true. This is the ONLY path in the
    application capable of sending an email.
    """
    if not payload.confirm:
        raise HTTPException(400, "Sending requires explicit confirmation (confirm=true).")

    draft = db.get(models.DraftReply, draft_id)
    if not draft:
        raise HTTPException(404, "Draft not found")
    email = db.get(models.Email, draft.email_id)
    if not email:
        raise HTTPException(404, "Related email not found")

    if settings.email_provider == "gmail":
        provider = GmailProvider()
    else:
        provider = LocalEmailProvider()

    if not provider.is_configured():
        raise HTTPException(
            409,
            f"The '{settings.email_provider}' email provider is not configured yet. {provider.setup_instructions()}",
        )

    try:
        send_result = provider.send_message(to=email.sender_email, subject=draft.subject, body=draft.body)
    except EmailProviderError as exc:
        raise HTTPException(502, str(exc))

    draft.status = "sent"
    email.is_answered = True
    db.commit()
    return {"sent": True, "result": send_result, "draft": draft.to_dict()}


# ===========================================================================
# Tasks
# ===========================================================================
@app.get("/api/tasks")
def list_tasks(status: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(models.Task)
    if status:
        q = q.filter(models.Task.status == status)
    rows = q.order_by(models.Task.created_at.desc()).all()
    return {"tasks": [r.to_dict() for r in rows]}


@app.post("/api/tasks")
def create_task(payload: TaskCreateRequest, db: Session = Depends(get_db)):
    result = email_tools.create_followup(
        db, title=payload.title, description=payload.description, due_date=payload.due_date,
        priority=payload.priority, email_id=payload.email_id,
    )
    return result["task"]


@app.patch("/api/tasks/{task_id}")
def update_task(task_id: str, payload: TaskUpdateRequest, db: Session = Depends(get_db)):
    task = db.get(models.Task, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    for field_name in ("title", "description", "due_date", "status", "priority"):
        value = getattr(payload, field_name)
        if value is not None:
            setattr(task, field_name, value)
    db.commit()
    db.refresh(task)
    return task.to_dict()


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: str, db: Session = Depends(get_db)):
    task = db.get(models.Task, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    db.delete(task)
    db.commit()
    return {"deleted": True, "id": task_id}


# ===========================================================================
# Settings / Memory
# ===========================================================================
@app.get("/api/settings")
def get_settings_endpoint(db: Session = Depends(get_db)):
    return {"preferences": memory.get_all(db), "providers": settings.masked_status()}


@app.post("/api/settings")
def update_settings_endpoint(payload: SettingsUpdateRequest, db: Session = Depends(get_db)):
    values = payload.model_dump(exclude_none=True)
    router = get_router()
    if "preferred_provider" in values:
        router.set_preferred_provider(values["preferred_provider"] or None)
    updated = memory.set_many(db, values)
    return {"preferences": updated}


@app.post("/api/settings/clear")
def clear_settings(db: Session = Depends(get_db)):
    memory.clear_all(db)
    return {"cleared": True}


# ===========================================================================
# Dashboard / Activity
# ===========================================================================
@app.get("/api/dashboard/stats")
def dashboard_stats(db: Session = Depends(get_db)):
    total = db.query(func.count(models.Email.id)).scalar() or 0
    unread = db.query(func.count(models.Email.id)).filter(models.Email.is_read == False).scalar() or 0  # noqa: E712
    important = db.query(func.count(models.Email.id)).filter(models.Email.category == "important").scalar() or 0
    urgent = db.query(func.count(models.Email.id)).filter(models.Email.urgency == "urgent").scalar() or 0
    requires_reply = db.query(func.count(models.Email.id)).filter(
        models.Email.requires_reply == True, models.Email.is_answered == False  # noqa: E712
    ).scalar() or 0
    followups = db.query(func.count(models.Task.id)).filter(models.Task.status == "open").scalar() or 0
    ai_processed = db.query(func.count(models.Email.id)).filter(models.Email.ai_processed == True).scalar() or 0  # noqa: E712

    provider_counts = (
        db.query(models.Email.ai_provider_used, func.count(models.Email.id))
        .filter(models.Email.ai_provider_used != "")
        .group_by(models.Email.ai_provider_used)
        .all()
    )

    return {
        "total_emails": total,
        "unread": unread,
        "important": important,
        "urgent": urgent,
        "requires_reply": requires_reply,
        "open_followups": followups,
        "ai_processed": ai_processed,
        "provider_usage": {name or "unknown": count for name, count in provider_counts},
    }


@app.get("/api/activity")
def activity(limit: int = 30, db: Session = Depends(get_db)):
    executions = db.query(models.AgentExecution).order_by(models.AgentExecution.created_at.desc()).limit(limit).all()
    usage = db.query(models.AIUsage).order_by(models.AIUsage.created_at.desc()).limit(limit).all()
    return {
        "executions": [e.to_dict() for e in executions],
        "ai_usage": [u.to_dict() for u in usage],
    }


# ===========================================================================
# Export
# ===========================================================================
@app.post("/api/export")
def export_report(payload: ExportRequest, db: Session = Depends(get_db)):
    result = email_tools.export_report(db, payload.format, payload.email_ids)
    return result


# ===========================================================================
# Gmail OAuth2
# ===========================================================================
@app.get("/api/gmail/status")
def gmail_status():
    provider = GmailProvider()
    return {
        "configured": provider.is_configured(),
        "oauth_client_configured": settings.gmail_oauth_configured(),
        "instructions": provider.setup_instructions(),
    }


@app.get("/api/gmail/connect")
def gmail_connect():
    provider = GmailProvider()
    try:
        url = provider.get_authorization_url()
    except EmailProviderError as exc:
        raise HTTPException(409, str(exc))
    return {"authorization_url": url}


@app.get("/api/gmail/oauth2callback")
def gmail_oauth2callback(code: str):
    provider = GmailProvider()
    try:
        provider.handle_oauth_callback(code)
    except Exception as exc:
        logger.error("Gmail OAuth2 callback failed: %s", exc, exc_info=True)
        raise HTTPException(502, "Gmail authorization failed. Please try connecting again.")
    return {"connected": True}


# ===========================================================================
# Frontend page routes
# ===========================================================================
def _render(request: Request, name: str, **context):
    return templates.TemplateResponse(request, name, context)


@app.get("/")
def page_landing(request: Request):
    return _render(request, "landing.html")

@app.get("/dashboard")
def page_dashboard(request: Request):
    return _render(request, "dashboard.html")

@app.get("/inbox")
def page_inbox(request: Request):
    return _render(request, "inbox.html")

@app.get("/email/{email_id}")
def page_email_detail(request: Request, email_id: str):
    return _render(request, "email_detail.html", email_id=email_id)

@app.get("/reply/{email_id}")
def page_reply(request: Request, email_id: str):
    return _render(request, "reply.html", email_id=email_id)

@app.get("/tasks")
def page_tasks(request: Request):
    return _render(request, "tasks.html")

@app.get("/drafts")
def page_drafts(request: Request):
    return _render(request, "drafts.html")

@app.get("/settings")
def page_settings(request: Request):
    return _render(request, "settings.html")

@app.get("/activity")
def page_activity(request: Request):
    return _render(request, "activity.html")

@app.get("/about")
def page_about(request: Request):
    return _render(request, "about.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host=settings.host, port=settings.port, reload=True)
