"""Tests for deterministic (non-AI) tool behavior."""
from email_tools import calculate, create_followup, search_emails


def test_calculate_basic_arithmetic():
    result = calculate("2 + 2 * 3")
    assert result["result"] == 8


def test_calculate_rejects_unsafe_expression():
    result = calculate("__import__('os').system('echo hi')")
    assert "error" in result


def test_search_emails_by_subject(db_session, sample_email):
    result = search_emails(db_session, query="report")
    assert result["count"] == 1
    assert result["emails"][0]["id"] == sample_email.id


def test_search_emails_no_match(db_session, sample_email):
    result = search_emails(db_session, query="nonexistent-keyword-xyz")
    assert result["count"] == 0


def test_create_followup_task(db_session, sample_email):
    result = create_followup(db_session, title="Send report", email_id=sample_email.id, priority="high")
    assert result["task"]["title"] == "Send report"
    assert result["task"]["priority"] == "high"
