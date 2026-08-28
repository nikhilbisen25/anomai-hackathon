"""Authentication and role-based access control.

The property under test is that scoping is enforced on the SERVER. The previous
implementation matched substrings in the email to pick a role, never verified the
password, and stored the result in localStorage -- so every check could be
bypassed by editing devtools or calling the API directly.

These tests therefore call the API layer directly, the way an attacker would,
rather than going through the UI.
"""

import asyncio
import time

import pytest
from fastapi import HTTPException

from backend import auth
from backend.routers import channels as channels_api


def login(email: str, password: str):
    user = auth.authenticate(email, password)
    assert user is not None, f"expected {email} to authenticate"
    return auth.issue_token(user), user


def bearer(token: str) -> str:
    return f"Bearer {token}"


# --- Passwords -------------------------------------------------------------


def test_password_is_hashed_never_stored_plaintext():
    for email, record in auth.USERS.items():
        stored = record["password_hash"]
        assert stored.startswith("pbkdf2_sha256$"), f"{email} is not using PBKDF2"
        assert "admin" not in stored and "nike" not in stored, "plaintext leaked into the hash field"
        assert "password" not in record, f"{email} carries a plaintext password field"


def test_hash_is_salted_so_identical_passwords_differ():
    a = auth.hash_password("same-password")
    b = auth.hash_password("same-password")
    assert a != b, "identical passwords produced identical hashes; salt is missing"
    assert auth.verify_password("same-password", a)
    assert auth.verify_password("same-password", b)


def test_verify_rejects_wrong_password_and_malformed_hashes():
    encoded = auth.hash_password("correct-horse")
    assert auth.verify_password("correct-horse", encoded) is True
    assert auth.verify_password("wrong", encoded) is False
    assert auth.verify_password("correct-horse", "not-a-hash") is False
    assert auth.verify_password("correct-horse", "") is False


def test_public_user_never_exposes_the_hash():
    user = auth.USERS["admin@anomai.io"]
    payload = auth.public_user(user)
    assert "password_hash" not in payload
    assert "pbkdf2" not in str(payload)


# --- Sign-in ---------------------------------------------------------------


def test_correct_credentials_authenticate():
    assert auth.authenticate("admin@anomai.io", "admin") is not None
    assert auth.authenticate("apple@anomai.io", "apple") is not None


def test_wrong_password_is_rejected():
    assert auth.authenticate("admin@anomai.io", "not-the-password") is None
    assert auth.authenticate("admin@anomai.io", "") is None


def test_unknown_account_is_rejected():
    assert auth.authenticate("nobody@example.com", "anything") is None


def test_email_is_case_and_whitespace_insensitive():
    assert auth.authenticate("  ADMIN@ANOMAI.IO ", "admin") is not None


# --- Tokens ----------------------------------------------------------------


def test_token_round_trips():
    token, user = login("nike@anomai.io", "nike")
    payload = auth.decode_token(token)
    assert payload["sub"] == "nike@anomai.io"
    assert payload["role"] == auth.ROLE_MARKETER


def test_tampered_token_is_rejected():
    """Flipping the payload without the secret must not grant admin."""
    token, _ = login("nike@anomai.io", "nike")
    body, signature = token.split(".")

    forged_body = auth._b64e(
        b'{"brand":null,"exp":9999999999,"role":"admin","sub":"nike@anomai.io"}'
    )
    assert auth.decode_token(f"{forged_body}.{signature}") is None, "signature check did not hold"


def test_garbage_tokens_are_rejected():
    for bad in ["", "nonsense", "a.b", "a.b.c", "....", "Bearer"]:
        assert auth.decode_token(bad) is None, bad


def test_expired_token_is_rejected(monkeypatch):
    user = auth.USERS["nike@anomai.io"]
    monkeypatch.setattr(auth, "TOKEN_TTL_SECONDS", -10)
    expired = auth.issue_token(user)
    assert auth.decode_token(expired) is None


# --- The dependency --------------------------------------------------------


