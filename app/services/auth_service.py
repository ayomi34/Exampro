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


def _supabase_client():
    """Short-timeout client for on-demand password convergence calls.

    These calls happen around interactive sign-in/password actions, so they
    use a tighter timeout than the background sync worker to keep the UI
    responsive when the network is slow.
    """
    from app.services.supabase_client import SupabaseClient
    return SupabaseClient(timeout=6.0)


def _push_cloud_password(user, new_password: str) -> bool:
    """Best-effort mirror of a local password change to Supabase Auth.

    The desktop stays fully usable offline either way.  When this machine
    still holds the linked account's refresh session, the Auth password is
    updated too, so the admin console and future desktop sign-ins keep
    sharing the same credentials instead of silently drifting apart.
    """
    try:
        client = _supabase_client()
        if not client.configured:
            return False
        session = client.session
        cloud_user_id = getattr(user, "cloud_user_id", None)
        if not session or not cloud_user_id or session.user_id != cloud_user_id:
            return False
        client.update_password(new_password)
        return True
    except Exception:
        return False


def _adopt_cloud_password(repo, user, password: str) -> bool:
    """Accept a password that was changed through the admin console.

    An administrator can send a Supabase recovery email; once the student
    sets a new password there, the local bcrypt hash is stale and the
    desktop would lock them out entirely.  The student just proved the
    current cloud password for this account, so accept it and bring the
    local hash back in step — "sign in with the same email and password"
    keeps holding in both directions.
    """
    try:
        client = _supabase_client()
        if not client.configured or not getattr(user, "email", None):
            return False
        client.sign_in(user.email, password)
    except Exception:
        return False
    repo.update_password(user, hash_password(password))
    return True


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
    user = repo.get_by_identifier(email)
    if user and verify_password(password, user.password_hash):
        return user
    if user and _adopt_cloud_password(repo, user, password):
        return user
    raise AuthError("Incorrect email or password.")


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
    # Keep the Supabase Auth password in step so the admin console and the
    # next desktop sign-in keep using the same credentials. Best-effort:
    # offline, the local change stands and the background sync sign-in
    # reconciles on the next login.
    _push_cloud_password(user, new_password)


def reset_password(email: str, new_password: str, confirm: str):
    """Local 'forgot password' flow, mirrored to Supabase Auth when linked."""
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
    _push_cloud_password(user, new_password)
    return user
