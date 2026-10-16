import hashlib
import os

from database import DB_PASSWORD


def token_signing_key() -> bytes:
    """Derive the token key from the database credential already configured by database.py."""
    context = b"Preschool Connect access token signing key v1\0"
    return hashlib.sha256(context + DB_PASSWORD.encode("utf-8")).digest()


def access_token_minutes() -> int:
    return max(1, int(os.getenv("ACCESS_TOKEN_MINUTES", "30")))
