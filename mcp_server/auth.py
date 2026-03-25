"""
MCP Server authentication — loads per-user credentials.

Multi-user mode: reads from Cloud SQL via NEXUS_USER_ID env var.
Dev mode: falls back to local token.json.
"""

import os
import json
import logging
from pathlib import Path
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

logger = logging.getLogger("nexus.mcp")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TOKEN_PATH = PROJECT_ROOT / "token.json"
CREDENTIALS_PATH = PROJECT_ROOT / "credentials.json"

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/drive.metadata.readonly",
]


def get_credentials(user_id: Optional[str] = None) -> Credentials:
    """Get credentials — from DB (multi-user) or token.json (dev)."""
    if user_id:
        return _from_db(user_id)
    
    try:
        # Fallback to first user in DB for local developer mode
        return _from_db(user_id=None)
    except LookupError:
        return _from_file()


def _from_db(user_id: Optional[str]) -> Credentials:
    """Load user credentials from Cloud SQL / SQLite."""
    import sys
    root = str(Path(__file__).resolve().parent.parent)
    if root not in sys.path:
        sys.path.insert(0, root)

    from config import settings
    from sqlalchemy import create_engine, text

    engine = create_engine(settings.db_uri)
    with engine.connect() as conn:
        if user_id:
            row = conn.execute(
                text("SELECT tokens_json FROM user_tokens WHERE user_id = :uid"),
                {"uid": user_id},
            ).fetchone()
        else:
            row = conn.execute(
                text("SELECT tokens_json, user_id FROM user_tokens LIMIT 1"),
            ).fetchone()
            if row:
                user_id = row[1]

    if not row:
        raise LookupError(f"No token for user: {user_id}")

    creds = Credentials.from_authorized_user_info(json.loads(row[0]), SCOPES)

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        # Update in DB
        with engine.connect() as conn:
            conn.execute(
                text("UPDATE user_tokens SET tokens_json = :tj WHERE user_id = :uid"),
                {"tj": creds.to_json(), "uid": user_id},
            )
            conn.commit()

    return creds


def _from_file() -> Credentials:
    """Fallback: load from local token.json (for `adk web` dev mode)."""
    creds = None
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_PATH), SCOPES)
            creds = flow.run_local_server(port=8090)
        TOKEN_PATH.write_text(creds.to_json())

    return creds
