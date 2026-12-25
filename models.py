"""
MailPilot AI - SQLAlchemy ORM Models
======================================
Stores emails, AI analyses, draft replies, tasks, user preferences,
agent execution logs and AI usage metrics.
"""
from __future__ import annotations

import datetime
import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _now() -> datetime.datetime:
    # Naive UTC, as datetime.utcnow() returned (deprecated in Python 3.12),
    # so stored values and their JSON form are unchanged.
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


class Email(Base):
    """A single email message, from either the local demo provider or Gmail."""

    __tablename__ = "emails"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    external_id: Mapped[str] = mapped_column(String(128), index=True)  # id from source provider
    source: Mapped[str] = mapped_column(String(20), default="local")  # local | gmail

    sender_name: Mapped[str] = mapped_column(String(200), default="")
    sender_email: Mapped[str] = mapped_column(String(200), index=True)
    recipient_email: Mapped[str] = mapped_column(String(200), default="")
    subject: Mapped[str] = mapped_column(String(500), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    snippet: Mapped[str] = mapped_column(String(500), default="")

    received_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_now)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)

    category: Mapped[str] = mapped_column(String(50), default="other")
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    urgency: Mapped[str] = mapped_column(String(20), default="normal")
    requires_reply: Mapped[bool] = mapped_column(Boolean, default=False)
    is_answered: Mapped[bool] = mapped_column(Boolean, default=False)
    sentiment: Mapped[str] = mapped_column(String(20), default="neutral")
    intent: Mapped[str] = mapped_column(String(30), default="other")

    ai_processed: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_provider_used: Mapped[str] = mapped_column(String(20), default="")

    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    analyses: Mapped[list["EmailAnalysis"]] = relationship(back_populates="email", cascade="all, delete-orphan")
    drafts: Mapped[list["DraftReply"]] = relationship(back_populates="email", cascade="all, delete-orphan")
    tasks: Mapped[list["Task"]] = relationship(back_populates="email", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "external_id": self.external_id,
            "source": self.source,
            "sender_name": self.sender_name,
            "sender_email": self.sender_email,
            "recipient_email": self.recipient_email,
            "subject": self.subject,
            "body": self.body,
            "snippet": self.snippet or (self.body[:180] if self.body else ""),
            "received_at": self.received_at.isoformat() if self.received_at else None,
            "is_read": self.is_read,
            "is_archived": self.is_archived,
            "category": self.category,
            "priority": self.priority,
            "urgency": self.urgency,
            "requires_reply": self.requires_reply,
            "is_answered": self.is_answered,
            "sentiment": self.sentiment,
            "intent": self.intent,
            "ai_processed": self.ai_processed,
            "ai_provider_used": self.ai_provider_used,
        }


