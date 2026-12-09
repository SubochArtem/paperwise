from typing import Protocol

from app.shared.google_sign_in import GoogleIdentity


class GoogleSignIn(Protocol):
    def authorization_url(self, *, state: str, redirect_uri: str) -> str: ...

    async def exchange_code(self, *, code: str, redirect_uri: str) -> GoogleIdentity:
        """Raises GoogleSignInError when the code or the returned ID token is not valid."""
        ...
