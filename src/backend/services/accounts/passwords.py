import hashlib
import hmac
import secrets

from backend.services.accounts.digits import normalize_digits

ITERATIONS = 310_000


def hash_password(password: str) -> str:
    password = normalize_digits(password)
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt}${digest.hex()}"


def _matches(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, expected = stored.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
    except ValueError:
        return False
    return hmac.compare_digest(digest.hex(), expected)


def verify_password(password: str, stored: str) -> bool:
    # Digits are read in either script. Hashes made before that rule kept the typed digits,
    # so the password as typed is the second try.
    return _matches(normalize_digits(password), stored) or _matches(password, stored)

