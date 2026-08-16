"""
Pytest fixtures shared across the MailPilot AI test suite.
Uses an isolated in-memory SQLite database so tests never touch
data/mailpilot.db.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("EMAIL_PROVIDER", "local")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base
import models  # noqa: F401


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def sample_email(db_session):
    email = models.Email(
        external_id="test-1",
        source="local",
        sender_name="Test Sender",
        sender_email="sender@example.com",
        recipient_email="me@example.com",
        subject="Please send the report by Friday",
        body="Hi, could you please send the Q3 report by Friday? Thanks!",
    )
    db_session.add(email)
    db_session.commit()
    db_session.refresh(email)
    return email
