"""
MailPilot AI - Lightweight Memory / Preferences
==================================================
Stores small, non-sensitive user preferences (preferred tone, preferred
provider, signature, working hours, default categories) as simple
key/value rows. This is intentionally minimal - MailPilot AI is a
single-user demo app, not a multi-tenant identity system.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

import models

DEFAULT_PREFERENCES: dict[str, str] = {
    "preferred_provider": "",
    "preferred_tone": "professional",
    "preferred_length": "medium",
    "signature": "Best regards,\nOleh",
    "working_hours": "9:00 AM - 5:00 PM",
    "default_category_filters": "",
}


def get_all(db: Session) -> dict[str, str]:
    prefs = {row.key: row.value for row in db.query(models.UserPreference).all()}
    merged = dict(DEFAULT_PREFERENCES)
    merged.update(prefs)
    return merged


def get(db: Session, key: str, default: str = "") -> str:
    row = db.get(models.UserPreference, key)
    if row is not None:
        return row.value
    return DEFAULT_PREFERENCES.get(key, default)


def set_many(db: Session, values: dict[str, Any]) -> dict[str, str]:
    for key, value in values.items():
        if value is None:
            continue
        row = db.get(models.UserPreference, key)
        str_value = str(value)
        if row is None:
            row = models.UserPreference(key=key, value=str_value)
            db.add(row)
        else:
            row.value = str_value
    db.commit()
    return get_all(db)


def clear_all(db: Session) -> None:
    db.query(models.UserPreference).delete()
    db.commit()
