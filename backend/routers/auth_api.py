"""Sign-in endpoints.

    POST /api/auth/login   email + password -> bearer token
    GET  /api/auth/me      who am I, and what am I scoped to

Demo credentials are deliberately NOT served from an endpoint. They are printed
on the sign-in screen instead, so the API never hands out passwords.
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.auth import (
    authenticate,
    current_user,
    issue_token,
    public_user,
)

log = logging.getLogger("anomai.auth")

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/login")
async def login(body: LoginRequest) -> Dict[str, Any]:
    user = authenticate(body.email, body.password)
    if not user:
        # One message for both "no such account" and "wrong password": telling
        # them apart turns this into an account-enumeration oracle.
        log.info("failed sign-in for %r", (body.email or "")[:64])
        raise HTTPException(status_code=401, detail="That email and password combination is not recognised.")

    log.info("signed in: %s (%s)", user["email"], user["role"])
    return {"token": issue_token(user), "user": public_user(user)}


@router.get("/me")
async def me(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    return public_user(user)
