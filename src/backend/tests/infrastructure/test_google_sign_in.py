from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest

from app.infrastructure.google_sign_in import GoogleOAuthClient
from app.modules.identity.ports import GoogleSignIn
from app.modules.identity.tests.fakes import FakeGoogleSignIn
from app.shared.google_sign_in import GoogleIdentity, GoogleSignInError

REDIRECT_URI = "https://paperwise.test/api/auth/google/callback"
CLAIMS = {"sub": "123", "email": "anna@example.com", "email_verified": True}


def make_client(
    handler: Callable[[httpx2.Request], httpx2.Response],
    claims: Mapping[str, Any] = CLAIMS,
) -> GoogleOAuthClient:
    def verify(token: str, client_id: str) -> Mapping[str, Any]:
        if token != "id-token" or client_id != "client-id":
            raise ValueError("bad token")
        return claims

    return GoogleOAuthClient(
        httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
        "client-id",
        "client-secret",
        verify_token=verify,
    )


def token_response(request: httpx2.Request) -> httpx2.Response:
    return httpx2.Response(200, json={"id_token": "id-token", "access_token": "a"})


def test_authorization_url_asks_for_openid_email() -> None:
    url = make_client(token_response).authorization_url(state="s1", redirect_uri=REDIRECT_URI)

    parts = urlsplit(url)
    query = parse_qs(parts.query)
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == (
        "https://accounts.google.com/o/oauth2/v2/auth"
    )
    assert query["client_id"] == ["client-id"]
    assert query["redirect_uri"] == [REDIRECT_URI]
    assert query["response_type"] == ["code"]
    assert query["scope"] == ["openid email"]
    assert query["state"] == ["s1"]


async def test_exchange_code_posts_the_code_and_verifies_the_id_token() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return token_response(request)

    identity = await make_client(handler).exchange_code(code="c1", redirect_uri=REDIRECT_URI)

    assert identity == GoogleIdentity(subject="123", email="anna@example.com", email_verified=True)
    assert str(seen[0].url) == "https://oauth2.googleapis.com/token"
    form = parse_qs(seen[0].content.decode())
    assert form == {
        "code": ["c1"],
        "client_id": ["client-id"],
        "client_secret": ["client-secret"],
        "redirect_uri": [REDIRECT_URI],
        "grant_type": ["authorization_code"],
    }


@pytest.mark.parametrize(
    ("handler", "claims"),
    [
        (lambda request: httpx2.Response(400, json={"error": "invalid_grant"}), CLAIMS),
        (lambda request: httpx2.Response(200, json={"access_token": "a"}), CLAIMS),
        (lambda request: httpx2.Response(200, json={"id_token": "forged"}), CLAIMS),
        (token_response, {"sub": "123"}),
    ],
)
async def test_exchange_code_errors(
    handler: Callable[[httpx2.Request], httpx2.Response], claims: Mapping[str, Any]
) -> None:
    with pytest.raises(GoogleSignInError):
        await make_client(handler, claims).exchange_code(code="c1", redirect_uri=REDIRECT_URI)


async def test_unverified_email_flag_is_passed_on() -> None:
    claims = {**CLAIMS, "email_verified": False}
    identity = await make_client(token_response, claims).exchange_code(
        code="c1", redirect_uri=REDIRECT_URI
    )
    assert identity.email_verified is False


def test_adapters_satisfy_the_port() -> None:
    adapters: list[GoogleSignIn] = [make_client(token_response), FakeGoogleSignIn()]
    assert len(adapters) == 2
