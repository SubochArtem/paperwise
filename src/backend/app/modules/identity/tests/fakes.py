from urllib.parse import urlencode

from app.shared.google_sign_in import GoogleIdentity, GoogleSignInError


class FakeGoogleSignIn:
    def __init__(self) -> None:
        self.identities: dict[str, GoogleIdentity] = {}
        self.redirect_uris: list[str] = []

    def authorization_url(self, *, state: str, redirect_uri: str) -> str:
        return "https://google.test/auth?" + urlencode(
            {"state": state, "redirect_uri": redirect_uri}
        )

    async def exchange_code(self, *, code: str, redirect_uri: str) -> GoogleIdentity:
        self.redirect_uris.append(redirect_uri)
        if code not in self.identities:
            raise GoogleSignInError("unknown code")
        return self.identities[code]
