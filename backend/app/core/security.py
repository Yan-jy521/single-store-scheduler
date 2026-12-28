import hashlib
import secrets

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_password_hasher = PasswordHasher(type=Type.ID)


def hash_secret(value: str) -> str:
    return _password_hasher.hash(value)


def verify_secret(value: str, digest: str) -> bool:
    try:
        return _password_hasher.verify(digest, value)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
