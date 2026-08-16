"""Tests for the FastAPI app's core endpoints."""
import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest
from fastapi.testclient import TestClient

from app import app


@pytest.fixture()
def client():
    # Using the context manager form ensures FastAPI's startup event
    # (which creates tables and seeds demo data) actually runs.
    with TestClient(app) as c:
        yield c


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["application"] == "MailPilot AI"
    assert "ai_providers" in data
    # Ensure no API keys are ever present in the health payload.
    payload_text = str(data)
    assert "sk-" not in payload_text


def test_providers_endpoint_never_exposes_keys(client):
    response = client.get("/api/providers")
    assert response.status_code == 200
    assert "sk-" not in str(response.json())


def test_emails_list_endpoint(client):
    response = client.get("/api/emails")
    assert response.status_code == 200
    data = response.json()
    assert "emails" in data
    assert isinstance(data["emails"], list)


def test_dashboard_stats_endpoint(client):
    response = client.get("/api/dashboard/stats")
    assert response.status_code == 200
    data = response.json()
    assert "total_emails" in data


def test_tools_endpoint_lists_all_tools(client):
    response = client.get("/api/tools")
    assert response.status_code == 200
    names = {t["name"] for t in response.json()["tools"]}
    assert "search_emails" in names
    assert "generate_reply" in names


def test_get_nonexistent_email_returns_404(client):
    response = client.get("/api/emails/does-not-exist")
    assert response.status_code == 404


def test_send_draft_requires_confirmation(client):
    response = client.post("/api/drafts/some-id/send", json={"confirm": False})
    assert response.status_code == 400
