"""Shared transaction helpers for API record services."""
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def save_record(db: Session, model, values: dict, *, record=None, conflict: str | None = None, touch: bool = False):
    """Insert or update one mapped record and commit it atomically."""
    if record is None:
        record = model(**values)
        db.add(record)
    else:
        for key, value in values.items():
            setattr(record, key, value)
        if touch and hasattr(record, "updated_at"):
            record.updated_at = datetime.now(timezone.utc)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if conflict:
            raise HTTPException(409, conflict) from exc
        raise
    db.refresh(record)
    return record


def delete_record(db: Session, record, conflict: str | None = None) -> None:
    db.delete(record)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if conflict:
            raise HTTPException(409, conflict) from exc
        raise
