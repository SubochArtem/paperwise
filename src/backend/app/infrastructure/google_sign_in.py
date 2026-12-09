import asyncio
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import urlencode

import httpx2
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import id_token

from app.shared.google_sign_in import GoogleIdentity, GoogleSignInError

AUTHORIZATION_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPES = "openid email"
TIMEOUT_SECONDS = 15.0

# (id token, client id) -> verified claims; blocking, it may fetch Google's signing keys.
type TokenVerifier = Callable[[str, str], Mapping[str, Any]]


def verify_google_id_token(token: str, client_id: str) -> Mapping[str, Any]:
    claims: Mapping[str, Any] = id_token.verify_oauth2_token(  # type: ignore[no-untyped-call]
        token, Request(), client_id, clock_skew_in_seconds=10
    )
    return claims


class GoogleOAuthClient:
    def __init__(
        self,
        client: httpx2.AsyncClient,
        client_id: str,
        client_secret: str,
        verify_token: TokenVerifier = verify_google_id_token,
    ) -> None:
        self._client = client
        self._client_id = client_id
        self._client_secret = client_secret
        self._verify_token = verify_token

    def authorization_url(self, *, state: str, redirect_uri: str) -> str:
        query = urlencode(
            {
                "client_id": self._client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": SCOPES,
                "state": state,
                "prompt": "select_account",
            }
        )
        return f"{AUTHORIZATION_URL}?{query}"

    async def exchange_code(self, *, code: str, redirect_uri: str) -> GoogleIdentity:
        try:
            response = await self._client.post(
                TOKEN_URL,
                data={
                    "code": code,
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
        except httpx2.HTTPError as error:
            raise GoogleSignInError(f"Token request failed: {error}") from error
        if response.status_code != httpx2.codes.OK:
            raise GoogleSignInError(f"Token request failed: {response.status_code}")
        token = response.json().get("id_token")
        if not isinstance(token, str):
            raise GoogleSignInError("Token response has no id_token")

        try:
            claims = await asyncio.to_thread(self._verify_token, token, self._client_id)
        except (GoogleAuthError, ValueError) as error:
            raise GoogleSignInError(f"Invalid ID token: {error}") from error
        subject, email = claims.get("sub"), claims.get("email")
        if not isinstance(subject, str) or not isinstance(email, str):
            raise GoogleSignInError("ID token has no subject or email")
        return GoogleIdentity(
            subject=subject, email=email, email_verified=claims.get("email_verified") is True
        )


@asynccontextmanager
async def open_google_sign_in(
    client_id: str, client_secret: str
) -> AsyncIterator[GoogleOAuthClient]:
    async with httpx2.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
        yield GoogleOAuthClient(client, client_id, client_secret)
