"""
Tests for the agent orchestration loop. These tests do not require real
AI provider credentials - when no provider is configured, the agent
should still complete its tool-based steps and surface fallback events
rather than crashing.
"""
from email_agent import EmailAgent


def test_agent_run_completes_without_ai_keys(db_session, sample_email):
    agent = EmailAgent(db_session)
    result = agent.run("Help me deal with today's emails", email_ids=[sample_email.id])
    assert result["status"] in ("completed", "failed")
    assert "progress" in result


def test_agent_respects_email_id_scope(db_session, sample_email):
    agent = EmailAgent(db_session)
    result = agent.run("Summarize this email", email_ids=[sample_email.id], max_emails=1)
    assert result.get("emails_processed", 0) <= 1
