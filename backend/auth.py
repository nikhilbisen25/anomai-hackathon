"""Authentication and role-based access control.

What this replaces: the previous "login" matched substrings in the email
address to pick a role, never checked the password at all, and stored the result
in localStorage. Anything calling the API directly bypassed it entirely.

The rule this module exists to enforce: **scoping happens on the server.**
Filtering rows in React is presentation, not access control. A marketer scoped to
Apple who calls /api/data?dataset=client_nike.csv gets a 403, not Nike's data.

Scope of what this is: a demo-grade auth system, honestly built.
  * Passwords are PBKDF2-SHA256 with a per-user salt, never stored or compared
    in plaintext, and compared with hmac.compare_digest.
  * Tokens are HMAC-SHA256 signed and carry an expiry.
  * The signing secret comes from ANOMAI_AUTH_SECRET. If it is unset a random
    one is generated per process and a warning is logged -- tokens then die on
    restart, which is the safe failure.

What it is NOT: there is no refresh-token rotation, no password reset, no
account lockout, no revocation list, and users are seeded in code rather than
stored in a database. Do not put this in front of real customer data without
replacing the user store and adding those.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from typing import Any, Dict, List, Optional

from fastapi import Depends, Header, HTTPException

log = logging.getLogger("anomai.auth")

TOKEN_TTL_SECONDS = int(os.environ.get("ANOMAI_TOKEN_TTL", "28800"))  # 8h
PBKDF2_ROUNDS = 200_000

ROLE_ADMIN = "admin"
ROLE_MARKETER = "marketer"


def _secret() -> bytes:
    configured = os.environ.get("ANOMAI_AUTH_SECRET", "").strip()
    if configured:
        return configured.encode("utf-8")
    global _EPHEMERAL_SECRET
    if _EPHEMERAL_SECRET is None:
        _EPHEMERAL_SECRET = secrets.token_bytes(32)
        log.warning(
            "ANOMAI_AUTH_SECRET is not set. Using a random per-process secret, so "
            "every issued token becomes invalid when this process restarts. Set it "
            "before deploying."
        )
    return _EPHEMERAL_SECRET


_EPHEMERAL_SECRET: Optional[bytes] = None


# --- Tenancy ---------------------------------------------------------------
# Which brand owns which campaigns and which dataset file. This is the entire
# authorisation model: a marketer sees exactly one brand's slice.

BRANDS: Dict[str, Dict[str, Any]] = {
    "Nike": {
        "datasets": ["client_nike.csv"],
        "campaigns": ["CMP_0001", "CMP_0002", "CMP_0003", "CMP_0004"],
    },
    "Apple": {
        "datasets": ["client_apple.csv"],
        "campaigns": ["CMP_0005", "CMP_0006", "CMP_0007"],
    },
    "Spotify": {
        "datasets": ["client_spotify.csv"],
        "campaigns": ["CMP_0008", "CMP_0009", "CMP_0010"],
    },
}

ALL_DATASETS = sorted({d for b in BRANDS.values() for d in b["datasets"]})
ALL_CAMPAIGNS = sorted({c for b in BRANDS.values() for c in b["campaigns"]})


# --- Password hashing ------------------------------------------------------


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds, salt_b64, digest_b64 = encoded.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        expected = base64.b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), base64.b64decode(salt_b64), int(rounds)
        )
    except Exception:
        return False
    # Constant time: a timing difference here leaks password prefixes.
    return hmac.compare_digest(expected, actual)


# --- User store ------------------------------------------------------------
# Seeded in code. Passwords are overridable via env so a deployment is not stuck
# with the documented demo credentials.

_SEED = [
    ("admin@anomai.io", "ANOMAI_PW_ADMIN", "admin", "Priya Raghavan", ROLE_ADMIN, None),
    ("nike@anomai.io", "ANOMAI_PW_NIKE", "nike", "Alex Morgan", ROLE_MARKETER, "Nike"),
    ("apple@anomai.io", "ANOMAI_PW_APPLE", "apple", "Dana Whitfield", ROLE_MARKETER, "Apple"),
    ("spotify@anomai.io", "ANOMAI_PW_SPOTIFY", "spotify", "Sam Okonkwo", ROLE_MARKETER, "Spotify"),
]

USERS: Dict[str, Dict[str, Any]] = {}
for email, env_key, default_pw, name, role, brand in _SEED:
    USERS[email] = {
        "email": email,
        "name": name,
        "role": role,
        "brand": brand,
        "password_hash": hash_password(os.environ.get(env_key, default_pw)),
    }


def scope_for(user: Dict[str, Any]) -> Dict[str, Any]:
    """What this user is allowed to see. Admin gets everything."""
    if user["role"] == ROLE_ADMIN:
        return {"brands": sorted(BRANDS), "datasets": ALL_DATASETS, "campaigns": ALL_CAMPAIGNS}
    brand = user.get("brand")
    config = BRANDS.get(brand, {"datasets": [], "campaigns": []})
    return {
        "brands": [brand] if brand else [],
        "datasets": list(config["datasets"]),
        "campaigns": list(config["campaigns"]),
    }


def public_user(user: Dict[str, Any]) -> Dict[str, Any]:
    """User shape safe to return over the wire. Never includes the hash."""
    scope = scope_for(user)
    return {
        "email": user["email"],
        "name": user["name"],
        "role": user["role"],
        "brand": user.get("brand"),
        "scope": scope,
        "is_admin": user["role"] == ROLE_ADMIN,
    }


# --- Tokens ----------------------------------------------------------------


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def issue_token(user: Dict[str, Any]) -> str:
    payload = {
        "sub": user["email"],
        "role": user["role"],
        "brand": user.get("brand"),
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    body = _b64e(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
    signature = _b64e(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{signature}"


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify signature and expiry. Returns None on anything suspicious."""
    try:
        body, signature = token.split(".")
        expected = _b64e(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(expected, signature):
            return None
        payload = json.loads(_b64d(body))
    except Exception:
        return None
    if int(payload.get("exp", 0)) < time.time():
        return None
    return payload


def authenticate(email: str, password: str) -> Optional[Dict[str, Any]]:
    user = USERS.get((email or "").strip().lower())
    if not user:
        # Hash anyway so a missing account and a wrong password take the same
        # time; otherwise the endpoint becomes an account enumeration oracle.
        hash_password(password or "")
        return None
    if not verify_password(password or "", user["password_hash"]):
        return None
    return user


# --- FastAPI dependencies --------------------------------------------------


async def current_user(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    payload = decode_token(authorization.split(" ", 1)[1].strip())
    if not payload:
        raise HTTPException(status_code=401, detail="Your session has expired. Sign in again.")
    user = USERS.get(payload["sub"])
    if not user:
        raise HTTPException(status_code=401, detail="This account no longer exists.")
    return user


async def optional_user(authorization: Optional[str] = Header(default=None)) -> Optional[Dict[str, Any]]:
    """For endpoints that scope their response but stay readable when signed out."""
    try:
        return await current_user(authorization)
    except HTTPException:
        return None


async def require_admin(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    if user["role"] != ROLE_ADMIN:
        raise HTTPException(
            status_code=403,
            detail="Administrator access is required for this view.",
        )
    return user


# --- Authorisation checks --------------------------------------------------


def assert_dataset_allowed(user: Optional[Dict[str, Any]], dataset: str) -> None:
    """Raise 403 unless this user may read this brand's dataset.

    Called by the data endpoints. This is the check the old client-side login
    had no equivalent of.
    """
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    allowed = scope_for(user)["datasets"]
    if dataset not in allowed:
        raise HTTPException(
            status_code=403,
            detail=(
                f"Your account is scoped to {', '.join(scope_for(user)['brands']) or 'no brands'}. "
                f"'{dataset}' belongs to another brand."
            ),
        )


def allowed_campaigns(user: Optional[Dict[str, Any]]) -> List[str]:
    """Campaign IDs this user may see. Empty list means signed out."""
    if user is None:
        return []
    return scope_for(user)["campaigns"]


def default_dataset_for(user: Dict[str, Any]) -> str:
    datasets = scope_for(user)["datasets"]
    return datasets[0] if datasets else ALL_DATASETS[0]
