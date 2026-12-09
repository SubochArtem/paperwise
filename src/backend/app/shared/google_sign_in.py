from dataclasses import dataclass


@dataclass(frozen=True)
class GoogleIdentity:
    subject: str
    email: str
    email_verified: bool


class GoogleSignInError(Exception):
    pass
