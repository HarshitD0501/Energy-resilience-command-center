"""Append-only audit log (plan.md: "Audit logs for every recommendation").

Every recommendation, approval, scenario run, and brief generation is recorded with
an actor and timestamp. This ports app.js `addAudit` to a durable, queryable store.
"""
from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..domain import models as m

log = logging.getLogger("energy.audit")


def log_audit(db: Session, *, actor: str, action: str, message: str, meta: dict | None = None) -> m.AuditEntry:
    entry = m.AuditEntry(actor=actor, action=action, message=message, meta=meta or {})
    db.add(entry)
    db.commit()
    db.refresh(entry)
    log.info("AUDIT actor=%s action=%s :: %s", actor, action, message)
    return entry


def recent_audit(db: Session, limit: int = 50) -> list[m.AuditEntry]:
    return list(db.scalars(select(m.AuditEntry).order_by(m.AuditEntry.id.desc()).limit(limit)))
