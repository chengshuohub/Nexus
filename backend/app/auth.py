"""OAuth2 password-flow authentication with database-backed users.

Passwords are hashed with PBKDF2-HMAC-SHA256 (stdlib only). Access tokens are
HS256 JWTs signed with a secret from VPS_PANEL_SECRET, or a random secret
generated once and persisted in app_metadata.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Optional

ROLES = ("viewer", "operator", "admin")
TOKEN_TTL_SECONDS = 7 * 24 * 3600
_PBKDF2_ITERATIONS = 600_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt, _PBKDF2_ITERATIONS
    )
    return "pbkdf2_sha256${}${}${}".format(
        _PBKDF2_ITERATIONS,
        base64.b64encode(salt).decode(),
        base64.b64encode(digest).decode(),
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt_b64, digest_b64 = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), base64.b64decode(salt_b64), int(iterations)
        )
        return secrets.compare_digest(digest, base64.b64decode(digest_b64))
    except (ValueError, TypeError):
        return False


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


class TokenService:
    """Issues and verifies HS256 JWT access tokens."""

    def __init__(self, provider) -> None:
        self.provider = provider
        self._secret: Optional[bytes] = None

    def _get_secret(self) -> bytes:
        if self._secret is None:
            env_secret = os.environ.get("VPS_PANEL_SECRET", "")
            if env_secret:
                self._secret = env_secret.encode()
            else:
                stored = self.provider.get_metadata("jwt_secret")
                if not stored:
                    stored = secrets.token_urlsafe(48)
                    self.provider.set_metadata("jwt_secret", stored)
                self._secret = stored.encode()
        return self._secret

    def issue(self, user: dict) -> str:
        now = int(time.time())
        header = {"alg": "HS256", "typ": "JWT"}
        payload = {
            "sub": str(user["id"]),
            "username": user["username"],
            "role": user["role"],
            "iat": now,
            "exp": now + TOKEN_TTL_SECONDS,
        }
        signing_input = "{}.{}".format(
            _b64url(json.dumps(header).encode()),
            _b64url(json.dumps(payload).encode()),
        )
        signature = hmac.new(
            self._get_secret(), signing_input.encode(), hashlib.sha256
        ).digest()
        return "{}.{}".format(signing_input, _b64url(signature))

    def verify(self, token: str) -> Optional[dict]:
        try:
            header_b64, payload_b64, signature_b64 = token.split(".")
            signing_input = "{}.{}".format(header_b64, payload_b64)
            expected = hmac.new(
                self._get_secret(), signing_input.encode(), hashlib.sha256
            ).digest()
            if not secrets.compare_digest(expected, _b64url_decode(signature_b64)):
                return None
            payload = json.loads(_b64url_decode(payload_b64))
            if int(payload.get("exp", 0)) < time.time():
                return None
            return payload
        except (ValueError, TypeError, KeyError):
            return None


# -- TOTP two-factor (RFC 6238, stdlib only) --------------------------------
def generate_totp_secret() -> str:
    """160-bit base32 secret, the size authenticator apps expect."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _totp_at(secret: str, counter: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, counter.to_bytes(8, "big"), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (int.from_bytes(digest[offset:offset + 4], "big") & 0x7FFFFFFF) % 1_000_000
    return "{:06d}".format(code)


def verify_totp(secret: str, code: str, at: Optional[float] = None) -> bool:
    """Accept the current 30s step plus one step either side for clock drift."""
    code = (code or "").strip().replace(" ", "")
    if len(code) != 6 or not code.isdigit() or not secret:
        return False
    counter = int((time.time() if at is None else at) // 30)
    try:
        return any(
            secrets.compare_digest(_totp_at(secret, counter + delta), code)
            for delta in (-1, 0, 1)
        )
    except (ValueError, TypeError):
        return False


def totp_uri(secret: str, username: str, issuer: str = "Nexus") -> str:
    import urllib.parse

    label = urllib.parse.quote("{}:{}".format(issuer, username))
    query = urllib.parse.urlencode({
        "secret": secret, "issuer": issuer, "algorithm": "SHA1",
        "digits": 6, "period": 30,
    })
    return "otpauth://totp/{}?{}".format(label, query)
