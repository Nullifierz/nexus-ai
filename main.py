"""Nexus AI — Unified API Server."""

import json
import logging
import os
from pathlib import Path
from datetime import datetime, timezone

import uvicorn
from fastapi import Request, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse
from google.adk.cli.fast_api import get_fast_api_app
from google_auth_oauthlib.flow import Flow
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from jose import jwt
from sqlalchemy import Column, String, Text, DateTime, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from config import settings

logger = logging.getLogger("nexus.api")

# Load OAuth client config from credentials.json
_creds_file = Path(__file__).parent / "credentials.json"
with open(_creds_file) as f:
    _client_config = json.load(f)
_client_id = _client_config["web"]["client_id"]

# ── Database ────────────────────────────────────────────

engine = create_engine(settings.db_uri, pool_pre_ping=True)
Session = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


class UserToken(Base):
    __tablename__ = "user_tokens"
    user_id = Column(String(255), primary_key=True)
    email = Column(String(255), nullable=False)
    name = Column(String(255), default="")
    picture = Column(Text, default="")
    tokens_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))


# ── OAuth Scopes ────────────────────────────────────────

SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/drive.metadata.readonly",
]

# ── FastAPI App (ADK + Auth) ────────────────────────────

app = get_fast_api_app(
    agents_dir="src",
    session_service_uri=settings.db_uri,
    allow_origins=["*"],
    web=False,
)

# Create user_tokens table if it doesn't exist
Base.metadata.create_all(bind=engine)

# ── Middleware for MCP User ID Injection ────────────────
@app.middleware("http")
async def inject_user_id(request: Request, call_next):
    """
    Extract user_id from the ADK API paths or run_sse body 
    and set NEXUS_USER_ID in the environment to be inherited
    by the MCP server sub-process.
    """
    user_id = None
    
    if request.url.path.endswith("/sessions") and "/users/" in request.url.path:
        # Path: /apps/nexus_agent/users/{user_id}/sessions
        parts = request.url.path.split("/")
        try:
            user_id = parts[parts.index("users") + 1]
        except (ValueError, IndexError):
            pass
            
    elif request.url.path == "/run_sse":
        user_id = request.query_params.get("user_id")

    if user_id:
        os.environ["NEXUS_USER_ID"] = user_id
        try:
            return await call_next(request)
        finally:
            os.environ.pop("NEXUS_USER_ID", None)
            
    return await call_next(request)

# ── JWT ─────────────────────────────────────────────────

def create_jwt(user_id: str, email: str, name: str, picture: str) -> str:
    return jwt.encode(
        {"sub": user_id, "email": email, "name": name, "picture": picture},
        settings.app_secret_key, algorithm="HS256",
    )


def verify_jwt(token: str) -> dict:
    try:
        return jwt.decode(token, settings.app_secret_key, algorithms=["HS256"])
    except jwt.JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")


# ── Auth Routes ─────────────────────────────────────────

def _oauth_flow() -> Flow:
    return Flow.from_client_config(
        _client_config,
        scopes=SCOPES,
        redirect_uri=f"{settings.backend_url}/auth/callback",
    )


@app.get("/auth/login")
async def auth_login():
    flow = _oauth_flow()
    url, _ = flow.authorization_url(access_type="offline", prompt="consent")
    return RedirectResponse(url=url)


@app.get("/auth/callback")
async def auth_callback(code: str):
    flow = _oauth_flow()
    flow.fetch_token(code=code)
    creds = flow.credentials

    info = id_token.verify_oauth2_token(
        creds.id_token, google_requests.Request(), _client_id,
        clock_skew_in_seconds=10,
    )

    uid, email = info["sub"], info.get("email", "")
    name, picture = info.get("name", ""), info.get("picture", "")

    # Upsert token
    db = Session()
    try:
        row = db.query(UserToken).filter_by(user_id=uid).first()
        if row:
            row.tokens_json, row.email, row.name, row.picture = (
                creds.to_json(), email, name, picture
            )
        else:
            db.add(UserToken(user_id=uid, email=email, name=name,
                             picture=picture, tokens_json=creds.to_json()))
        db.commit()
    finally:
        db.close()

    token = create_jwt(uid, email, name, picture)
    return RedirectResponse(f"{settings.frontend_url}/auth/callback?token={token}")


@app.get("/auth/me")
async def auth_me(request: Request):
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "Missing token")
    return JSONResponse(verify_jwt(auth[7:]))


@app.get("/health")
async def health():
    return {"status": "ok"}


# ── Run ─────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="debug")
