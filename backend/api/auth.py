"""Authentification du dashboard (utilisateur unique) : mot de passe -> jeton JWT signé."""
from __future__ import annotations

import hmac
import time
from collections import defaultdict, deque

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..config import get_settings

ALGO = "HS256"
_bearer = HTTPBearer(auto_error=False)
_attempts: dict[str, deque] = defaultdict(deque)
MAX_ATTEMPTS, WINDOW = 5, 300  # 5 essais / 5 min / IP


def _secret() -> str:
    s = get_settings()
    if not s.secret_key or len(s.secret_key) < 16:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "SECRET_KEY absente ou trop courte dans .env (16 caractères minimum)")
    return s.secret_key


def check_rate_limit(ip: str):
    now = time.monotonic()
    q = _attempts[ip]
    while q and now - q[0] > WINDOW:
        q.popleft()
    if len(q) >= MAX_ATTEMPTS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Trop de tentatives, réessaie plus tard")
    q.append(now)


def reset_rate_limit():
    _attempts.clear()


def verify_password(password: str) -> bool:
    expected = get_settings().dashboard_password
    if not expected:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "DASHBOARD_PASSWORD non défini dans .env")
    return hmac.compare_digest(password.encode(), expected.encode())


def create_token() -> tuple[str, int]:
    ttl = get_settings().token_ttl_hours * 3600
    exp = int(time.time()) + ttl
    return jwt.encode({"sub": "owner", "exp": exp, "iat": int(time.time())}, _secret(), algorithm=ALGO), exp


def require_auth(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    token = creds.credentials if creds else request.cookies.get("vsb_token")
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentification requise",
                            headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = jwt.decode(token, _secret(), algorithms=[ALGO])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expirée")
    except jwt.InvalidTokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Jeton invalide")
    if payload.get("sub") != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Accès refusé")
    return "owner"


def require_ingest_key(x_ingest_key: str = Header(default="")) -> None:
    expected = get_settings().ingest_api_key
    if not expected or len(expected) < 16:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "INGEST_API_KEY non configurée (16 caractères min.)")
    if not hmac.compare_digest(x_ingest_key.encode(), expected.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Clé d'ingestion invalide")
