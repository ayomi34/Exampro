import unittest
from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.database.db as db_module
from app.database.db import get_session
from app.models.models import (
    Base, Exam, ExamAttempt, Notification, Profile, Question, SyncOutbox, User,
)
from app.repositories.repo import BookmarkRepository, SessionRepository
from app.services import exam_service, practice_service
from app.services.sync_service import (
    SyncManager,
    build_profile_payload,
    queue_event,
    queue_profile_progress,
)
from app.services.supabase_client import (
    AuthSession,
    SupabaseError,
    is_already_registered,
    is_transient_error,
)


class FakeCloud:
    configured = True
    session = object()
    cloud_user_id = "cloud-user-1"

    def __init__(self, question_rows=None, exam_rows=None, notification_rows=None,
                 profile_rows=None, fail_rpc=False):
        self.question_rows = question_rows or []
        self.exam_rows = exam_rows or []
        self.notification_rows = notification_rows or []
        self.profile_rows = profile_rows or []
        self.fail_rpc = fail_rpc
        self.rpc_calls = []
        self.upsert_calls = []

    def get(self, table, **kwargs):
        if table == "questions":
            return self.question_rows
        if table == "mock_exams":
            return self.exam_rows
        if table == "notifications":
            return self.notification_rows
        if table == "profiles":
            return self.profile_rows
        return []

    def rpc(self, name, payload):
        self.rpc_calls.append((name, payload))
        if isinstance(self.fail_rpc, Exception):
            raise self.fail_rpc
        if self.fail_rpc:
            raise SupabaseError("network down")
        return {"ok": True}

    def upsert(self, table, rows, **kwargs):
        self.upsert_calls.append((table, rows, kwargs))
        return rows

    def delete(self, table, filters):
        return None


