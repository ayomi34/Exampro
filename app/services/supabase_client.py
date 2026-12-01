"""Small dependency-free Supabase Auth/PostgREST client for the desktop app.

The React admin app uses ``@supabase/supabase-js`` in the browser.  The
PySide6 application intentionally uses only Python's standard library here:
this keeps the packaged desktop build small and makes a missing network
stack an ordinary offline condition rather than an import failure.

Only the public anon key is accepted.  The service-role key must never be
placed in a desktop build.  Passwords are accepted by ``sign_in`` and
``sign_up`` only for the duration of that call; they are never written to
SQLite, the outbox, logs, or QSettings.  A refresh token is persisted so a
running installation can recover after an app restart without asking the
student to upload a local password hash.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import sys
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


# These are Supabase browser-safe publishable credentials, not a service-role
# secret. Embedding them lets the packaged desktop app sync without requiring
# users to edit an executable. Environment variables or desktop.env still
# override these defaults for another deployment.
DEFAULT_SUPABASE_URL = "https://qgjxuyfeayczoyhxloud.supabase.co"
DEFAULT_SUPABASE_PUBLISHABLE_KEY = "sb_publishable_HXMIMGiO9KB4kS-HbChRow_YVO24o-E"


class SupabaseError(Exception):
    """A structured remote error which the retry worker can classify."""

    def __init__(self, message: str, status: Optional[int] = None, body: Any = None):
        super().__init__(message)
        self.status = status
        self.body = body


class SupabaseAuthError(SupabaseError):
    pass


def is_invalid_credentials(error: SupabaseError) -> bool:
    """True when GoTrue rejected the email/password pair itself.

    A bad password grant comes back as HTTP 400 ``invalid_grant`` with the
    description "Invalid login credentials".  Other auth problems ("Email
    not confirmed", rate limits, …) share the 400 status but must not be
    mistaken for a wrong password, so the message is inspected too.
    """
    if not isinstance(error, SupabaseError) or error.status != 400:
        return False
    body = error.body if isinstance(error.body, dict) else {}
    text = " ".join(str(part) for part in (
        str(error),
        body.get("error_description"),
        body.get("msg"),
        body.get("message"),
        body.get("error_code"),
    )).lower()
    return "invalid login credentials" in text or "invalid credentials" in text


def is_transient_error(error: SupabaseError) -> bool:
    """True when Supabase could not be reached or failed temporarily.

    Network-unreachable failures (``URLError``, ``TimeoutError``, ``OSError``)
    carry no HTTP status at all; temporary server conditions come back as
    408/425/429 or any 5xx.  These are safe to retry automatically once
    connectivity returns.  A definitive answer from the server — a bad
    password, an unknown user, a validation problem — is NOT transient and
    must not be retried in a loop.
    """
    if not isinstance(error, SupabaseError):
        return False
    if "not configured" in str(error).lower():
        # A missing URL/key will not fix itself; retrying is pointless.
        return False
    if error.status is None:
        return True
    return error.status in (408, 425, 429) or error.status >= 500


def is_already_registered(error: SupabaseError) -> bool:
    """True when GoTrue says the signup email already has an account.

    Raised when an earlier ``sign_up`` reached the server but its reply was
    lost mid-flight (the connection dropped after GoTrue processed it).
    The account exists already, so the caller should sign in with the same
    credentials instead of giving up on the link.
    """
    if not isinstance(error, SupabaseError):
        return False
    body = error.body if isinstance(error.body, dict) else {}
    text = " ".join(str(part) for part in (
        str(error),
        body.get("error_description"),
        body.get("msg"),
        body.get("message"),
        body.get("error_code"),
    )).lower()
    return ("already registered" in text or "already been registered" in text
            or "already exists" in text
            or "user_already_exists" in text
            or "email address is already" in text)


@dataclass
class AuthSession:
    access_token: str
    refresh_token: str
    user_id: str
    expires_at: Optional[int] = None


class _TokenStore:
    """Best-effort local token storage without ever storing a password.

    QSettings is available in the packaged PySide6 application.  The small
    in-memory fallback makes the sync core usable in headless unit tests and
    during environments where Qt has not been installed yet.
    """

    _memory: dict[str, str] = {}

    def __init__(self):
        self._settings = None
        try:
            from PySide6.QtCore import QSettings
            self._settings = QSettings("ExamPro", "ExamPro")
        except Exception:
            self._settings = None

    def get(self, key: str) -> Optional[str]:
        if self._settings is not None:
            value = self._settings.value(f"supabase/{key}")
            return str(value) if value not in (None, "") else None
        return self._memory.get(key)

    def set(self, key: str, value: str):
        if self._settings is not None:
            self._settings.setValue(f"supabase/{key}", value)
            self._settings.sync()
        else:
            self._memory[key] = value

    def remove(self, key: str):
        if self._settings is not None:
            self._settings.remove(f"supabase/{key}")
            self._settings.sync()
        else:
            self._memory.pop(key, None)

    def clear(self):
        for key in ("access_token", "refresh_token", "user_id", "expires_at"):
            self.remove(key)


def _load_local_env_files():
    """Load optional local desktop configuration without a third-party package.

    Explicit process environment variables always win. The files are intended
    for source checkouts and local development; packaged deployments can still
    provide the same variables through the operating-system environment.
    """
    project_root = Path(__file__).resolve().parents[2]
    candidates = [
        project_root / "desktop.env",
        project_root / ".env.local",
        project_root / "admin" / ".env.local",
        Path.cwd() / "desktop.env",
    ]
    if getattr(sys, "frozen", False):
        candidates.insert(0, Path(sys.executable).resolve().parent / "desktop.env")

    seen = set()
    for path in candidates:
        path = path.resolve()
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].lstrip()
            name, separator, value = line.partition("=")
            if not separator or not name.strip():
                continue
            name = name.strip()
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\\\"'":
                value = value[1:-1]
            os.environ.setdefault(name, value)


_load_local_env_files()


def supabase_settings() -> tuple[str, str]:
    """Return the URL and browser-safe key from supported env aliases."""
    url = next((os.getenv(name, "").strip() for name in (
        "EXAMPRO_SUPABASE_URL", "SUPABASE_URL", "VITE_SUPABASE_URL"
    ) if os.getenv(name)), DEFAULT_SUPABASE_URL)
    key = next((os.getenv(name, "").strip() for name in (
        "EXAMPRO_SUPABASE_ANON_KEY",
        "EXAMPRO_SUPABASE_PUBLISHABLE_KEY",
        "SUPABASE_ANON_KEY",
        "SUPABASE_PUBLISHABLE_KEY",
        "VITE_SUPABASE_ANON_KEY",
        "VITE_SUPABASE_PUBLISHABLE_KEY",
    ) if os.getenv(name)), DEFAULT_SUPABASE_PUBLISHABLE_KEY)
    return url.rstrip("/"), key


class SupabaseClient:
    """Auth and REST operations used by the background synchronizer."""

    def __init__(self, url: Optional[str] = None, anon_key: Optional[str] = None,
                 timeout: float = 12.0, token_store: Optional[_TokenStore] = None):
        configured_url, configured_key = supabase_settings()
        self.url = (url or configured_url).rstrip("/")
        self.anon_key = anon_key or configured_key
        self.timeout = timeout
        self.tokens = token_store or _TokenStore()
        self._refreshing = False

    @property
    def configured(self) -> bool:
        return bool(self.url and self.anon_key and "your-" not in self.anon_key.lower())

    @property
    def session(self) -> Optional[AuthSession]:
        access = self.tokens.get("access_token")
        refresh = self.tokens.get("refresh_token")
        user_id = self.tokens.get("user_id")
        if not access or not refresh or not user_id:
            return None
        expiry = self.tokens.get("expires_at")
        try:
            expiry_int = int(expiry) if expiry else None
        except (TypeError, ValueError):
            expiry_int = None
        return AuthSession(access, refresh, user_id, expiry_int)

    @property
    def cloud_user_id(self) -> Optional[str]:
        session = self.session
        return session.user_id if session else None

    def _save_session(self, data: dict[str, Any]) -> AuthSession:
        user = data.get("user") or {}
        user_id = user.get("id") or data.get("user_id")
        access = data.get("access_token")
        refresh = data.get("refresh_token")
        if not user_id or not access or not refresh:
            raise SupabaseAuthError("Supabase returned an incomplete authentication session.")
        expires_at = data.get("expires_at")
        self.tokens.set("access_token", str(access))
        self.tokens.set("refresh_token", str(refresh))
        self.tokens.set("user_id", str(user_id))
        if expires_at is not None:
            self.tokens.set("expires_at", str(expires_at))
        return AuthSession(str(access), str(refresh), str(user_id), expires_at)

    def _raw_request(self, method: str, path: str, *, body: Any = None,
                     headers: Optional[dict[str, str]] = None,
                     query: Optional[dict[str, Any]] = None,
                     auth: bool = False) -> Any:
        if not self.configured:
            raise SupabaseError("Supabase is not configured for this desktop installation.")
        query_string = urlencode({key: value for key, value in (query or {}).items()
                                  if value is not None})
        url = f"{self.url}{path}"
        if query_string:
            url = f"{url}?{query_string}"
        request_headers = {
            "apikey": self.anon_key,
            "Accept": "application/json",
        }
        if auth:
            session = self.session
            if not session:
                raise SupabaseAuthError("The desktop app is not signed in to Supabase.", 401)
            request_headers["Authorization"] = f"Bearer {session.access_token}"
        if body is not None:
            request_headers["Content-Type"] = "application/json"
        request_headers.update(headers or {})
        encoded = None if body is None else json.dumps(body).encode("utf-8")
        request = Request(url, data=encoded, headers=request_headers, method=method.upper())
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
        except HTTPError as error:
            raw = error.read()
            try:
                parsed = json.loads(raw.decode("utf-8")) if raw else {}
            except (TypeError, ValueError):
                parsed = raw.decode("utf-8", errors="replace") if raw else ""
            message = parsed.get("msg") if isinstance(parsed, dict) else None
            message = message or (parsed.get("message") if isinstance(parsed, dict) else None)
            message = message or (parsed.get("error_description") if isinstance(parsed, dict) else None)
            message = message or f"Supabase request failed with HTTP {error.code}."
            if error.code in (401, 403):
                raise SupabaseAuthError(str(message), error.code, parsed) from error
            raise SupabaseError(str(message), error.code, parsed) from error
        except (URLError, TimeoutError, OSError) as error:
            raise SupabaseError(f"Supabase is unreachable: {error}") from error
        if not raw:
            return None
        try:
            return json.loads(raw.decode("utf-8"))
        except (TypeError, ValueError):
            return raw.decode("utf-8", errors="replace")

    def _authenticated_request(self, method: str, path: str, **kwargs) -> Any:
        """Retry one expired access token with the stored refresh token."""
        try:
            return self._raw_request(method, path, auth=True, **kwargs)
        except SupabaseAuthError as error:
            if self._refreshing or not self.tokens.get("refresh_token"):
                raise
            self._refreshing = True
            try:
                self.refresh()
            finally:
                self._refreshing = False
            return self._raw_request(method, path, auth=True, **kwargs)

    def sign_in(self, email: str, password: str) -> AuthSession:
        if not self.configured:
            raise SupabaseError("Supabase is not configured for this desktop installation.")
        data = self._raw_request(
            "POST", "/auth/v1/token", query={"grant_type": "password"},
            body={"email": email, "password": password},
        )
        return self._save_session(data or {})

    def sign_up(self, email: str, password: str, full_name: str = "") -> Optional[AuthSession]:
        if not self.configured:
            raise SupabaseError("Supabase is not configured for this desktop installation.")
        data = self._raw_request(
            "POST", "/auth/v1/signup",
            body={"email": email, "password": password,
                  "data": {"full_name": full_name}},
        ) or {}
        # Email-confirmation projects intentionally return no session.  The
        # account can still be used offline and linked on the next sign-in.
        if not data.get("access_token"):
            return None
        return self._save_session(data)

    def refresh(self) -> AuthSession:
        refresh_token = self.tokens.get("refresh_token")
        if not refresh_token:
            raise SupabaseAuthError("There is no Supabase refresh token.", 401)
        data = self._raw_request(
            "POST", "/auth/v1/token", query={"grant_type": "refresh_token"},
            body={"refresh_token": refresh_token},
        )
        return self._save_session(data or {})

    def clear_session(self):
        self.tokens.clear()

    def update_password(self, new_password: str) -> Any:
        """Change the signed-in Auth user's password (GoTrue ``PUT /user``).

        Used to keep the Supabase password in step with the desktop app's
        local password so the admin console and the desktop continue to
        sign in with the same credentials.  The password lives only in this
        request body.
        """
        return self._authenticated_request(
            "PUT", "/auth/v1/user", body={"password": new_password})

    def rpc(self, function_name: str, payload: dict[str, Any]) -> Any:
        return self._authenticated_request(
            "POST", f"/rest/v1/rpc/{function_name}", body=payload)

    def get(self, table: str, *, select: str = "*", filters: Optional[dict[str, str]] = None,
            order: Optional[str] = None, limit: Optional[int] = None,
            offset: Optional[int] = None) -> Any:
        query: dict[str, Any] = {"select": select}
        query.update(filters or {})
        if order:
            query["order"] = order
        if limit is not None:
            query["limit"] = limit
        if offset is not None:
            query["offset"] = offset
        return self._authenticated_request("GET", f"/rest/v1/{table}", query=query)

    def upsert(self, table: str, rows: list[dict[str, Any]], *, on_conflict: str,
               returning: str = "representation") -> Any:
        return self._authenticated_request(
            "POST", f"/rest/v1/{table}",
            query={"on_conflict": on_conflict},
            body=rows,
            headers={"Prefer": f"resolution=merge-duplicates,return={returning}"},
        )

    def patch(self, table: str, filters: dict[str, str], values: dict[str, Any]) -> Any:
        return self._authenticated_request(
            "PATCH", f"/rest/v1/{table}", query=filters, body=values,
            headers={"Prefer": "return=representation"},
        )

    def delete(self, table: str, filters: dict[str, str]) -> Any:
        return self._authenticated_request(
            "DELETE", f"/rest/v1/{table}", query=filters,
            headers={"Prefer": "return=minimal"},
        )
