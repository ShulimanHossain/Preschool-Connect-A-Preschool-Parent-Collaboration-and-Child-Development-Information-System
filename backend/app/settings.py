import os


def token_signing_key() -> bytes:
    secret = os.getenv("JWT_SECRET")
    if not secret:
        raise RuntimeError("JWT_SECRET is missing from .env")
    return secret.encode("utf-8")


def access_token_minutes() -> int:
    return max(1, int(os.getenv("ACCESS_TOKEN_MINUTES", "30")))
