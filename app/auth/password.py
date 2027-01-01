"""Password hashing + constant-time verification (bcrypt)."""

import base64
import hashlib
import hmac

import bcrypt

from ._core import BCRYPT_ROUNDS

_BCRYPT_MAX_BYTES = 72
_PREHASH_LABEL = b"ephemera-bcrypt-prehash-v1"


def _bcrypt_input(password: str) -> bytes:
    """Bytes to hand to bcrypt, which rejects anything over 72 bytes.

    Longer inputs are condensed first so that every byte counts. Shorter ones
    pass through unchanged, which keeps hashes stored before this valid. The
    label keeps the digest from matching a plain SHA-256 leaked elsewhere, and
    base64 keeps NUL bytes out of bcrypt. bcrypt is still the slow hash.
    """
    raw = password.encode()
    if len(raw) <= _BCRYPT_MAX_BYTES:
        return raw
    return base64.b64encode(hmac.digest(_PREHASH_LABEL, raw, hashlib.sha256))


def hash_password(password: str) -> str:
    return bcrypt.hashpw(
        _bcrypt_input(password), bcrypt.gensalt(rounds=BCRYPT_ROUNDS)
    ).decode()


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_bcrypt_input(password), stored_hash.encode())
    except ValueError:
        return False
