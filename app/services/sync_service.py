"""Offline-first synchronization for the PySide6 desktop application.

This module is deliberately split into a Qt-free core and a thin Qt worker
(``sync_worker.py``).  Local services call ``queue_*`` while they still own
their SQLAlchemy transaction.  The outbox row and the local change therefore
commit together, even when the machine has no network or Supabase
credentials.  A background worker later claims those rows and retries them
with stable client keys.

The first cloud contract is intentionally small and reliable:

* published questions and mock-exam configuration pull down to SQLite;
* mock attempts (including live in-progress snapshots), practice sessions,
  bookmarks, and profile progress upload through idempotent RPC/REST operations;
* admin-authored student notifications pull into the local notification inbox;
* Auth links a local user to a Supabase Auth UUID, never to a password hash.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
import uuid
from typing import Any, Optional

from app.database.db import get_session
from app.models.models import (
    Answer,
    Bookmark,
    Exam,
    ExamAttempt,
    PracticeSession,
    Profile,
    Question,
    Notification,
    StudyPlanEntry,
    SyncOutbox,
    SyncState,
    User,
)
from app.services.supabase_client import (
    SupabaseAuthError,
    SupabaseClient,
    SupabaseError,
    is_already_registered,
    is_invalid_credentials,
    is_transient_error,
)

logger = logging.getLogger("exampro.sync")


EVENT_ATTEMPT = "exam_attempt"
EVENT_PRACTICE = "practice_session"
EVENT_BOOKMARK = "bookmark"
EVENT_PROFILE = "profile_progress"
EVENT_STUDY = "study_progress"

_OPERATION_UPSERT = "upsert"
_OPERATION_DELETE = "delete"


def utc_now() -> datetime:
    return datetime.utcnow()


def iso_datetime(value: Optional[datetime]) -> Optional[str]:
    if value is None:
        return None
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.replace(microsecond=value.microsecond).isoformat() + "Z"


def parse_datetime(value: Any) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        parsed = value
    else:
        text = str(value).strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except (TypeError, ValueError):
            return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _json_value(value: Any) -> Any:
    """Convert SQLAlchemy/Qt-friendly values into JSON-safe primitives."""
    if isinstance(value, datetime):
        return iso_datetime(value)
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_value(item) for item in value]
    return value


def _client_key(kind: str, user_id: int, entity_id: Any) -> str:
    return f"exampro:{kind}:{int(user_id)}:{entity_id}"


def queue_event(session, user_id: int, entity_type: str, entity_id: Any,
                operation: str, payload: dict[str, Any], *,
                event_id: Optional[str] = None) -> SyncOutbox:
    """Add/coalesce an outbox event without committing the session.

    Coalescing is limited to events that are still pending.  A later profile
    edit replaces an older unsent snapshot, while a completed event remains
    an immutable audit record.  Callers must commit the surrounding local
    mutation and this row together.
    """
    entity_id = str(entity_id)
    existing = (session.query(SyncOutbox)
                .filter(
                    SyncOutbox.user_id == user_id,
                    SyncOutbox.entity_type == entity_type,
                    SyncOutbox.entity_id == entity_id,
                    SyncOutbox.operation == operation,
                    SyncOutbox.status.in_(["pending", "failed"]),
                )
                .order_by(SyncOutbox.id.desc())
                .first())
    if existing:
        existing.payload = _json_value(payload)
        existing.status = "pending"
        existing.available_at = utc_now()
        existing.last_error = None
        existing.updated_at = utc_now()
        return existing

    event = SyncOutbox(
        event_id=event_id or str(uuid.uuid4()),
        user_id=user_id,
        entity_type=entity_type,
        entity_id=entity_id,
        operation=operation,
        payload=_json_value(payload),
        status="pending",
        retry_count=0,
        available_at=utc_now(),
        created_at=utc_now(),
        updated_at=utc_now(),
    )
    session.add(event)
    return event


def _question_ref(question: Optional[Question]) -> dict[str, Any]:
    if not question:
        return {"local_question_id": None, "remote_question_id": None}
    return {
        "local_question_id": question.id,
        "remote_question_id": question.remote_id,
    }


def _attempt_client_key(attempt: ExamAttempt) -> str:
    """Keep one cloud row for an attempt from start through completion."""
    started = iso_datetime(attempt.started_at) or "unknown"
    return _client_key("attempt", attempt.user_id, f"{attempt.id}:{started}")


def build_exam_attempt_payload(session, attempt: ExamAttempt) -> dict[str, Any]:
    answers = (session.query(Answer)
               .filter(Answer.attempt_id == attempt.id)
               .order_by(Answer.id.asc()).all())
    payload_answers = []
    for answer in answers:
        row = {
            "local_answer_id": answer.id,
            "selected_option": answer.selected_option,
            "is_correct": bool(answer.is_correct),
            "marked_for_review": bool(answer.marked_for_review),
            "time_spent_seconds": int(answer.time_spent_seconds or 0),
        }
        row.update(_question_ref(answer.question))
        payload_answers.append(row)

    total_questions = int(attempt.total_questions or 0)
    resume_state = attempt.resume_state if isinstance(attempt.resume_state, dict) else {}
    resume_answers = resume_state.get("answers") or {}
    answered_questions = (
        sum(bool(answer.selected_option) for answer in answers)
        if answers else sum(bool(value) for value in resume_answers.values())
    )
    duration_seconds = max(0, int(attempt.duration_minutes or 0) * 60)
    remaining_seconds = 0
    time_used_seconds = int(attempt.time_used_seconds or 0)
    if attempt.status == "in_progress":
        remaining_seconds = int(resume_state.get("remaining_seconds", duration_seconds) or 0)
        remaining_seconds = min(duration_seconds, max(0, remaining_seconds))
        time_used_seconds = max(
            time_used_seconds,
            int(resume_state.get("elapsed_seconds", duration_seconds - remaining_seconds) or 0),
        )
    progress_percent = 100.0 if attempt.status == "completed" else (
        round((answered_questions / total_questions) * 100, 2)
        if total_questions else 0.0
    )

    return _json_value({
        "local_user_id": attempt.user_id,
        "local_attempt_id": attempt.id,
        "client_attempt_id": _attempt_client_key(attempt),
        "examination": attempt.examination,
        "subjects": attempt.subjects or [],
        "total_questions": total_questions,
        "answered_questions": answered_questions,
        "current_question_index": int(resume_state.get("index", 0) or 0),
        "progress_percent": progress_percent,
        "correct_answers": int(attempt.correct_answers or 0),
        "duration_minutes": int(attempt.duration_minutes or 0),
        "time_used_seconds": time_used_seconds,
        "remaining_seconds": remaining_seconds,
        "score": float(attempt.score or 0),
        "max_score": float(attempt.max_score or 0),
        "negative_marks": float(attempt.negative_marks or 0),
        "status": attempt.status,
        "timed_out": bool(attempt.timed_out),
        "started_at": iso_datetime(attempt.started_at),
        "completed_at": iso_datetime(attempt.completed_at),
        "subject_breakdown": attempt.subject_breakdown or {},
        "scoring_rules": attempt.scoring_rules or {},
        "timing_rules": attempt.timing_rules or {},
        "answers": payload_answers,
    })


def queue_exam_attempt(session, attempt: ExamAttempt) -> SyncOutbox:
    event = queue_event(
        session, attempt.user_id, EVENT_ATTEMPT, attempt.id, _OPERATION_UPSERT,
        build_exam_attempt_payload(session, attempt),
    )
    # Keep the client key stable so a started attempt is updated instead of
    # duplicated when the student later resumes or completes it.
    payload = dict(event.payload or {})
    payload["event_id"] = event.event_id
    event.payload = payload
    return event


def build_practice_payload(session, practice: PracticeSession) -> dict[str, Any]:
    answers = (session.query(Answer)
               .filter(Answer.session_id == practice.id)
               .order_by(Answer.id.asc()).all())
    payload_answers = []
    for answer in answers:
        row = {
            "local_answer_id": answer.id,
            "local_question_id": answer.question_id,
            "selected_option": answer.selected_option,
            "is_correct": bool(answer.is_correct),
            "marked_for_review": bool(answer.marked_for_review),
            "time_spent_seconds": int(answer.time_spent_seconds or 0),
        }
        row.update({"remote_question_id": answer.question.remote_id
                    if answer.question else None})
        payload_answers.append(row)
    return _json_value({
        "local_user_id": practice.user_id,
        "local_session_id": practice.id,
        "client_session_id": _client_key("practice", practice.user_id, practice.id),
        "examination": practice.examination,
        "subject": practice.subject,
        "topic": practice.topic,
        "difficulty": practice.difficulty,
        "feedback_mode": practice.feedback_mode,
        "total_questions": int(practice.total_questions or 0),
        "correct_answers": int(practice.correct_answers or 0),
        "time_spent_seconds": int(practice.time_spent_seconds or 0),
        "status": practice.status,
        "started_at": iso_datetime(practice.started_at),
        "completed_at": iso_datetime(practice.completed_at),
        "answers": payload_answers,
    })


def queue_practice_session(session, practice: PracticeSession) -> SyncOutbox:
    event = queue_event(
        session, practice.user_id, EVENT_PRACTICE, practice.id, _OPERATION_UPSERT,
        build_practice_payload(session, practice),
    )
    # build_practice_payload already gives the snapshot its stable entity key
    # (exampro:practice:<user>:<session>), so re-queuing the same session or
    # retrying after an outage upserts one cloud row instead of duplicating
    # one row per outbox event.
    payload = dict(event.payload or {})
    payload["event_id"] = event.event_id
    event.payload = payload
    return event


def build_bookmark_payload(bookmark: Bookmark, operation: str = _OPERATION_UPSERT) -> dict[str, Any]:
    question = bookmark.question
    return _json_value({
        "local_user_id": bookmark.user_id,
        "local_bookmark_id": bookmark.id,
        "client_bookmark_key": _client_key("bookmark", bookmark.user_id, bookmark.question_id),
        "local_question_id": bookmark.question_id,
        "remote_question_id": question.remote_id if question else None,
        "created_at": iso_datetime(bookmark.created_at),
        "operation": operation,
    })


def queue_bookmark(session, bookmark: Bookmark, operation: str) -> SyncOutbox:
    return queue_event(
        session, bookmark.user_id, EVENT_BOOKMARK,
        f"{bookmark.user_id}:{bookmark.question_id}", operation,
        build_bookmark_payload(bookmark, operation),
    )


def build_profile_payload(session, user_id: int) -> dict[str, Any]:
    user = session.get(User, user_id)
    profile = session.query(Profile).filter(Profile.user_id == user_id).first()
    if not user or not profile:
        return {"local_user_id": user_id}
    # Deliberately enumerate fields.  In particular, password_hash is never
    # copied through a generic model serializer.
    return _json_value({
        "local_user_id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "examination": profile.examination,
        "subjects": profile.subjects or [],
        "study_goal": profile.study_goal,
        "daily_target": int(profile.daily_target or 0),
        "onboarding_complete": bool(profile.onboarding_complete),
        "onboarding_step": int(profile.onboarding_step or 0),
        "avatar_seed": profile.avatar_seed,
        "streak_days": int(profile.streak_days or 0),
        "last_practice_date": profile.last_practice_date,
        "total_questions": int(profile.total_questions or 0),
        "total_correct": int(profile.total_correct or 0),
        "weekly_goal_questions": int(profile.weekly_goal_questions or 0),
        "weekly_progress_questions": int(profile.weekly_progress_questions or 0),
    })


def queue_profile_progress(session, user_id: int) -> SyncOutbox:
    return queue_event(
        session, user_id, EVENT_PROFILE, user_id, _OPERATION_UPSERT,
        build_profile_payload(session, user_id),
    )


def build_study_progress_payload(entry: StudyPlanEntry) -> dict[str, Any]:
    subject = entry.subject.name if entry.subject else None
    return _json_value({
        "local_user_id": entry.user_id,
        "local_entry_id": entry.id,
        "client_entry_key": _client_key("study", entry.user_id, entry.id),
        "study_date": entry.study_date,
        "subject": subject,
        "is_review": bool(entry.is_review),
        "target_questions": int(entry.target_questions or 0),
        "completed_questions": int(entry.completed_questions or 0),
        "status": entry.status,
        "completed_at": iso_datetime(entry.completed_at),
    })


def queue_study_progress(session, entry: StudyPlanEntry) -> SyncOutbox:
    return queue_event(
        session, entry.user_id, EVENT_STUDY, entry.id, _OPERATION_UPSERT,
        build_study_progress_payload(entry),
    )


class SyncManager:
    """One-user synchronization coordinator, intended for a worker thread."""

    def __init__(self, user_id: int, client: Optional[SupabaseClient] = None,
                 batch_size: int = 20):
        self.user_id = int(user_id)
        self.client = client or SupabaseClient()
        self.batch_size = max(1, int(batch_size))
        self.last_upload_error: Optional[str] = None
        self.last_download_error: Optional[str] = None
        # "Offline" must mean the network is unreachable; a definitive server
        # rejection is a "Sync issue".  Track which flavour the last error was
        # so the status label never claims the machine is offline when the
        # cloud answered with a real (retryable-later, but present) error.
        self.last_upload_transient = False
        self.last_download_transient = False

    @property
    def configured(self) -> bool:
        return bool(getattr(self.client, "configured", True))

    def link_cloud_identity(self, cloud_user_id: str) -> bool:
        if not cloud_user_id:
            return False
        db = get_session()
        try:
            user = db.get(User, self.user_id)
            if not user:
                return False
            if user.cloud_user_id and user.cloud_user_id != cloud_user_id:
                raise SupabaseAuthError(
                    "This local account is already linked to a different Supabase identity.",
                    409,
                )
            if not user.cloud_user_id:
                user.cloud_user_id = cloud_user_id
                user.cloud_auth_linked_at = utc_now()
                db.commit()
            return True
        finally:
            db.close()

    def authenticate(self, email: str, password: str, create: bool = False) -> str:
        """Link Auth without persisting the supplied password.

        A transient network failure propagates as ``SupabaseError`` so the
        caller can keep the credentials in memory and retry automatically
        when connectivity returns; the identity is only linked once Supabase
        actually answers.
        """
        if not self.configured:
            return "disabled"
        auth_session = None
        if create:
            try:
                auth_session = self.client.sign_up(email, password, self._local_name())
            except SupabaseError as error:
                if not is_already_registered(error):
                    raise
                # An earlier signup attempt reached the server but its reply
                # was lost mid-flight (the network dropped after GoTrue
                # processed it).  The account exists already — finish the
                # link by signing in with the same credentials.
                auth_session = self._sign_in_or_reconcile(email, password)
                if auth_session is None:
                    raise
            if auth_session is None:
                # Email-confirmation signup has no access token.  Do not pretend
                # the identity is linked; a later normal sign-in will finish it.
                return "confirmation_required"
        else:
            auth_session = self._sign_in_or_reconcile(email, password)
        if auth_session is None:
            # The local account predates cloud registration (or was created
            # while sync was unconfigured). Create its Supabase identity with
            # the same credentials so "sign in with the same email and
            # password" keeps working for existing students too.
            auth_session = self.client.sign_up(email, password, self._local_name())
            if auth_session is None:
                return "confirmation_required"
        self.link_cloud_identity(auth_session.user_id)
        return "linked"

    def _sign_in_or_reconcile(self, email: str, password: str):
        """Sign in, healing a stale cloud password when that is the problem."""
        try:
            return self.client.sign_in(email, password)
        except SupabaseError as error:
            if not is_invalid_credentials(error):
                raise
            return self._heal_cloud_password(email, password)

    def _heal_cloud_password(self, email: str, password: str):
        """Bring the Supabase password back in line with the desktop one.

        A password change that could not reach Supabase (offline machine)
        leaves the two out of step, and every later sign-in would fail while
        sync slowly dies. The student just proved the local password at
        login; if this machine still holds that account's refresh session,
        push the same password to Auth and sign in again instead.
        """
        cloud_user_id = self._cloud_user_id()
        session = getattr(self.client, "session", None)
        if not cloud_user_id or not session or session.user_id != cloud_user_id:
            return None
        try:
            self.client.update_password(password)
            return self.client.sign_in(email, password)
        except SupabaseError:
            return None

    def _local_name(self) -> str:
        db = get_session()
        try:
            user = db.get(User, self.user_id)
            return user.full_name if user else ""
        finally:
            db.close()

    def _cloud_user_id(self) -> Optional[str]:
        db = get_session()
        try:
            user = db.get(User, self.user_id)
            return user.cloud_user_id if user else None
        finally:
            db.close()

    def _state(self, db) -> SyncState:
        state = db.query(SyncState).filter(SyncState.user_id == self.user_id).first()
        if not state:
            state = SyncState(user_id=self.user_id)
            db.add(state)
            db.flush()
        return state

    def sync_once(self) -> dict[str, Any]:
        if not self.configured:
            return {"status": "disabled", "uploaded": 0, "downloaded": 0}
        if not getattr(self.client, "session", None):
            return {"status": "unauthenticated", "uploaded": 0, "downloaded": 0}

        cloud_user_id = getattr(self.client, "cloud_user_id", None) or self._cloud_user_id()
        if cloud_user_id:
            try:
                self.link_cloud_identity(cloud_user_id)
            except SupabaseAuthError:
                return {"status": "identity_conflict", "uploaded": 0, "downloaded": 0}

        downloaded = 0
        uploaded = 0
        account_status = "active"
        self.last_download_error = None
        self.last_download_transient = False
        try:
            if cloud_user_id:
                try:
                    account_status = self._pull_current_profile(cloud_user_id)
                except SupabaseAuthError:
                    raise
                except Exception as error:
                    self.last_download_error = str(error)
                    self.last_download_transient = isinstance(error, SupabaseError) and is_transient_error(error)
                    logger.warning("Account profile pull failed: %s", error)
            # Notifications are user-facing and must not be blocked by an
            # unrelated catalogue problem. Pull them first, then continue
            # with questions and exam configuration.
            if cloud_user_id:
                try:
                    downloaded += self._pull_notifications(cloud_user_id)
                except SupabaseAuthError:
                    raise
                except Exception as error:
                    self.last_download_error = str(error)
                    self.last_download_transient = isinstance(error, SupabaseError) and is_transient_error(error)
                    logger.warning("Notification pull failed: %s", error)
            downloaded += self._pull_questions()
            downloaded += self._pull_mock_exams()
            if account_status == "active":
                uploaded = self._upload_outbox()
            db = get_session()
            try:
                state = self._state(db)
                state.last_success_at = utc_now()
                state.last_error = self.last_upload_error or self.last_download_error
                db.commit()
            finally:
                db.close()
            sync_error = self.last_upload_error or self.last_download_error
            sync_error_transient = (
                self.last_upload_transient if self.last_upload_error
                else self.last_download_transient
            )
            if account_status == "suspended":
                result_status = "account_suspended"
            elif account_status != "active":
                result_status = "account_pending"
            elif not sync_error:
                result_status = "synced"
            elif sync_error_transient:
                result_status = "offline"
            else:
                result_status = "error"
            result = {"status": result_status, "account_status": account_status,
                      "uploaded": uploaded, "downloaded": downloaded,
                      "pending": self.pending_count()}
            if sync_error:
                result["error"] = sync_error
            return result
        except SupabaseAuthError as error:
            self._record_error(str(error))
            return {"status": "unauthenticated", "uploaded": uploaded,
                    "downloaded": downloaded, "error": str(error)}
        except SupabaseError as error:
            self._record_error(str(error))
            # A refused/failed request is not "offline" — reserve that word
            # for an unreachable network so the indicator stays trustworthy.
            return {"status": "offline" if is_transient_error(error) else "error",
                    "uploaded": uploaded,
                    "downloaded": downloaded, "error": str(error)}
        except Exception as error:  # keep a worker failure from killing retries
            logger.exception("Unexpected sync failure")
            self._record_error(str(error))
            return {"status": "error", "uploaded": uploaded,
                    "downloaded": downloaded, "error": str(error)}

    def _record_error(self, message: str):
        db = get_session()
        try:
            state = self._state(db)
            state.last_error = str(message)[:1000]
            db.commit()
        finally:
            db.close()

    def _cursor_filters(self, cursor: Optional[str], active_filter: str) -> dict[str, str]:
        """Build table-specific filters for the published desktop catalogue.

        Questions use the soft-delete column, while mock_exams do not have
        one. Sending ``deleted_at`` to the mock-exams PostgREST endpoint
        makes the whole sync fail before either table can be downloaded.
        """
        filters = {"is_active": "eq.true"}
        if active_filter == "questions":
            filters["deleted_at"] = "is.null"
        if cursor:
            filters["updated_at"] = f"gt.{cursor}"
        return filters

    def _pull_paginated(self, table: str, *, select: str, filters: dict[str, str],
                        order: str = "updated_at.asc") -> list[dict[str, Any]]:
        all_rows: list[dict[str, Any]] = []
        offset = 0
        while True:
            rows = self.client.get(
                table, select=select, filters=filters, order=order,
                limit=500, offset=offset) or []
            if not isinstance(rows, list):
                break
            all_rows.extend(rows)
            if len(rows) < 500:
                break
            offset += len(rows)
        return all_rows

    def _pull_questions(self) -> int:
        db = get_session()
        try:
            state = self._state(db)
            rows = self._pull_paginated(
                "questions",
                select=("id,legacy_id,examination,subject,topic,question_text,option_a,"
                        "option_b,option_c,option_d,correct_answer,explanation,difficulty,"
                        "year,marks,is_active,updated_at,deleted_at"),
                filters=self._cursor_filters(state.questions_cursor, "questions"),
            )
            newest = parse_datetime(state.questions_cursor)
            applied = 0
            for row in rows:
                remote_updated = parse_datetime(row.get("updated_at")) or utc_now()
                newest = max(filter(None, [newest, remote_updated]), default=remote_updated)
                query = db.query(Question)
                remote_id = row.get("id")
                local = query.filter(Question.remote_id == remote_id).first() if remote_id else None
                if not local and row.get("legacy_id") is not None:
                    local = query.filter(Question.id == int(row["legacy_id"])).first()
                if not local:
                    local = Question()
                    db.add(local)
                local.remote_id = remote_id
                local.examination = row.get("examination") or ""
                local.subject = row.get("subject") or ""
                local.topic = row.get("topic")
                local.question_text = row.get("question_text") or ""
                local.option_a = row.get("option_a") or ""
                local.option_b = row.get("option_b") or ""
                local.option_c = row.get("option_c") or ""
                local.option_d = row.get("option_d") or ""
                local.correct_answer = row.get("correct_answer") or "A"
                local.explanation = row.get("explanation") or ""
                local.difficulty = row.get("difficulty") or "Medium"
                local.year = row.get("year") or 2024
                try:
                    # The admin console allows fractional marks (0.25 steps);
                    # round instead of truncating so the desktop scoring
                    # matches the configuration the admin published.
                    local.marks = max(1, int(round(float(row.get("marks") or 1))))
                except (TypeError, ValueError):
                    local.marks = 1
                local.is_active = bool(row.get("is_active", True))
                local.remote_updated_at = remote_updated
                applied += 1
            if newest:
                state.questions_cursor = iso_datetime(newest)
            deactivated, reactivated = self._reconcile_question_activity(db)
            db.commit()
            return applied + deactivated + reactivated
        finally:
            db.close()

    def _reconcile_question_activity(self, db):
        """Mirror admin publish/unpublish decisions into the local bank.

        Students can only read active rows (RLS hides everything else), so a
        deactivation never arrives through the incremental cursor pull — the
        question would silently stay in every student's practice and mock
        exams after an admin took it down.  The complete set of visible cloud
        ids is therefore the contract: a linked question missing from that
        set was unpublished or deleted, and one that reappears was published
        again.  Local-only (seeded, never uploaded) questions are untouched.
        """
        active_ids = set()
        for row in self._pull_paginated(
                "questions",
                select="id",
                filters={"is_active": "eq.true", "deleted_at": "is.null"}):
            remote_id = row.get("id") if isinstance(row, dict) else None
            if remote_id:
                active_ids.add(str(remote_id))
        deactivated = 0
        reactivated = 0
        linked = db.query(Question).filter(Question.remote_id.isnot(None)).all()
        for question in linked:
            is_active = str(question.remote_id) in active_ids
            if is_active and question.is_active is False:
                question.is_active = True
                reactivated += 1
            elif not is_active and question.is_active is not False:
                question.is_active = False
                deactivated += 1
        return deactivated, reactivated

    def _pull_mock_exams(self) -> int:
        db = get_session()
        try:
            state = self._state(db)
            rows = self._pull_paginated(
                "mock_exams",
                select=("id,code,name,duration_minutes,question_count,negative_marking,"
                        "negative_mark_ratio,is_active,updated_at"),
                filters=self._cursor_filters(state.mock_exams_cursor, "mock_exams"),
            )
            newest = parse_datetime(state.mock_exams_cursor)
            applied = 0
            for row in rows:
                remote_updated = parse_datetime(row.get("updated_at")) or utc_now()
                newest = max(filter(None, [newest, remote_updated]), default=remote_updated)
                code = row.get("code")
                if not code:
                    continue
                exam = (db.query(Exam).filter(Exam.remote_id == row.get("id")).first()
                        if row.get("id") else None)
                if not exam:
                    exam = db.query(Exam).filter(Exam.code == code).first()
                if not exam:
                    exam = Exam(code=code)
                    db.add(exam)
                exam.remote_id = row.get("id")
                exam.code = code
                exam.name = row.get("name") or code
                exam.duration_minutes = row.get("duration_minutes")
                exam.question_count = row.get("question_count")
                exam.negative_marking = row.get("negative_marking")
                exam.negative_mark_ratio = row.get("negative_mark_ratio")
                exam.is_active = bool(row.get("is_active", True))
                exam.remote_updated_at = remote_updated
                applied += 1
            if newest:
                state.mock_exams_cursor = iso_datetime(newest)
            deactivated, reactivated = self._reconcile_exam_activity(db)
            db.commit()
            return applied + deactivated + reactivated
        finally:
            db.close()

    def _reconcile_exam_activity(self, db):
        """Mirror admin mock-exam deactivation into the desktop catalogue.

        Same RLS blind spot as questions: an exam set inactive in the admin
        console disappears from the student's readable rows, so the sync
        cursor would never deliver the change and the exam would stay in the
        desktop mock-exam selection forever.  Absence from the active id set
        deactivates the local row (``available_examinations`` and
        ``get_blueprint`` already honour that flag), and a re-published exam
        returns through the normal incremental pull.
        """
        active_ids = set()
        for row in self._pull_paginated(
                "mock_exams",
                select="id",
                filters=self._cursor_filters(None, "mock_exams")):
            remote_id = row.get("id") if isinstance(row, dict) else None
            if remote_id:
                active_ids.add(str(remote_id))
        deactivated = 0
        reactivated = 0
        linked = db.query(Exam).filter(Exam.remote_id.isnot(None)).all()
        for exam in linked:
            is_active = str(exam.remote_id) in active_ids
            if is_active and exam.is_active is False:
                exam.is_active = True
                reactivated += 1
            elif not is_active and exam.is_active is not False:
                exam.is_active = False
                deactivated += 1
        return deactivated, reactivated

    def _pull_current_profile(self, cloud_user_id: str) -> str:
        """Mirror admin-controlled account access into the local user row."""
        rows = self.client.get(
            "profiles",
            select="id,full_name,role,status,examination",
            filters={"id": f"eq.{cloud_user_id}"},
            limit=1,
            offset=0,
        ) or []
        if not isinstance(rows, list) or not rows:
            return "active"
        remote = rows[0]
        status = str(remote.get("status") or "active").lower()
        db = get_session()
        try:
            user = db.get(User, self.user_id)
            if not user:
                return status
            user.cloud_status = status
            user.cloud_role = remote.get("role")
            if remote.get("full_name"):
                user.full_name = str(remote["full_name"])[:120]
            if user.profile and remote.get("examination"):
                user.profile.examination = str(remote["examination"])[:40]
            db.commit()
            return status
        finally:
            db.close()

    def _pull_notifications(self, cloud_user_id: str) -> int:
        """Pull admin messages into the local inbox without touching read state.

        Read/unread is intentionally local: opening the desktop inbox should
        not let one device change the presentation on another device or
        expose a write path for student accounts. The cursor and remote key
        make repeated offline recovery idempotent.
        """
        db = get_session()
        try:
            state = self._state(db)
            filters = {"user_id": f"eq.{cloud_user_id}"}
            if state.notifications_cursor:
                filters["updated_at"] = f"gt.{state.notifications_cursor}"
            select = "id,title,message,icon,created_at,updated_at"
            rows = self._pull_paginated(
                "notifications",
                select=select,
                filters=filters,
                order="updated_at.asc",
            )
            # A cursor can survive a clock adjustment or a first sync that
            # happened while the row was being inserted. Recheck the recent
            # inbox when the incremental query is empty so a message is never
            # silently skipped.
            if not rows and state.notifications_cursor:
                recent = self.client.get(
                    "notifications",
                    select=select,
                    filters={"user_id": f"eq.{cloud_user_id}"},
                    order="updated_at.desc",
                    limit=100,
                    offset=0,
                ) or []
                rows = recent if isinstance(recent, list) else []
            newest = parse_datetime(state.notifications_cursor)
            applied = 0
            for row in rows:
                remote_id = str(row.get("id") or "").strip()
                if not remote_id:
                    continue
                remote_updated = parse_datetime(row.get("updated_at")) or utc_now()
                newest = max(filter(None, [newest, remote_updated]), default=remote_updated)
                notification = (db.query(Notification)
                                .filter(Notification.remote_id == remote_id)
                                .first())
                is_new = notification is None
                if is_new:
                    notification = Notification(
                        user_id=self.user_id,
                        remote_id=remote_id,
                        is_read=False,
                    )
                    db.add(notification)
                notification.user_id = self.user_id
                notification.title = str(row.get("title") or "Notification")[:160]
                notification.message = str(row.get("message") or "")
                notification.icon = str(row.get("icon") or "bell")[:30]
                notification.created_at = (
                    parse_datetime(row.get("created_at"))
                    or notification.created_at
                    or utc_now()
                )
                notification.remote_updated_at = remote_updated
                applied += 1
            if newest:
                state.notifications_cursor = iso_datetime(newest)
            db.commit()
            return applied
        finally:
            db.close()

    def _claim_events(self) -> list[SyncOutbox]:
        db = get_session()
        try:
            now = utc_now()
            stale = now - timedelta(minutes=10)
            (db.query(SyncOutbox)
             .filter(SyncOutbox.user_id == self.user_id,
                     SyncOutbox.status == "processing",
                     SyncOutbox.updated_at < stale)
             .update({SyncOutbox.status: "pending", SyncOutbox.available_at: now},
                     synchronize_session=False))
            events = (db.query(SyncOutbox)
                      .filter(SyncOutbox.user_id == self.user_id,
                              SyncOutbox.status.in_(["pending", "failed"]),
                              SyncOutbox.available_at <= now)
                      .order_by(SyncOutbox.created_at.asc())
                      .limit(self.batch_size).all())
            if not events:
                db.commit()
                return []
            # Detach simple snapshots before the commit closes this session.
            claimed = []
            for event in events:
                event.status = "processing"
                event.retry_count = int(event.retry_count or 0) + 1
                event.updated_at = now
                claimed.append({
                    "id": event.id,
                    "event_id": event.event_id,
                    "entity_type": event.entity_type,
                    "entity_id": event.entity_id,
                    "operation": event.operation,
                    "payload": event.payload or {},
                    "retry_count": event.retry_count,
                })
            db.commit()
            # The caller receives dictionaries, not live ORM rows tied to a
            # closed worker session.
            return claimed
        finally:
            db.close()

    def _finish_event(self, event_id: int, success: bool, error: Optional[str] = None):
        db = get_session()
        try:
            event = db.get(SyncOutbox, event_id)
            if not event:
                return
            if success:
                event.status = "completed"
                event.processed_at = utc_now()
                event.last_error = None
            else:
                # Keep failed events retryable.  A capped exponential delay
                # avoids hammering a server while still recovering without a
                # manual "retry" button when connectivity returns.
                delay_seconds = min(3600, 2 ** min(int(event.retry_count or 1), 10))
                event.status = "pending"
                event.available_at = utc_now() + timedelta(seconds=delay_seconds)
                event.last_error = str(error or "Unknown synchronization error")[:2000]
            event.updated_at = utc_now()
            db.commit()
        finally:
            db.close()

    def _upload_outbox(self) -> int:
        self.last_upload_error = None
        self.last_upload_transient = False
        cloud_user_id = self._cloud_user_id() or getattr(self.client, "cloud_user_id", None)
        if not cloud_user_id:
            return 0
        uploaded = 0
        for event in self._claim_events():
            try:
                self._upload_event(event, cloud_user_id)
                self._finish_event(event["id"], True)
                uploaded += 1
            except SupabaseAuthError:
                self._finish_event(event["id"], False, "Supabase authentication is required")
                raise
            except SupabaseError as error:
                self.last_upload_error = str(error)
                self.last_upload_transient = is_transient_error(error)
                self._finish_event(event["id"], False, str(error))
                # A network failure should not prevent the next timer tick
                # from trying other independent events, but retaining the
                # first error makes the UI status meaningful.
                continue
            except Exception as error:
                logger.exception("Outbox event %s failed", event.get("event_id"))
                self.last_upload_error = str(error)
                self.last_upload_transient = False
                self._finish_event(event["id"], False, str(error))
        return uploaded

    def _upload_event(self, event: dict[str, Any], cloud_user_id: str):
        payload = dict(event.get("payload") or {})
        payload["user_id"] = cloud_user_id
        kind = event.get("entity_type")
        operation = event.get("operation")
        if kind == EVENT_ATTEMPT:
            self.client.rpc("ingest_exam_attempt", {"p_attempt": payload})
        elif kind == EVENT_PRACTICE:
            self.client.rpc("ingest_practice_session", {"p_session": payload})
        elif kind == EVENT_BOOKMARK:
            self._upload_bookmark(payload, operation, cloud_user_id)
        elif kind == EVENT_PROFILE:
            self.client.upsert(
                "student_progress", [{"user_id": cloud_user_id,
                                       "profile": payload}],
                on_conflict="user_id",
            )
        elif kind == EVENT_STUDY:
            self.client.upsert(
                "study_progress", [{
                    "user_id": cloud_user_id,
                    "client_entry_key": payload.get("client_entry_key"),
                    "study_date": payload.get("study_date"),
                    "subject": payload.get("subject"),
                    "is_review": payload.get("is_review", False),
                    "target_questions": payload.get("target_questions", 0),
                    "completed_questions": payload.get("completed_questions", 0),
                    "status": payload.get("status"),
                    "completed_at": payload.get("completed_at"),
                }], on_conflict="user_id,client_entry_key",
            )
        else:
            raise SupabaseError(f"Unsupported sync entity: {kind}")

    def _upload_bookmark(self, payload: dict[str, Any], operation: str,
                         cloud_user_id: str):
        key = payload.get("client_bookmark_key")
        if not key:
            raise SupabaseError("Bookmark event has no stable client key")
        if operation == _OPERATION_DELETE:
            self.client.delete("bookmarks", {
                "user_id": f"eq.{cloud_user_id}",
                "client_key": f"eq.{key}",
            })
            return
        self.client.upsert("bookmarks", [{
            "user_id": cloud_user_id,
            "client_key": key,
            "question_id": payload.get("remote_question_id"),
            "legacy_question_id": payload.get("local_question_id"),
            "created_at": payload.get("created_at"),
        }], on_conflict="user_id,client_key")

    def pending_count(self) -> int:
        db = get_session()
        try:
            return (db.query(SyncOutbox)
                    .filter(SyncOutbox.user_id == self.user_id,
                            SyncOutbox.status.in_(["pending", "failed", "processing"]))
                    .count())
        finally:
            db.close()


def outbox_snapshot(user_id: int) -> list[dict[str, Any]]:
    """A diagnostic helper used by tests and a future sync settings screen."""
    db = get_session()
    try:
        rows = (db.query(SyncOutbox).filter(SyncOutbox.user_id == user_id)
                .order_by(SyncOutbox.created_at.asc()).all())
        return [{
            "event_id": row.event_id,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "operation": row.operation,
            "status": row.status,
            "retry_count": row.retry_count,
            "last_error": row.last_error,
        } for row in rows]
    finally:
        db.close()
