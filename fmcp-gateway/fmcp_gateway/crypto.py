"""Symmetric encryption for upstream credentials at rest, and token hashing.

Upstream auth secrets (bearer tokens, OAuth client secrets, custom headers) are
stored Fernet-encrypted in the DB and only decrypted in-process when assembling a
proxy client. PAT tokens are stored as SHA-256 hashes; the plaintext is shown to
the user exactly once at creation.
"""

from __future__ import annotations

import hashlib

from cryptography.fernet import Fernet

from .config import get_settings


def _fernet() -> Fernet:
    key = get_settings().auth_encryption_key
    if not key:
        raise RuntimeError("AUTH_ENCRYPTION_KEY is not set; cannot encrypt/decrypt secrets")
    return Fernet(key.encode())


def encrypt(plaintext: str) -> str:
    """Encrypt a UTF-8 string, returning a URL-safe token."""
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt(token: str) -> str:
    """Decrypt a token produced by :func:`encrypt`."""
    return _fernet().decrypt(token.encode()).decode()


def hash_token(plaintext: str) -> str:
    """Stable SHA-256 hash used for PAT lookup (never reversible)."""
    return hashlib.sha256(plaintext.encode()).hexdigest()
