"""Opaque, expiring server-side sessions. Login attempts bounded per workspace."""

import hashlib
import hmac
import secrets
from collections import deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request, Response

from .config import Settings
from .schema import Credentials

SESSION = "deploygrid_session"
TTL = 8 * 3600


def fingerprint(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()


class Auth:
    def __init__(self, settings: Settings):
        self.sessions: dict[bytes, float] = {}
        self.settings = settings
        self.failures: deque[float] = deque()
        self.lock = Lock()

    def login(self, creds: Credentials, response: Response) -> dict:
        with self.lock:
            now = monotonic()
            while self.failures and self.failures[0] < now - 60:
                self.failures.popleft()
            if len(self.failures) >= 8:
                raise HTTPException(429, "Too many failed attempts. Try again in one minute.")
            username_ok = hmac.compare_digest(creds.username.encode(), self.settings.username.encode())
            password_ok = hmac.compare_digest(creds.password.encode(), self.settings.password.encode())
            if not (username_ok and password_ok):
                self.failures.append(now)
                raise HTTPException(401, "Invalid username or password.")
            self.failures.clear()
            token = secrets.token_urlsafe(32)
            self.sessions = {k: v for k, v in self.sessions.items() if v > now}
            self.sessions[fingerprint(token)] = now + TTL
        response.set_cookie(SESSION, token, max_age=TTL, httponly=True, samesite="strict",
                            secure=self.settings.secure, path="/api/v1")
        return {"username": self.settings.username}

    def require(self, request: Request) -> None:
        key = fingerprint(request.cookies.get(SESSION, ""))
        with self.lock:
            if self.sessions.get(key, 0) <= monotonic():
                self.sessions.pop(key, None)
                raise HTTPException(401, "Sign in to access this workspace.")

    def logout(self, request: Request, response: Response) -> dict:
        with self.lock:
            self.sessions.pop(fingerprint(request.cookies.get(SESSION, "")), None)
        response.delete_cookie(SESSION, path="/api/v1", httponly=True, secure=self.settings.secure, samesite="strict")
        return {"ok": True}