def test_missing_or_malformed_authorization_header_is_401():
    for header in [None, "", "Token abc", "Basic abc", "Bearer"]:
        with pytest.raises(HTTPException) as exc:
            asyncio.run(auth.current_user(authorization=header))
        assert exc.value.status_code == 401


def test_valid_header_resolves_the_user():
    token, _ = login("spotify@anomai.io", "spotify")
    user = asyncio.run(auth.current_user(authorization=bearer(token)))
    assert user["email"] == "spotify@anomai.io"


def test_require_admin_blocks_marketers():
    marketer = auth.USERS["nike@anomai.io"]
    with pytest.raises(HTTPException) as exc:
        asyncio.run(auth.require_admin(user=marketer))
    assert exc.value.status_code == 403

    admin = auth.USERS["admin@anomai.io"]
    assert asyncio.run(auth.require_admin(user=admin))["role"] == auth.ROLE_ADMIN


# --- Scope -----------------------------------------------------------------


def test_admin_scope_covers_every_brand():
    scope = auth.scope_for(auth.USERS["admin@anomai.io"])
    assert set(scope["brands"]) == set(auth.BRANDS)
    assert set(scope["datasets"]) == set(auth.ALL_DATASETS)
    assert set(scope["campaigns"]) == set(auth.ALL_CAMPAIGNS)


def test_marketer_scope_is_one_brand_only():
    scope = auth.scope_for(auth.USERS["apple@anomai.io"])
    assert scope["brands"] == ["Apple"]
    assert scope["datasets"] == ["client_apple.csv"]
    assert "CMP_0001" not in scope["campaigns"], "Apple must not see Nike campaigns"


def test_brand_campaign_sets_do_not_overlap():
    seen = set()
    for brand, config in auth.BRANDS.items():
        overlap = seen & set(config["campaigns"])
        assert not overlap, f"{brand} shares campaigns {overlap} with another brand"
        seen |= set(config["campaigns"])


# --- Dataset authorisation: the check the old login had no equivalent of ----


def test_marketer_cannot_read_another_brands_dataset():
    apple = auth.USERS["apple@anomai.io"]
    with pytest.raises(HTTPException) as exc:
        auth.assert_dataset_allowed(apple, "client_nike.csv")
    assert exc.value.status_code == 403
    assert "another brand" in exc.value.detail


def test_marketer_can_read_their_own_dataset():
    apple = auth.USERS["apple@anomai.io"]
    auth.assert_dataset_allowed(apple, "client_apple.csv")  # must not raise


def test_admin_can_read_every_dataset():
    admin = auth.USERS["admin@anomai.io"]
    for dataset in auth.ALL_DATASETS:
        auth.assert_dataset_allowed(admin, dataset)


def test_signed_out_requests_are_401_not_403():
    with pytest.raises(HTTPException) as exc:
        auth.assert_dataset_allowed(None, "client_nike.csv")
    assert exc.value.status_code == 401


def test_unknown_dataset_is_refused_rather_than_served():
    admin = auth.USERS["admin@anomai.io"]
    with pytest.raises(HTTPException) as exc:
        auth.assert_dataset_allowed(admin, "../../etc/passwd")
    assert exc.value.status_code == 403


# --- Row-level scoping on the channel API ----------------------------------


def _skip_without_data(result):
    if isinstance(result, dict) and result.get("note"):
        pytest.skip("channel CSVs not generated in this working tree")


def test_channel_stats_are_scoped_to_the_users_campaigns():
    admin = auth.USERS["admin@anomai.io"]
    apple = auth.USERS["apple@anomai.io"]

    admin_view = asyncio.run(channels_api.list_channels(user=admin))
    apple_view = asyncio.run(channels_api.list_channels(user=apple))

    admin_paid = next(c for c in admin_view["channels"] if c["key"] == "paid")
    apple_paid = next(c for c in apple_view["channels"] if c["key"] == "paid")
    if admin_paid["stats"]["rows"] == 0:
        pytest.skip("channel CSVs not generated in this working tree")

    assert apple_paid["stats"]["rows"] < admin_paid["stats"]["rows"], (
        "a marketer saw as many rows as the admin; scoping did not apply"
    )
    assert apple_paid["stats"]["rows"] > 0, "Apple should still see its own campaigns"