class EmailAnalysis(Base):
    """Structured AI analysis result for an email (summary, key points, etc.)."""

    __tablename__ = "email_analyses"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email_id: Mapped[str] = mapped_column(ForeignKey("emails.id"), index=True)

    summary: Mapped[str] = mapped_column(Text, default="")
    detailed_summary: Mapped[str] = mapped_column(Text, default="")
    key_points: Mapped[list] = mapped_column(JSON, default=list)
    action_items: Mapped[list] = mapped_column(JSON, default=list)
    deadlines: Mapped[list] = mapped_column(JSON, default=list)
    people: Mapped[list] = mapped_column(JSON, default=list)
    companies: Mapped[list] = mapped_column(JSON, default=list)
    questions: Mapped[list] = mapped_column(JSON, default=list)
    suggested_next_step: Mapped[str] = mapped_column(Text, default="")

    provider_used: Mapped[str] = mapped_column(String(20), default="")
    model_used: Mapped[str] = mapped_column(String(60), default="")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)

    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_now)

    email: Mapped["Email"] = relationship(back_populates="analyses")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "email_id": self.email_id,
            "summary": self.summary,
            "detailed_summary": self.detailed_summary,
            "key_points": self.key_points or [],
            "action_items": self.action_items or [],
            "deadlines": self.deadlines or [],
            "people": self.people or [],
            "companies": self.companies or [],
            "questions": self.questions or [],
            "suggested_next_step": self.suggested_next_step,
            "provider_used": self.provider_used,
            "model_used": self.model_used,
            "confidence": self.confidence,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class DraftReply(Base):
    """An AI-generated (or user-edited) draft reply. Never sent automatically."""

    __tablename__ = "draft_replies"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email_id: Mapped[str] = mapped_column(ForeignKey("emails.id"), index=True)

    subject: Mapped[str] = mapped_column(String(500), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    tone: Mapped[str] = mapped_column(String(30), default="professional")
    length: Mapped[str] = mapped_column(String(20), default="medium")
    custom_instructions: Mapped[str] = mapped_column(Text, default="")

    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    review_feedback: Mapped[dict] = mapped_column(JSON, default=dict)

    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | approved | sent | discarded
    provider_used: Mapped[str] = mapped_column(String(20), default="")
    model_used: Mapped[str] = mapped_column(String(60), default="")

    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    email: Mapped["Email"] = relationship(back_populates="drafts")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "email_id": self.email_id,
            "subject": self.subject,
            "body": self.body,
            "tone": self.tone,
            "length": self.length,
            "custom_instructions": self.custom_instructions,
            "confidence": self.confidence,
            "review_feedback": self.review_feedback or {},
            "status": self.status,
            "provider_used": self.provider_used,
            "model_used": self.model_used,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Task(Base):
    """A follow-up task / action item extracted from, or linked to, an email."""

    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email_id: Mapped[str | None] = mapped_column(ForeignKey("emails.id"), nullable=True, index=True)

    title: Mapped[str] = mapped_column(String(300), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[str] = mapped_column(String(50), default="")
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | in_progress | done | cancelled
    priority: Mapped[str] = mapped_column(String(20), default="medium")

    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    email: Mapped["Email | None"] = relationship(back_populates="tasks")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "email_id": self.email_id,
            "title": self.title,
            "description": self.description,
            "due_date": self.due_date,
            "status": self.status,
            "priority": self.priority,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class UserPreference(Base):
    """Lightweight key/value store for user preferences (single-user app)."""

    __tablename__ = "user_preferences"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    def to_dict(self) -> dict:
        return {"key": self.key, "value": self.value}


class AgentExecution(Base):
    """One record per agent run - what it did, not its private reasoning."""

    __tablename__ = "agent_executions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    task_description: Mapped[str] = mapped_column(Text, default="")
    provider_used: Mapped[str] = mapped_column(String(20), default="")
    tools_used: Mapped[list] = mapped_column(JSON, default=list)
    plan: Mapped[list] = mapped_column(JSON, default=list)
    steps: Mapped[list] = mapped_column(JSON, default=list)  # high-level progress steps, no chain-of-thought
    iterations: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="running")  # running | completed | failed
    fallback_events: Mapped[list] = mapped_column(JSON, default=list)
    error: Mapped[str] = mapped_column(Text, default="")
    result_summary: Mapped[str] = mapped_column(Text, default="")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_now)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "task_description": self.task_description,
            "provider_used": self.provider_used,
            "tools_used": self.tools_used or [],
            "plan": self.plan or [],
            "steps": self.steps or [],
            "iterations": self.iterations,
            "status": self.status,
            "fallback_events": self.fallback_events or [],
            "error": self.error,
            "result_summary": self.result_summary,
            "duration_ms": self.duration_ms,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AIUsage(Base):
    """Tracks every AI provider call for observability. Never stores API keys."""

    __tablename__ = "ai_usage"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(60), default="")
    operation: Mapped[str] = mapped_column(String(50), default="")
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    fallback_used: Mapped[bool] = mapped_column(Boolean, default=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    error_type: Mapped[str] = mapped_column(String(100), default="")

    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=_now)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "provider": self.provider,
            "model": self.model,
            "operation": self.operation,
            "success": self.success,
            "fallback_used": self.fallback_used,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "duration_ms": self.duration_ms,
            "error_type": self.error_type,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
