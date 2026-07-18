import hashlib
import json
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet

from app.core.config import get_settings

_settings = get_settings()
_password_hasher = PasswordHasher()
_fernet = Fernet(_settings.app_encryption_key.encode())


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def needs_rehash(password_hash: str) -> bool:
    return _password_hasher.check_needs_rehash(password_hash)


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def encrypt_secret(plaintext: str) -> str:
    return _fernet.encrypt(plaintext.encode()).decode()


def decrypt_secret(ciphertext: str) -> str:
    return _fernet.decrypt(ciphertext.encode()).decode()


def generate_backup_codes(count: int = 10) -> list[str]:
    return [secrets.token_hex(5) for _ in range(count)]


def hash_backup_codes(codes: list[str]) -> str:
    return json.dumps([hashlib.sha256(c.encode()).hexdigest() for c in codes])


def verify_and_consume_backup_code(code: str, hashed_codes_json: str) -> str | None:
    """유효하면 사용된 코드가 제거된 남은 해시 목록(JSON)을 반환, 아니면 None."""
    hashes: list[str] = json.loads(hashed_codes_json)
    code_hash = hashlib.sha256(code.encode()).hexdigest()
    if code_hash not in hashes:
        return None
    hashes.remove(code_hash)
    return json.dumps(hashes)


def generate_temp_password(length: int = 16) -> str:
    return secrets.token_urlsafe(length)[:length]
