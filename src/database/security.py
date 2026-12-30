"""Password hashing with scrypt from the standard library. Plain passwords are never stored."""

import hashlib
import hmac
import os

_N, _R, _P = 2 ** 14, 8, 1
MIN_PASSWORD_LENGTH = 12


def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${digest.hex()}"


def verify_password(password, stored):
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p))
    except (ValueError, UnicodeEncodeError):
        return False
    return scheme == "scrypt" and hmac.compare_digest(actual.hex(), digest)


# Checked when the email is unknown, so that response time does not reveal which emails exist.
DUMMY_HASH = hash_password("not-a-real-password")
