import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.database.db as db_module
from app.database.db import get_session
from app.database.seed import run_seed
from app.models.models import Base, ExamAttempt, PracticeSession
from app.repositories.repo import SessionRepository
from app.services import auth_service, catalog_service, exam_service, practice_service


class FakeSupabaseClient:
    """Minimal Auth client double for password-convergence tests."""

    def __init__(self):
        self.configured = True
        self.session = None
        self.sign_in_ok = True
        self.signed_in = []
        self.updated_passwords = []

    def sign_in(self, email, password):
        self.signed_in.append((email, password))
        if not self.sign_in_ok:
            from app.services.supabase_client import SupabaseError
            raise SupabaseError("Invalid login credentials", 400)
        return object()

    def update_password(self, new_password):
        self.updated_passwords.append(new_password)
        return {"ok": True}


class CoreFlowTests(unittest.TestCase):
    """Regression coverage for the persistence and exam-flow fixes."""

    def setUp(self):
        self.previous_engine = db_module.engine
        self.previous_factory = db_module.SessionFactory
        self.previous_session_local = db_module.SessionLocal

        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.factory = sessionmaker(
            bind=self.engine, autoflush=False, expire_on_commit=False)
        self.session_local = scoped_session(self.factory)
        db_module.engine = self.engine
        db_module.SessionFactory = self.factory
        db_module.SessionLocal = self.session_local

        Base.metadata.create_all(self.engine)
        run_seed()
        self.user = auth_service.login("demo@exampro.local", "Demo@12345")

    def tearDown(self):
        self.session_local.remove()
        self.engine.dispose()
        db_module.engine = self.previous_engine
        db_module.SessionFactory = self.previous_factory
        db_module.SessionLocal = self.previous_session_local

    def test_login_accepts_email_and_username_style_identifier(self):
        self.assertEqual(
            auth_service.login(self.user.full_name, "Demo@12345").id,
            self.user.id,
        )

    def test_demo_seed_summaries_match_answer_rows(self):
        db = get_session()
        for attempt in db.query(ExamAttempt).filter_by(user_id=self.user.id):
            actual = sum(bool(answer.is_correct) for answer in attempt.answers)
            breakdown = sum(
                value.get("correct", 0)
                for value in (attempt.subject_breakdown or {}).values()
            )
            self.assertEqual(attempt.correct_answers, actual)
            self.assertEqual(actual, breakdown)

        for session in db.query(PracticeSession).filter_by(user_id=self.user.id):
            for answer in session.answers:
                self.assertEqual(
                    answer.is_correct,
                    bool(answer.selected_option)
                    and answer.selected_option == answer.question.correct_answer,
                )

    def test_randomized_mixed_practice_resumes_exact_questions(self):
        questions = practice_service.build_practice_set(
            "Mixed Practice", None, None, None, count=10, randomize=True)
        session = practice_service.start_session(
            self.user.id, "Mixed Practice", "Mixed", None, None, "instant")
        answers = {questions[0].id: questions[0].correct_answer}
        practice_service.save_quit_state(
            session.id,
            current_index=4,
            answers=answers,
            seconds_elapsed=42,
            question_ids=[question.id for question in questions],
        )

        resumed = practice_service.resume_session_data(self.user.id, session.id)
        self.assertIsNotNone(resumed)
        self.assertEqual(
            [question.id for question in resumed["questions"]],
            [question.id for question in questions],
        )
        self.assertEqual(resumed["answers"], answers)
        self.assertEqual(resumed["current_index"], 4)

    def test_mock_exam_resume_state_round_trips_exact_questions(self):
        blueprint, questions = exam_service.build_mock_exam("UTME", self.user.id)
        attempt = exam_service.start_attempt(
            self.user.id,
            "UTME",
            blueprint["subjects"],
            blueprint["duration_minutes"],
            len(questions),
        )
        selected = {questions[0].id: "A"}
        marked = {questions[1].id}
        exam_service.save_resume_state(
            attempt.id,
            index=3,
            answers=selected,
            marked=marked,
            remaining_seconds=321,
            question_ids=[question.id for question in questions],
        )

        resumed = exam_service.resume_attempt_data(self.user.id, attempt.id)
        self.assertIsNotNone(resumed)
        self.assertEqual(
            [question.id for question in resumed["questions"]],
            [question.id for question in questions],
        )
        self.assertEqual(resumed["index"], 3)
        self.assertEqual(resumed["answers"], selected)
        self.assertEqual(resumed["marked"], marked)
        self.assertEqual(resumed["remaining_seconds"], 321)
        self.assertEqual(
            resumed["elapsed_seconds"],
            blueprint["duration_minutes"] * 60 - 321,
        )
        self.assertEqual(attempt.scoring_rules["negative_marking"], True)
        self.assertEqual(attempt.timing_rules["auto_submit_on_timeout"], True)

        exam_service.discard_resume_state(attempt.id)
        self.assertIsNone(exam_service.get_resumable_attempt(self.user.id))

    def test_utme_negative_marking_and_timeout_are_persisted(self):
        blueprint, questions = exam_service.build_mock_exam("UTME", self.user.id)
        questions = questions[:3]
        attempt = exam_service.start_attempt(
            self.user.id,
            "UTME",
            blueprint["subjects"],
            blueprint["duration_minutes"],
            len(questions),
        )
        wrong_option = next(
            option for option in "ABCD" if option != questions[1].correct_answer)
        submitted = exam_service.submit_attempt(
            attempt.id,
            self.user.id,
            questions,
            {questions[0].id: questions[0].correct_answer,
             questions[1].id: wrong_option},
            time_used_seconds=blueprint["duration_minutes"] * 60,
            marked_questions={questions[2].id},
            timed_out=True,
        )

        self.assertEqual(submitted.correct_answers, 1)
        self.assertEqual(submitted.score, 0.75)
        self.assertEqual(submitted.max_score, 3.0)
        self.assertEqual(submitted.negative_marks, 0.25)
        self.assertTrue(submitted.timed_out)
        self.assertEqual(submitted.subject_breakdown[questions[1].subject]["wrong"], 1)

    def test_mock_exam_is_unique_and_persists_review_marks(self):
        blueprint, questions = exam_service.build_mock_exam("UTME", self.user.id)
        self.assertEqual(len(questions), blueprint["questions"])
        self.assertEqual(len(questions), len({question.id for question in questions}))

        attempt = exam_service.start_attempt(
            self.user.id,
            "UTME",
            blueprint["subjects"],
            blueprint["duration_minutes"],
            len(questions),
        )
        selected = {questions[0].id: questions[0].correct_answer}
        exam_service.submit_attempt(
            attempt.id,
            self.user.id,
            questions[:3],
            selected,
            time_used_seconds=10,
            marked_questions={questions[0].id, questions[1].id},
        )
        answers = SessionRepository(get_session()).answers_for_attempt(attempt.id)
        self.assertEqual(
            {answer.question_id for answer in answers if answer.marked_for_review},
            {questions[0].id, questions[1].id},
        )

    def test_legacy_study_plan_adapter_uses_dated_plan(self):
        view = catalog_service.get_study_plan(self.user.id)
        self.assertEqual(len(view), 7)
        updated = catalog_service.update_study_plan(
            self.user.id,
            {"Monday": "Mathematics", "Tuesday": "Review Day"},
        )
        self.assertEqual(len(updated), 7)
        self.assertEqual(updated[0]["activity"], "Mathematics")
        self.assertEqual(updated[1]["activity"], "Review Day")

    def test_login_adopts_password_reset_through_the_admin_console(self):
        from unittest import mock

        fake = FakeSupabaseClient()
        with mock.patch("app.services.supabase_client.SupabaseClient",
                        return_value=fake):
            # The student set a new password through the admin console's
            # Supabase recovery email; the desktop must accept it instead of
            # locking them out, and converge the local hash to match.
            user = auth_service.login("demo@exampro.local", "Cloud@9876")
            self.assertEqual(user.id, self.user.id)
            again = auth_service.login("demo@exampro.local", "Cloud@9876")
            self.assertEqual(again.id, self.user.id)
            # The superseded password is now wrong on both sides.
            fake.sign_in_ok = False
            with self.assertRaises(auth_service.AuthError):
                auth_service.login("demo@exampro.local", "Demo@12345")
        self.assertEqual(fake.signed_in, [
            ("demo@exampro.local", "Cloud@9876"),
            # The rejected legacy password was also refused by the cloud.
            ("demo@exampro.local", "Demo@12345"),
        ])

    def test_change_password_pushes_the_new_password_to_supabase(self):
        from unittest import mock

        from app.services.supabase_client import AuthSession

        fake = FakeSupabaseClient()
        self.user.cloud_user_id = "cloud-user-1"
        get_session().commit()
        fake.session = AuthSession("access", "refresh", "cloud-user-1")
        with mock.patch("app.services.supabase_client.SupabaseClient",
                        return_value=fake):
            auth_service.change_password(
                self.user.id, "Demo@12345", "New@12345", "New@12345")
        # Both apps keep using the same password; nothing is left stale.
        self.assertEqual(fake.updated_passwords, ["New@12345"])
        self.assertIsNotNone(auth_service.login(self.user.email, "New@12345"))

    def test_desktop_password_reset_mirrors_to_supabase(self):
        from unittest import mock

        from app.services.supabase_client import AuthSession

        fake = FakeSupabaseClient()
        self.user.cloud_user_id = "cloud-user-1"
        get_session().commit()
        fake.session = AuthSession("access", "refresh", "cloud-user-1")
        with mock.patch("app.services.supabase_client.SupabaseClient",
                        return_value=fake):
            auth_service.reset_password(
                "demo@exampro.local", "Reset@1234", "Reset@1234")
        self.assertEqual(fake.updated_passwords, ["Reset@1234"])


if __name__ == "__main__":
    unittest.main()
