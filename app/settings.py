import os


def secret_key() -> str:
    value = os.getenv("APP_SECRET_KEY", "")
    if len(value) < 32:
        raise RuntimeError("APP_SECRET_KEY must be at least 32 characters")
    return value


def access_token_minutes() -> int:
    return max(1, int(os.getenv("ACCESS_TOKEN_MINUTES", "30")))