class FakeAuthCloud:
    """Auth-focused fake for ``SyncManager.authenticate`` convergence tests."""

    configured = True

    def __init__(self, session=None, sign_in_plan=None, sign_up_plan=None,
                 sign_up_session=None):
        self.session = session
        self.cloud_user_id = session.user_id if session else None
        self.sign_in_plan = list(sign_in_plan or [])
        self.sign_up_plan = list(sign_up_plan or [])
        self.sign_up_session = sign_up_session
        self.sign_in_calls = []
        self.sign_up_calls = []
        self.update_password_calls = []

    def sign_in(self, email, password):
        self.sign_in_calls.append((email, password))
        outcome = (self.sign_in_plan.pop(0) if self.sign_in_plan
                   else SupabaseError("Invalid login credentials", 400))
        if isinstance(outcome, Exception):
            raise outcome
        self.session = outcome
        self.cloud_user_id = outcome.user_id
        return outcome

    def sign_up(self, email, password, full_name=""):
        self.sign_up_calls.append((email, password, full_name))
        outcome = (self.sign_up_plan.pop(0) if self.sign_up_plan
                   else self.sign_up_session)
        if isinstance(outcome, Exception):
            raise outcome
        if outcome is None:
            return None
        self.session = outcome
        self.cloud_user_id = outcome.user_id
        return outcome

    def update_password(self, new_password):
        self.update_password_calls.append(new_password)
        return {"ok": True}


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.previous_engine = db_module.engine
        self.previous_factory = db_module.SessionFactory
        self.previous_session_local = db_module.SessionLocal
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        self.factory = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        self.session_local = scoped_session(self.factory)
        db_module.engine = self.engine
        db_module.SessionFactory = self.factory
        db_module.SessionLocal = self.session_local
        Base.metadata.create_all(self.engine)

        db = get_session()
        self.user = User(
            full_name="Offline Student", email="offline@example.com",
            password_hash="$2b$12$local-only-hash",
        )
        db.add(self.user)
        db.flush()
        db.add(Profile(user_id=self.user.id, onboarding_complete=True,
                       subjects=["Mathematics"], total_questions=0, total_correct=0))
        self.questions = [
            Question(
                examination="UTME", subject="Mathematics", topic="Algebra",
                question_text="What is two plus two?", option_a="3", option_b="4",
                option_c="5", option_d="6", correct_answer="B", explanation="",
                difficulty="Easy", year=2026,
            ),
            Question(
                examination="UTME", subject="Physics", topic="Motion",
                question_text="A unit of force is?", option_a="Joule", option_b="Newton",
                option_c="Watt", option_d="Volt", correct_answer="B", explanation="",
                difficulty="Easy", year=2026,
            ),
        ]
        db.add_all(self.questions)
        db.commit()
        db.refresh(self.user)

    def tearDown(self):
        self.session_local.remove()
        self.engine.dispose()
        db_module.engine = self.previous_engine
        db_module.SessionFactory = self.previous_factory
        db_module.SessionLocal = self.previous_session_local

    def test_completed_attempt_and_outbox_share_a_commit_and_never_include_hash(self):
        db = get_session()
        attempt = SessionRepository(db).start_exam_attempt(
            self.user.id, "UTME", ["Mathematics"], 30, 2)
        submitted = exam_service.submit_attempt(
            attempt.id, self.user.id, self.questions,
            {self.questions[0].id: "B"}, time_used_seconds=12)
        self.assertEqual(submitted.status, "completed")

        events = db.query(SyncOutbox).filter_by(user_id=self.user.id).all()
        self.assertEqual({event.entity_type for event in events},
                         {"exam_attempt", "profile_progress"})
        attempt_event = next(event for event in events if event.entity_type == "exam_attempt")
        self.assertEqual(len(attempt_event.payload["answers"]), 2)
        self.assertNotIn("password_hash", str(attempt_event.payload))
        self.assertNotIn(self.user.password_hash, str(attempt_event.payload))

    def test_completed_practice_and_answers_are_queued_as_one_snapshot(self):
        db = get_session()
        session = practice_service.start_session(
            self.user.id, "UTME", "Mathematics", "Algebra", "Easy", "instant")
        completed = practice_service.complete_session(
            session.id, 2, 1, 18, self.user.id,
            answers_map={self.questions[0].id: "B", self.questions[1].id: "A"},
            questions=self.questions,
        )
        self.assertEqual(completed.status, "completed")
        event = db.query(SyncOutbox).filter_by(entity_type="practice_session").one()
        self.assertEqual(len(event.payload["answers"]), 2)
        self.assertEqual(event.payload["correct_answers"], 1)

    def test_rollback_removes_local_change_and_its_outbox_event_together(self):
        db = get_session()
        user_id = self.user.id
        queue_profile_progress(db, user_id)
        # The helper itself never commits; a caller can safely roll back the
        # surrounding local mutation and its event as one unit.
        db.rollback()
        self.assertEqual(db.query(SyncOutbox).count(), 0)

    def test_bookmark_toggle_is_queued_transactionally(self):
        db = get_session()
        repo = BookmarkRepository(db)
        self.assertTrue(repo.toggle(self.user.id, self.questions[0].id))
        event = db.query(SyncOutbox).filter_by(entity_type="bookmark").one()
        self.assertEqual(event.operation, "upsert")
        self.assertFalse(repo.toggle(self.user.id, self.questions[0].id))
        events = db.query(SyncOutbox).filter_by(entity_type="bookmark").all()
        self.assertEqual(len(events), 2)
        self.assertEqual({row.operation for row in events}, {"upsert", "delete"})

    def test_started_exam_queues_live_progress_snapshot(self):
        attempt = exam_service.start_attempt(
            self.user.id, "UTME", ["Mathematics"], 60, 2)
        exam_service.save_resume_state(
            attempt.id, 1, {self.questions[0].id: "B"}, set(), 3_000,
            [self.questions[0].id, self.questions[1].id],
        )

        db = get_session()
        event = db.query(SyncOutbox).filter_by(
            user_id=self.user.id, entity_type="exam_attempt").one()
        client_key = event.payload["client_attempt_id"]
        self.assertEqual(event.payload["status"], "in_progress")
        self.assertEqual(event.payload["answered_questions"], 1)
        self.assertEqual(event.payload["total_questions"], 2)
        self.assertEqual(event.payload["progress_percent"], 50.0)
        self.assertEqual(event.payload["current_question_index"], 1)
        self.assertEqual(event.payload["remaining_seconds"], 3_000)
        self.assertTrue(client_key.startswith("exampro:attempt:"))

        submitted = exam_service.submit_attempt(
            attempt.id, self.user.id, self.questions,
            {self.questions[0].id: "B", self.questions[1].id: "A"}, 42)
        event = db.query(SyncOutbox).filter_by(
            user_id=self.user.id, entity_type="exam_attempt").one()
        self.assertEqual(submitted.status, "completed")
        self.assertEqual(event.payload["status"], "completed")
        self.assertEqual(event.payload["client_attempt_id"], client_key)
        self.assertEqual(event.payload["remaining_seconds"], 0)

    def test_abandoning_attempt_updates_the_existing_cloud_snapshot(self):
        attempt = exam_service.start_attempt(
            self.user.id, "UTME", ["Mathematics"], 30, 2)
        exam_service.save_resume_state(
            attempt.id, 0, {self.questions[0].id: "B"}, set(), 1_200,
            [self.questions[0].id, self.questions[1].id],
        )
        db = get_session()
        before = db.query(SyncOutbox).filter_by(
            user_id=self.user.id, entity_type="exam_attempt").one()
        client_key = before.payload["client_attempt_id"]

        abandoned = exam_service.discard_resume_state(attempt.id, self.user.id)
        after = db.query(SyncOutbox).filter_by(
            user_id=self.user.id, entity_type="exam_attempt").one()
        self.assertEqual(abandoned.status, "abandoned")
        self.assertEqual(after.payload["status"], "abandoned")
        self.assertEqual(after.payload["client_attempt_id"], client_key)
        self.assertEqual(after.payload["remaining_seconds"], 0)

    def test_pull_updates_questions_and_mock_exam_settings_for_offline_use(self):
        remote_question = {
            "id": "question-cloud-1",
            "legacy_id": None,
            "examination": "UTME",
            "subject": "Mathematics",
            "topic": "Functions",
            "question_text": "Cloud question",
            "option_a": "A", "option_b": "B", "option_c": "C", "option_d": "D",
            "correct_answer": "C", "explanation": "Cloud explanation",
            "difficulty": "Medium", "year": 2026, "marks": 1,
            "is_active": True, "deleted_at": None,
            "updated_at": "2026-11-28T10:00:00Z",
        }
        remote_exam = {
            "id": "exam-cloud-1", "code": "UTME", "name": "Managed UTME",
            "duration_minutes": 75, "question_count": 25,
            "negative_marking": True, "negative_mark_ratio": 0.2,
            "is_active": True, "updated_at": "2026-11-28T10:00:00Z",
        }
        manager = SyncManager(
            self.user.id,
            FakeCloud([remote_question], [remote_exam]),
        )
        result = manager.sync_once()
        self.assertEqual(result["status"], "synced")

        db = get_session()
        cloud_q = db.query(Question).filter_by(remote_id="question-cloud-1").one()
        self.assertEqual(cloud_q.question_text, "Cloud question")
        exam = db.query(Exam).filter_by(code="UTME").one()
        self.assertEqual(exam.duration_minutes, 75)
        self.assertEqual(exam.question_count, 25)
        self.assertTrue(exam.negative_marking)

    def test_admin_mock_exam_pull_is_available_to_desktop_selection(self):
        remote_exam = {
            "id": "exam-cloud-bece",
            "code": "BECE",
            "name": "Basic Education Certificate Examination",
            "duration_minutes": 60,
            "question_count": 80,
            "negative_marking": False,
            "negative_mark_ratio": 0,
            "is_active": True,
            "updated_at": "2026-11-29T10:05:05Z",
        }
        manager = SyncManager(self.user.id, FakeCloud(exam_rows=[remote_exam]))
        result = manager.sync_once()
        self.assertEqual(result["status"], "synced")

        choices = exam_service.available_examinations()
        bece = next(choice for choice in choices if choice["code"] == "BECE")
        self.assertEqual(bece["name"], "Basic Education Certificate Examination")
        self.assertEqual(bece["description"], "Admin-published mock examination")

    def test_admin_notifications_pull_into_local_inbox_idempotently(self):
        remote_notification = {
            "id": "notification-cloud-1",
            "title": "Exam schedule update",
            "message": "The Saturday mock exam starts at 9:00 AM.",
            "icon": "clock",
            "created_at": "2026-11-29T08:00:00Z",
            "updated_at": "2026-11-29T08:00:00Z",
        }
        manager = SyncManager(
            self.user.id, FakeCloud(notification_rows=[remote_notification]))
        result = manager.sync_once()
        self.assertEqual(result["status"], "synced")

        db = get_session()
        notification = db.query(Notification).filter_by(
            remote_id="notification-cloud-1").one()
        self.assertEqual(notification.user_id, self.user.id)
        self.assertFalse(notification.is_read)
        notification.is_read = True
        db.commit()

        manager.sync_once()
        notifications = db.query(Notification).filter_by(
            remote_id="notification-cloud-1").all()
        self.assertEqual(len(notifications), 1)
        self.assertTrue(notifications[0].is_read)

    def test_admin_suspension_is_mirrored_to_local_account_status(self):
        manager = SyncManager(
            self.user.id,
            FakeCloud(profile_rows=[{
                "id": "cloud-user-1",
                "full_name": "Offline Student",
                "role": "student",
                "status": "suspended",
                "examination": "UTME",
            }]),
        )
        result = manager.sync_once()
        self.assertEqual(result["status"], "account_suspended")
        db = get_session()
        user = db.get(User, self.user.id)
        self.assertEqual(user.cloud_status, "suspended")
        self.assertEqual(user.cloud_role, "student")

    def test_catalog_filters_match_each_remote_table_schema(self):
        manager = SyncManager(self.user.id, FakeCloud())
        question_filters = manager._cursor_filters(None, "questions")
        exam_filters = manager._cursor_filters(None, "mock_exams")
        self.assertEqual(question_filters["deleted_at"], "is.null")
        self.assertNotIn("deleted_at", exam_filters)
        self.assertEqual(exam_filters["is_active"], "eq.true")

    def test_retry_is_delayed_and_the_same_event_is_uploaded_once_after_recovery(self):
        db = get_session()
        queue_event(db, self.user.id, "profile_progress", self.user.id,
                    "upsert", build_profile_payload(db, self.user.id))
        db.commit()
        cloud = FakeCloud(fail_rpc=True)
        manager = SyncManager(self.user.id, cloud)
        # Profile events use upsert, so make the fake fail through the generic
        # upload path by changing the event to an attempt event.
        event = db.query(SyncOutbox).one()
        event.entity_type = "exam_attempt"
        event.payload = {"client_attempt_id": "stable-attempt", "answers": []}
        db.commit()
        first = manager.sync_once()
        self.assertEqual(first["status"], "offline")
        db.expire_all()
        event = db.query(SyncOutbox).one()
        self.assertEqual(event.status, "pending")
        self.assertGreater(event.retry_count, 0)
        self.assertEqual(len(cloud.rpc_calls), 1)

        cloud.fail_rpc = False
        event.available_at = datetime.utcnow() - timedelta(seconds=1)
        db.commit()
        second = manager.sync_once()
        self.assertEqual(second["uploaded"], 1)
        db.expire_all()
        self.assertEqual(db.query(SyncOutbox).one().status, "completed")
        self.assertEqual(len(cloud.rpc_calls), 2)

    def test_definitive_server_rejection_is_sync_issue_not_offline(self):
        # "Offline" must be reserved for an unreachable network.  A real
        # answer from Supabase — e.g. the question bank retired a question a
        # queued answer still references — is a sync issue, or the indicator
        # lies to the student while the network is perfectly fine.
        db = get_session()
        queue_event(db, self.user.id, "exam_attempt", 1,
                    "upsert", {"client_attempt_id": "definitive-fail-attempt",
                               "answers": []})
        db.commit()
        cloud = FakeCloud(fail_rpc=SupabaseError(
            "violates foreign key constraint", 400))
        manager = SyncManager(self.user.id, cloud)
        result = manager.sync_once()
        self.assertEqual(result["status"], "error")
        self.assertIn("foreign key", result["error"])

        # A network-unreachable failure of the same upload stays "offline"
        # so the fast-retry loop keeps its meaning.
        cloud.fail_rpc = SupabaseError("network unreachable")
        db.expire_all()
        event = db.query(SyncOutbox).one()
        event.available_at = datetime.utcnow() - timedelta(seconds=1)
        db.commit()
        second = manager.sync_once()
        self.assertEqual(second["status"], "offline")

    def test_admin_question_unpublish_reaches_the_local_bank_and_back(self):
        remote_question = {
            "id": "question-cloud-1",
            "legacy_id": None,
            "examination": "UTME",
            "subject": "Mathematics",
            "topic": "Functions",
            "question_text": "Cloud question",
            "option_a": "A", "option_b": "B", "option_c": "C", "option_d": "D",
            "correct_answer": "C", "explanation": "",
            "difficulty": "Medium", "year": 2026, "marks": 1,
            "is_active": True, "deleted_at": None,
            "updated_at": "2026-11-28T10:00:00Z",
        }
        cloud = FakeCloud([remote_question])
        manager = SyncManager(self.user.id, cloud)
        manager.sync_once()

        db = get_session()
        cloud_q = db.query(Question).filter_by(remote_id="question-cloud-1").one()
        self.assertTrue(bool(cloud_q.is_active))

        # An admin un-publishes (or soft-deletes) the question: the row is no
        # longer part of the student's readable set, and the local bank must
        # stop serving it even though the incremental cursor can't see it.
        cloud.question_rows = []
        manager.sync_once()
        db.expire_all()
        cloud_q = db.query(Question).filter_by(remote_id="question-cloud-1").one()
        self.assertFalse(bool(cloud_q.is_active))

        # Re-publishing bumps updated_at, so the normal pull restores it.
        cloud.question_rows = [{**remote_question,
                                "updated_at": "2026-11-29T10:00:00Z"}]
        manager.sync_once()
        db.expire_all()
        cloud_q = db.query(Question).filter_by(remote_id="question-cloud-1").one()
        self.assertTrue(bool(cloud_q.is_active))

        # Seeded, never-uploaded questions are local and stay untouched.
        local_only = db.query(Question).filter(
            Question.remote_id.is_(None)).all()
        self.assertTrue(local_only)
        self.assertTrue(all(row.is_active is not False for row in local_only))

    def test_admin_mock_exam_deactivation_removes_it_from_desktop_selection(self):
        remote_exam = {
            "id": "exam-cloud-bece",
            "code": "BECE",
            "name": "Basic Education Certificate Examination",
            "duration_minutes": 60,
            "question_count": 80,
            "negative_marking": False,
            "negative_mark_ratio": 0,
            "is_active": True,
            "updated_at": "2026-11-29T10:05:05Z",
        }
        cloud = FakeCloud(exam_rows=[remote_exam])
        manager = SyncManager(self.user.id, cloud)
        manager.sync_once()
        codes = [choice["code"] for choice in exam_service.available_examinations()]
        self.assertIn("BECE", codes)

        # Deactivating the exam in the admin console hides it from students
        # entirely (RLS); absence must still reach the desktop selection.
        cloud.exam_rows = []
        manager.sync_once()
        db = get_session()
        bece = db.query(Exam).filter_by(code="BECE").one()
        self.assertFalse(bool(bece.is_active))
        codes = [choice["code"] for choice in exam_service.available_examinations()]
        self.assertNotIn("BECE", codes)

    def test_practice_snapshot_keeps_one_stable_cloud_key_across_uploads(self):
        db = get_session()
        practice = practice_service.start_session(
            self.user.id, "UTME", "Mathematics", "Algebra", "Easy", "instant")
        practice_service.complete_session(
            practice.id, 2, 1, 18, self.user.id,
            answers_map={self.questions[0].id: "B", self.questions[1].id: "A"},
            questions=self.questions,
        )
        first = db.query(SyncOutbox).filter_by(
            entity_type="practice_session").one()
        key = first.payload["client_session_id"]
        self.assertTrue(key.startswith("exampro:practice:"))

        # A later re-queue of the same local session (e.g. after the first
        # event completed) must upsert the same cloud row, not duplicate it.
        first.status = "completed"
        db.commit()
        from app.services.sync_service import queue_practice_session
        queue_practice_session(db, practice)
        db.commit()
        events = (db.query(SyncOutbox)
                  .filter_by(entity_type="practice_session")
                  .order_by(SyncOutbox.id.asc()).all())
        self.assertEqual(len(events), 2)
        self.assertEqual(events[1].payload["client_session_id"], key)

    def test_sync_authenticate_heals_cloud_password_after_offline_change(self):
        db = get_session()
        self.user.cloud_user_id = "cloud-user-1"
        db.commit()
        session = AuthSession("access-token", "refresh-token", "cloud-user-1")
        cloud = FakeAuthCloud(session=session)
        # The stored refresh session lets the first sync continue, but the
        # Supabase password is stale after an offline desktop change.
        cloud.sign_in_plan = [
            SupabaseError("Invalid login credentials", 400),
            AuthSession("access-token-2", "refresh-token-2", "cloud-user-1"),
        ]
        manager = SyncManager(self.user.id, cloud)
        result = manager.authenticate("student@example.com", "Local@Pass1")
        self.assertEqual(result, "linked")
        self.assertEqual(cloud.update_password_calls, ["Local@Pass1"])
        self.assertEqual(len(cloud.sign_in_calls), 2)

    def test_sync_authenticate_creates_cloud_identity_for_legacy_accounts(self):
        # A local account created before Supabase was configured has no cloud
        # identity yet; signing in with the same email and password must
        # create one instead of leaving sync dead forever.
        cloud = FakeAuthCloud(
            sign_up_session=AuthSession("a", "r", "cloud-user-2"))
        manager = SyncManager(self.user.id, cloud)
        result = manager.authenticate("student@example.com", "Local@Pass1")
        self.assertEqual(result, "linked")
        self.assertEqual(len(cloud.sign_up_calls), 1)
        db = get_session()
        user = db.get(User, self.user.id)
        self.assertEqual(user.cloud_user_id, "cloud-user-2")

    def test_sync_authenticate_reports_confirmation_for_new_signup(self):
        cloud = FakeAuthCloud(sign_up_session=None)
        manager = SyncManager(self.user.id, cloud)
        result = manager.authenticate("student@example.com", "Local@Pass1")
        self.assertEqual(result, "confirmation_required")

    def test_offline_signup_raises_transient_error_and_links_on_retry(self):
        # Creating an account while the network is down must surface a
        # *transient* error — so the sync worker keeps the credentials and
        # retries automatically — and the identical retry call must finish
        # the registration once the network is back.
        cloud = FakeAuthCloud(sign_up_plan=[
            SupabaseError("Supabase is unreachable: timed out"),
            AuthSession("a", "r", "cloud-user-4"),
        ])
        manager = SyncManager(self.user.id, cloud)
        with self.assertRaises(SupabaseError) as caught:
            manager.authenticate("student@example.com", "Local@Pass1", create=True)
        self.assertTrue(is_transient_error(caught.exception),
                        "an unreachable network must be classified transient")
        db = get_session()
        user = db.get(User, self.user.id)
        self.assertIsNone(user.cloud_user_id,
                          "a failed signup attempt must not half-link the account")
        result = manager.authenticate("student@example.com", "Local@Pass1", create=True)
        self.assertEqual(result, "linked")
        db = get_session()
        user = db.get(User, self.user.id)
        self.assertEqual(user.cloud_user_id, "cloud-user-4")

    def test_signup_finishes_by_signing_in_when_the_first_reply_was_lost(self):
        # A signup that reached GoTrue but whose reply never arrived (the
        # connection dropped mid-request) fails its retry with "already
        # registered".  The link must complete by signing in with the same
        # credentials instead of leaving the account stranded.
        cloud = FakeAuthCloud(
            sign_up_plan=[SupabaseError("User already registered", 422)],
            sign_in_plan=[AuthSession("a", "r", "cloud-user-5")],
        )
        manager = SyncManager(self.user.id, cloud)
        result = manager.authenticate("student@example.com", "Local@Pass1", create=True)
        self.assertEqual(result, "linked")
        self.assertEqual(len(cloud.sign_up_calls), 1)
        self.assertEqual(len(cloud.sign_in_calls), 1)
        db = get_session()
        user = db.get(User, self.user.id)
        self.assertEqual(user.cloud_user_id, "cloud-user-5")

    def test_transient_and_already_registered_error_classification(self):
        # Unreachable / temporary server problems must be retryable…
        self.assertTrue(is_transient_error(SupabaseError("Supabase is unreachable: x")))
        self.assertTrue(is_transient_error(SupabaseError("bad gateway", 502)))
        self.assertTrue(is_transient_error(SupabaseError("slow down", 429)))
        self.assertTrue(is_transient_error(SupabaseError("timeout", 408)))
        # …but a definitive server answer must never loop.
        self.assertFalse(is_transient_error(SupabaseError("Invalid login credentials", 400)))
        self.assertFalse(is_transient_error(SupabaseError("already registered", 422)))
        self.assertFalse(is_transient_error(
            SupabaseError("Supabase is not configured for this desktop installation.")))
        self.assertTrue(is_already_registered(SupabaseError("User already registered", 422)))
        self.assertTrue(is_already_registered(
            SupabaseError("A user with this email address has already been registered", 400)))
        self.assertFalse(is_already_registered(SupabaseError("Invalid login credentials", 400)))


if __name__ == "__main__":
    unittest.main()
