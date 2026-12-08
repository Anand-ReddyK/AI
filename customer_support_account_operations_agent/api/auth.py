"""JWT authentication and account lookup helpers for the FastAPI backend."""

from datetime import datetime, timedelta, timezone
import os
from typing import Optional

from fastapi import Header, HTTPException
import jwt

from customer_support_account_operations_agent.database import db

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-insecure-jwt-secret-change-in-prod")
JWT_ALGORITHM = "HS256"


def find_account_by_identifier(identifier: str) -> Optional[dict]:
    """Looks up an account by exact account_id or case-insensitive email."""
    ident = identifier.strip()
    if not ident:
        return None

    with db.get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT * FROM accounts
            WHERE account_id = ? OR LOWER(email) = LOWER(?)
            LIMIT 1
            """,
            (ident, ident),
        )
        row = cursor.fetchone()
        return dict(row) if row else None


def create_access_token(account_id: str, expires_hours: int = 24) -> str:
    """Creates a signed HS256 JWT access token for the given account_id."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": account_id,
        "iat": now,
        "exp": now + timedelta(hours=expires_hours),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> str:
    """Verifies JWT signature and expiry, returning the subject account_id."""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=401, detail="Access token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="Invalid access token.") from exc

    account_id = payload.get("sub")
    if not account_id or not isinstance(account_id, str):
        raise HTTPException(status_code=401, detail="Access token missing subject.")
    return account_id


def get_current_account_id(authorization: Optional[str] = Header(None)) -> str:
    """FastAPI dependency extracting and validating the Bearer JWT from Authorization."""
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header.")

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=401,
            detail="Authorization header must use Bearer <token> format.",
        )

    return decode_access_token(token.strip())
