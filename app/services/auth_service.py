"""Authentication and account services."""
import re

import bcrypt

from app.database.db import get_session
from app.repositories.repo import UserRepository

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(Exception):
    pass


def validate_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email or ""))


def validate_password(password: str):
    """Returns (is_valid, message)."""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters."
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain an uppercase letter."
    if not re.search(r"[0-9]", password):
        return False, "Password must contain a number."
    return True, ""


def hash_password(password: str) -> str:
    pw_bytes = password.encode("utf-8")[:72]
    return bcrypt.hashpw(pw_bytes, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    try:
        pw_bytes = password.encode("utf-8")[:72]
        return bcrypt.checkpw(pw_bytes, hashed.encode("utf-8"))
    except Exception:
        return False


def register(full_name: str, email: str, password: str, confirm: str):
    if not full_name or len(full_name.strip()) < 2:
        raise AuthError("Please enter your full name.")
    if not validate_email(email):
        raise AuthError("Please enter a valid email address.")
    if password != confirm:
        raise AuthError("Passwords do not match.")
    ok, msg = validate_password(password)
    if not ok:
        raise AuthError(msg)

    db = get_session()
    repo = UserRepository(db)
    if repo.get_by_email(email):
        raise AuthError("An account with this email already exists.")
    user = repo.create(full_name.strip(), email.strip().lower(), hash_password(password))
    return user


def login(email: str, password: str):
    if not email or not password:
        raise AuthError("Please enter your email and password.")
    db = get_session()
    repo = UserRepository(db)
    user = repo.get_by_email(email.strip())
    if not user or not verify_password(password, user.password_hash):
        raise AuthError("Incorrect email or password.")
    return user


def change_password(user_id: int, current_password: str, new_password: str, confirm: str):
    db = get_session()
    repo = UserRepository(db)
    user = repo.get_by_id(user_id)
    if not user or not verify_password(current_password, user.password_hash):
        raise AuthError("Current password is incorrect.")
    if new_password != confirm:
        raise AuthError("New passwords do not match.")
    ok, msg = validate_password(new_password)
    if not ok:
        raise AuthError(msg)
    repo.update_password(user, hash_password(new_password))


def reset_password(email: str, new_password: str, confirm: str):
    """Simulated 'forgot password' flow for the local desktop prototype."""
    db = get_session()
    repo = UserRepository(db)
    user = repo.get_by_email(email.strip())
    if not user:
        raise AuthError("No account found with that email address.")
    if new_password != confirm:
        raise AuthError("Passwords do not match.")
    ok, msg = validate_password(new_password)
    if not ok:
        raise AuthError(msg)
    repo.update_password(user, hash_password(new_password))
    return user
