"""
MailPilot AI - Email Agent (Agentic Workflow Orchestrator)
=============================================================
Implements the full agent loop:

  UNDERSTAND REQUEST -> PLAN -> CLASSIFY -> ANALYZE -> SELECT TOOLS ->
  EXECUTE TOOLS -> GENERATE RESPONSE -> REVIEW RESPONSE -> RETURN RESULT

The agent maintains explicit state (AgentState) throughout the run, is
bounded by MAX_AGENT_ITERATIONS / MAX_TOOL_CALLS / MAX_EMAILS_PER_RUN /
AGENT_TIMEOUT_SECONDS, and records only high-level progress steps (never
hidden chain-of-thought) to the AgentExecution log.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy.orm import Session

import models
import planner
import tools
from config import get_settings
from provider_router import get_router

logger = logging.getLogger("mailpilot.email_agent")


class AgentTimeoutError(Exception):
    pass


class AgentLimitError(Exception):
    pass


@dataclass
class AgentState:
    request: str
    execution_id: str
    started_at: float = field(default_factory=time.monotonic)
    iterations: int = 0
    tool_calls: int = 0
    tools_used: list[str] = field(default_factory=list)
    progress: list[dict[str, Any]] = field(default_factory=list)  # high-level, user-safe progress
    fallback_events: list[dict[str, Any]] = field(default_factory=list)
    results: dict[str, Any] = field(default_factory=dict)


class EmailAgent:
    """Orchestrates a bounded, tool-using agent run over a set of emails."""

    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()
        self.router = get_router()

    # ------------------------------------------------------------------
    def run(self, request: str, email_ids: Optional[list[str]] = None, max_emails: Optional[int] = None) -> dict[str, Any]:
        exec_record = models.AgentExecution(task_description=request, status="running")
        self.db.add(exec_record)
        self.db.commit()
        self.db.refresh(exec_record)

        state = AgentState(request=request, execution_id=exec_record.id)
        cap = min(max_emails or self.settings.max_emails_per_run, self.settings.max_emails_per_run)

        try:
            self._step(state, "Understanding request")
            self._step(state, "Planning")
            plan, plan_meta = planner.generate_plan(request, self._email_scope_count(email_ids), db_session=self.db)
            if plan_meta.get("fallback_used") and plan_meta.get("source") == "fallback":
                state.fallback_events.append({"stage": "planning", "reason": plan_meta.get("error", "unavailable")})

            self._check_limits(state)
            self._step(state, "Selecting emails")
            target_emails = self._select_emails(email_ids, cap)

            self._step(state, "Classifying emails")
            for email in target_emails:
                self._check_limits(state)
                if not email.ai_processed:
                    self._call_tool(state, "classify_email", {"email_id": email.id})

            self._step(state, "Analyzing emails")
            analyses: dict[str, Any] = {}
            for email in target_emails:
                self._check_limits(state)
                res = self._call_tool(state, "summarize_email", {"email_id": email.id})
                analyses[email.id] = res

            self._step(state, "Identifying urgent and unanswered emails")
            self.db.expire_all()
            refreshed = [self.db.get(models.Email, e.id) for e in target_emails]
            urgent = [e for e in refreshed if e and (e.urgency == "urgent" or e.priority in ("critical", "high"))]
            unanswered = [e for e in refreshed if e and e.requires_reply and not e.is_answered]

            self._step(state, "Extracting action items and follow-ups")
            followups_created = []
            for email in refreshed:
                if not email:
                    continue
                self._check_limits(state)
                actions_res = self._call_tool(state, "extract_actions", {"email_id": email.id})
                actions = actions_res.get("actions", {}) if isinstance(actions_res, dict) else {}
                for deadline_item in (actions.get("deadlines") or [])[:2]:
                    self._check_limits(state)
                    task_res = self._call_tool(
                        state, "create_followup",
                        {"title": f"{deadline_item}", "description": f"From: {email.subject}",
                         "due_date": "", "priority": email.priority, "email_id": email.id},
                    )
                    followups_created.append(task_res.get("task"))

            self._step(state, "Drafting suggested replies")
            drafts_created = []
            reply_targets = [e for e in unanswered][:5]  # bounded to keep the run fast & inexpensive
            for email in reply_targets:
                self._check_limits(state)
                draft_res = self._call_tool(
                    state, "generate_reply",
                    {"email_id": email.id, "tone": "professional", "length": "medium"},
                )
                if "draft" in draft_res:
                    drafts_created.append(draft_res["draft"])
                elif "error" in draft_res:
                    state.fallback_events.append({"stage": "reply_generation", "reason": draft_res["error"]})

            self._step(state, "Reviewing results")
            summary_text = self._build_summary(target_emails, urgent, unanswered, drafts_created, followups_created)

            self._step(state, "Completed")

            duration_ms = int((time.monotonic() - state.started_at) * 1000)
            exec_record.provider_used = self.router.user_preferred_provider or self.settings.primary_ai_provider
            exec_record.tools_used = state.tools_used
            exec_record.plan = [s.model_dump() for s in plan.steps]
            exec_record.steps = state.progress
            exec_record.iterations = state.iterations
            exec_record.status = "completed"
            exec_record.fallback_events = state.fallback_events
            exec_record.result_summary = summary_text
            exec_record.duration_ms = duration_ms
            self.db.commit()

            return {
                "execution_id": exec_record.id,
                "status": "completed",
                "plan": [s.model_dump() for s in plan.steps],
                "progress": state.progress,
                "emails_processed": len(target_emails),
                "urgent_count": len(urgent),
                "unanswered_count": len(unanswered),
                "drafts_created": drafts_created,
                "followups_created": followups_created,
                "fallback_events": state.fallback_events,
                "summary": summary_text,
                "duration_ms": duration_ms,
            }

        except (AgentTimeoutError, AgentLimitError) as exc:
            return self._fail(exec_record, state, str(exc))
        except Exception as exc:  # pragma: no cover - defensive
            logger.error("Agent run failed: %s", exc, exc_info=True)
            return self._fail(exec_record, state, "An unexpected error occurred while running the agent.")

    # ------------------------------------------------------------------
    def _fail(self, exec_record: models.AgentExecution, state: AgentState, error: str) -> dict[str, Any]:
        duration_ms = int((time.monotonic() - state.started_at) * 1000)
        exec_record.status = "failed"
        exec_record.error = error
        exec_record.steps = state.progress
        exec_record.tools_used = state.tools_used
        exec_record.iterations = state.iterations
        exec_record.fallback_events = state.fallback_events
        exec_record.duration_ms = duration_ms
        self.db.commit()
        return {
            "execution_id": exec_record.id,
            "status": "failed",
            "error": error,
            "progress": state.progress,
            "duration_ms": duration_ms,
        }

    # ------------------------------------------------------------------
    def _step(self, state: AgentState, label: str) -> None:
        state.iterations += 1
        state.progress.append({"step": label, "status": "done"})

    def _check_limits(self, state: AgentState) -> None:
        elapsed = time.monotonic() - state.started_at
        if elapsed > self.settings.agent_timeout_seconds:
            raise AgentTimeoutError(f"Agent run exceeded the {self.settings.agent_timeout_seconds}s timeout.")
        if state.iterations > self.settings.max_agent_iterations:
            raise AgentLimitError(f"Agent run exceeded MAX_AGENT_ITERATIONS ({self.settings.max_agent_iterations}).")
        if state.tool_calls > self.settings.max_tool_calls:
            raise AgentLimitError(f"Agent run exceeded MAX_TOOL_CALLS ({self.settings.max_tool_calls}).")

    def _call_tool(self, state: AgentState, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        state.tool_calls += 1
        state.iterations += 1
        if tool_name not in state.tools_used:
            state.tools_used.append(tool_name)
        try:
            result = tools.dispatch(self.db, tool_name, args)
        except Exception as exc:
            logger.error("Tool '%s' failed: %s", tool_name, exc, exc_info=True)
            result = {"error": f"Tool '{tool_name}' failed to execute."}
        state.progress.append({"step": f"Tool: {tool_name}", "status": "done" if "error" not in result else "error"})
        return result

    def _email_scope_count(self, email_ids: Optional[list[str]]) -> int:
        if email_ids:
            return len(email_ids)
        return self.db.query(models.Email).filter(models.Email.is_archived == False).count()  # noqa: E712

    def _select_emails(self, email_ids: Optional[list[str]], cap: int) -> list[models.Email]:
        q = self.db.query(models.Email).filter(models.Email.is_archived == False)  # noqa: E712
        if email_ids:
            q = q.filter(models.Email.id.in_(email_ids))
        return q.order_by(models.Email.received_at.desc()).limit(cap).all()

    def _build_summary(self, target_emails, urgent, unanswered, drafts_created, followups_created) -> str:
        return (
            f"Processed {len(target_emails)} email(s). "
            f"{len(urgent)} marked urgent/high priority. "
            f"{len(unanswered)} require a reply. "
            f"Drafted {len(drafts_created)} reply draft(s) for review. "
            f"Created {len(followups_created)} follow-up task(s)."
        )
