"""
MailPilot AI - Pydantic Schemas
=================================
Structured output contracts used by both the AI provider layer (to parse
and validate model responses) and the FastAPI layer (request/response
bodies). Keeping these in one file makes the "shape" of the application
easy to audit.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------------------
# Enums (as Literals for lightweight validation + easy JSON schema export)
# ---------------------------------------------------------------------------

Category = Literal[
    "work", "personal", "finance", "shopping", "travel", "education",
    "social", "notifications", "marketing", "support", "important", "other",
]
Priority = Literal["critical", "high", "medium", "low"]
Urgency = Literal["urgent", "normal", "low"]
Sentiment = Literal["positive", "neutral", "negative"]
Intent = Literal[
    "question", "request", "complaint", "invitation", "meeting", "follow_up",
    "information", "sales", "support", "application", "payment", "reminder", "other",
]
Tone = Literal[
    "professional", "friendly", "formal", "casual", "concise",
    "detailed", "apologetic", "persuasive", "custom",
]
ReplyLength = Literal["short", "medium", "long"]


# ---------------------------------------------------------------------------
# AI structured outputs
# ---------------------------------------------------------------------------

class EmailClassification(BaseModel):
    category: Category = "other"
    priority: Priority = "medium"
    urgency: Urgency = "normal"
    requires_reply: bool = False
    sentiment: Sentiment = "neutral"
    suggested_action: str = "review"
    intent: Intent = "other"
    reasoning: str = Field(default="", description="One short sentence, no chain-of-thought")


class EmailAnalysisResult(BaseModel):
    summary: str = ""
    detailed_summary: str = ""
    key_points: list[str] = Field(default_factory=list)
    action_items: list[str] = Field(default_factory=list)
    deadlines: list[str] = Field(default_factory=list)
    people: list[str] = Field(default_factory=list)
    companies: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)
    suggested_next_step: str = ""
    confidence: float = 0.0


class ReplyDraft(BaseModel):
    subject: str = ""
    body: str = ""
    tone: Tone = "professional"
    confidence: float = 0.0


class ReplyReview(BaseModel):
    grammar_ok: bool = True
    clarity_score: float = Field(default=0.8, ge=0.0, le=1.0)
    tone_appropriate: bool = True
    professionalism_score: float = Field(default=0.8, ge=0.0, le=1.0)
    ambiguous_points: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    inappropriate_wording: list[str] = Field(default_factory=list)
    overall_feedback: str = ""
    approved: bool = True


class ExtractedActions(BaseModel):
    tasks: list[str] = Field(default_factory=list)
    deadlines: list[str] = Field(default_factory=list)
    meetings: list[str] = Field(default_factory=list)
    follow_ups: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)
    documents_requested: list[str] = Field(default_factory=list)
    payments: list[str] = Field(default_factory=list)
    important_dates: list[str] = Field(default_factory=list)


class PlanStep(BaseModel):
    step: int
    action: str
    tool: Optional[str] = None
    status: Literal["pending", "in_progress", "done", "skipped"] = "pending"


class AgentPlan(BaseModel):
    goal: str
    steps: list[PlanStep] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# API request bodies
# ---------------------------------------------------------------------------

class AnalyzeRequest(BaseModel):
    email_id: str


class ClassifyRequest(BaseModel):
    email_id: str


class ReplyRequest(BaseModel):
    email_id: str
    tone: Tone = "professional"
    length: ReplyLength = "medium"
    custom_instructions: str = ""


class ReviewReplyRequest(BaseModel):
    draft_id: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None


class ImproveReplyRequest(BaseModel):
    draft_id: str
    action: Literal["regenerate", "improve", "shorten", "expand", "more_professional", "friendlier"]
    custom_instructions: str = ""


class AgentRunRequest(BaseModel):
    request: str = Field(..., description="Natural-language request, e.g. 'Help me deal with today's emails'")
    email_ids: Optional[list[str]] = None
    max_emails: Optional[int] = None


class DraftCreateRequest(BaseModel):
    email_id: str
    subject: str = ""
    body: str = ""
    tone: Tone = "professional"
    length: ReplyLength = "medium"


class EmailUpdateRequest(BaseModel):
    """Flags a client may change on an email. Only the fields sent are applied.

    Pydantic parses JSON booleans (and "true"/"false", 1/0); anything else is
    a 422, where bool() used to turn every non-empty string into True.
    """
    is_read: bool = False
    is_archived: bool = False
    is_answered: bool = False


class DraftUpdateRequest(BaseModel):
    subject: Optional[str] = None
    body: Optional[str] = None
    status: Optional[Literal["draft", "approved", "sent", "discarded"]] = None


class SendDraftRequest(BaseModel):
    confirm: bool = Field(..., description="Must be explicitly true - human-in-the-loop confirmation")


class SettingsUpdateRequest(BaseModel):
    preferred_provider: Optional[str] = None
    preferred_tone: Optional[Tone] = None
    preferred_length: Optional[ReplyLength] = None
    signature: Optional[str] = None
    working_hours: Optional[str] = None

    model_config = ConfigDict(extra="allow")


class TaskCreateRequest(BaseModel):
    title: str
    description: str = ""
    due_date: str = ""
    priority: Priority = "medium"
    email_id: Optional[str] = None


class TaskUpdateRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[str] = None
    status: Optional[Literal["open", "in_progress", "done", "cancelled"]] = None
    priority: Optional[Priority] = None


class ExportRequest(BaseModel):
    format: Literal["markdown", "html", "txt", "json"] = "markdown"
    email_ids: Optional[list[str]] = None


# ---------------------------------------------------------------------------
# Generic AI provider result wrapper
# ---------------------------------------------------------------------------

class AIResult(BaseModel):
    """Uniform return type from any provider call, used internally by the router."""
    success: bool
    provider: str = ""
    model: str = ""
    data: Any = None
    raw_text: str = ""
    error: str = ""
    fallback_used: bool = False
    duration_ms: int = 0
