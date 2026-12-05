import hashlib
import secrets
from hmac import compare_digest


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024**2)
    return f"scrypt-v1:{salt.hex()}:{digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    version, salt, digest = encoded.split(":")
    if version != "scrypt-v1":
        return False
    actual = hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=1, maxmem=64 * 1024**2
    )
    return compare_digest(actual, bytes.fromhex(digest))


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
