import base64
import hashlib
import hmac
import json
import secrets
import time

from fastapi import HTTPException

from backend.app.settings import access_token_minutes, token_signing_key

ROUNDS = 600_000


def _enc(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _dec(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ROUNDS)
    return f"pbkdf2_sha256${ROUNDS}${_enc(salt)}${_enc(digest)}"


def verify_password(password: str, encoded: str) -> bool:
    if encoded.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            import bcrypt

            return bcrypt.checkpw(password.encode("utf-8"), encoded.encode("ascii"))
        except (ImportError, ValueError, TypeError, UnicodeEncodeError):
            return False
    try:
        algorithm, rounds, salt, expected = encoded.split("$", 3)
        rounds = int(rounds)
        if algorithm != "pbkdf2_sha256" or not 100_000 <= rounds <= 2_000_000:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), _dec(salt), rounds)
        return hmac.compare_digest(actual, _dec(expected))
    except (ValueError, TypeError):
        return False


def needs_password_rehash(encoded: str) -> bool:
    return encoded.startswith(("$2a$", "$2b$", "$2y$"))


def create_token(user_id: int) -> tuple[str, int]:
    duration = access_token_minutes() * 60
    now = int(time.time())
    head = _enc(b'{"alg":"HS256","typ":"JWT"}')
    body = _enc(json.dumps({"sub": str(user_id), "iat": now, "exp": now + duration}, separators=(",", ":")).encode())
    msg = f"{head}.{body}".encode()
    sig = hmac.new(token_signing_key(), msg, hashlib.sha256).digest()
    return f"{head}.{body}.{_enc(sig)}", duration


def decode_token(token: str) -> int:
    try:
        head, body, signature = token.split(".")
        msg = f"{head}.{body}".encode()
        expected = hmac.new(token_signing_key(), msg, hashlib.sha256).digest()
        claims = json.loads(_dec(body))
        metadata = json.loads(_dec(head))
        if metadata.get("alg") != "HS256" or not hmac.compare_digest(expected, _dec(signature)):
            raise ValueError
        if int(claims["exp"]) <= int(time.time()):
            raise ValueError
        return int(claims["sub"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError, AttributeError) as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired access token") from exc
