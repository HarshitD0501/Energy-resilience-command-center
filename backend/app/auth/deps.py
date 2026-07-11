"""FastAPI auth dependencies — current user resolution and role-based access control.

Roles form a hierarchy: viewer < analyst < approver < admin. `require_role(min_role)`
guards endpoints; approval endpoints require at least `approver` (plan governance:
"Human decision-makers approve actions").
"""
from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.session import get_session
from ..domain import models as m
from .security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login", auto_error=False)

ROLE_ORDER = {"viewer": 0, "analyst": 1, "approver": 2, "admin": 3}


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_session),
) -> m.User:
    cred_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise cred_exc
    try:
        payload = decode_token(token)
        username = payload.get("sub")
    except Exception:
        raise cred_exc
    if not username:
        raise cred_exc
    user = db.scalar(select(m.User).where(m.User.username == username))
    if user is None or user.disabled:
        raise cred_exc
    return user


def require_role(min_role: str):
    """Return a dependency enforcing the user has at least `min_role`."""
    threshold = ROLE_ORDER[min_role]

    def _guard(user: m.User = Depends(get_current_user)) -> m.User:
        if ROLE_ORDER.get(user.role, -1) < threshold:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires '{min_role}' role or higher (you are '{user.role}').",
            )
        return user

    return _guard