def test_channel_sample_rows_never_leak_another_brand():
    apple = auth.USERS["apple@anomai.io"]
    try:
        detail = asyncio.run(channels_api.channel_detail("paid", sample=50, user=apple))
    except HTTPException as exc:
        if exc.status_code == 404:
            pytest.skip("channel CSVs not generated in this working tree")
        raise

    permitted = set(auth.scope_for(apple)["campaigns"])
    leaked = {r["campaign_id"] for r in detail["sample_rows"]} - permitted
    assert not leaked, f"sample rows leaked campaigns outside the user's scope: {leaked}"


def test_incidents_are_scoped_per_user():
    admin = auth.USERS["admin@anomai.io"]
    nike = auth.USERS["nike@anomai.io"]

    admin_result = asyncio.run(channels_api.cross_channel_incidents(user=admin))
    _skip_without_data(admin_result)
    nike_result = asyncio.run(channels_api.cross_channel_incidents(user=nike))

    permitted = set(auth.scope_for(nike)["campaigns"])
    for incident in nike_result["incidents"]:
        assert incident["campaign_id"] in permitted, (
            f"{incident['campaign_id']} is outside this user's scope"
        )
    assert admin_result["total_correlated"] >= nike_result["total_correlated"]


def test_spotify_marketer_sees_none_of_nikes_incidents():
    """CMP_0002's checkout outage belongs to Nike and must not reach Spotify."""
    spotify = auth.USERS["spotify@anomai.io"]
    result = asyncio.run(channels_api.cross_channel_incidents(user=spotify))
    _skip_without_data(result)
    assert all(i["campaign_id"] != "CMP_0002" for i in result["incidents"])


# --- Every route must be protected -----------------------------------------
# Structural, so a route added later cannot quietly ship unauthenticated.

# Deliberately public. Everything else must require a bearer token.
PUBLIC_ROUTES = {"/api/auth/login", "/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}


def _api_routes():
    from backend.main import app

    for route in app.routes:
        path = getattr(route, "path", "")
        if not path.startswith("/api/"):
            continue
        if path in PUBLIC_ROUTES:
            continue
        yield path, route


def test_every_api_route_requires_authentication():
    """Regression: only /api/data was protected, so /api/agent_flow_status and
    the SQL console were readable by anyone who knew the URL."""
    unprotected = []
    for path, route in _api_routes():
        params = getattr(getattr(route, "dependant", None), "dependencies", [])
        names = {getattr(d.call, "__name__", "") for d in params if d.call}
        # current_user may be reached directly or via a wrapper dependency.
        source = ""
        endpoint = getattr(route, "endpoint", None)
        if endpoint is not None:
            import inspect
            try:
                source = inspect.getsource(endpoint)
            except (OSError, TypeError):
                source = ""
        if "current_user" not in names and "current_user" not in source:
            unprotected.append(path)

    assert not unprotected, f"these API routes accept unauthenticated requests: {sorted(set(unprotected))}"


def test_dataset_taking_routes_also_check_scope():
    """Requiring a token is not enough: the token's brand must be checked too."""
    import inspect

    from backend import main

    for fn in [main.get_data, main.get_agent_flow_status, main.orchestrate_agents]:
        source = inspect.getsource(fn)
        assert "assert_dataset_allowed" in source, (
            f"{fn.__name__} takes a dataset but never checks it against the caller's scope"
        )


def test_sql_console_refuses_another_brands_dataset():
    import inspect

    from backend import main

    source = inspect.getsource(main.run_custom_query)
    assert "scope_for" in source and "403" in source


def test_switch_account_refuses_another_brand():
    import inspect

    from backend import main

    source = inspect.getsource(main.switch_account_endpoint)
    assert "scope_for" in source and "403" in source
