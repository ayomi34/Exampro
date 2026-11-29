"""Repository layer: encapsulates all direct database queries.

Keeping queries here (rather than scattered through the UI/service layers)
makes the persistence approach swappable and keeps business logic testable.
"""
from datetime import datetime
import random

from sqlalchemy import func, or_

from app.models.models import (
    User, Profile, Question, Answer, PracticeSession, ExamAttempt,
    Bookmark, StudyPlan, StudyPlanEntry, Achievement, Setting, Notification,
    Subject, UserSubject,
)


class UserRepository:
    def __init__(self, session):
        self.db = session

    def get_by_email(self, email: str):
        return self.db.query(User).filter(func.lower(User.email) == email.lower()).first()

    def get_by_identifier(self, identifier: str):
        """Find a user by email or their exact full name.

        The auth UI accepts an email address or username-style identifier;
        this local app does not have a separate username column, so the
        registered full name is the username-compatible fallback.
        """
        normalized = (identifier or "").strip().lower()
        return self.db.query(User).filter(
            or_(func.lower(User.email) == normalized,
                func.lower(User.full_name) == normalized)
        ).first()

    def get_by_id(self, user_id: int):
        return self.db.get(User, user_id)

    def create(self, full_name: str, email: str, password_hash: str) -> User:
        user = User(full_name=full_name, email=email, password_hash=password_hash)
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        # create dependent rows
        self.db.add(Profile(user_id=user.id))
        self.db.add(Setting(user_id=user.id))
        self.db.commit()
        return user

    def update_password(self, user: User, password_hash: str):
        user.password_hash = password_hash
        self.db.commit()


class ProfileRepository:
    def __init__(self, session):
        self.db = session

    def get(self, user_id: int) -> Profile:
        return self.db.query(Profile).filter(Profile.user_id == user_id).first()

    def save(self, profile: Profile):
        self.db.commit()

    def save_progress(self, user_id, step=None, examination=None, subjects=None,
                       goal=None, target=None, commit=True):
        """Incrementally persist onboarding answers as the user moves through
        the wizard, so closing the app mid-onboarding doesn't lose progress
        (the account exists and stays not-yet-completed, but their answers
        so far are safe)."""
        p = self.get(user_id)
        if step is not None:
            p.onboarding_step = step
        if examination is not None:
            p.examination = examination
        if subjects is not None:
            p.subjects = subjects
        if goal is not None:
            p.study_goal = goal
        if target is not None:
            p.daily_target = target
        if commit:
            self.db.commit()
        return p

    def complete_onboarding(self, user_id: int, examination, subjects, goal, target,
                            commit=True):
        p = self.get(user_id)
        p.examination = examination
        p.subjects = subjects
        p.study_goal = goal
        p.daily_target = target
        p.onboarding_complete = True
        p.onboarding_step = 0
        if commit:
            self.db.commit()
        return p



class UserSubjectRepository:
    """The student's personal active-subject profile (distinct from the
    global Subject/Question catalogue)."""

    def __init__(self, session):
        self.db = session

    def get_names(self, user_id) -> list:
        rows = (self.db.query(UserSubject)
                .join(Subject, UserSubject.subject_id == Subject.id)
                .filter(UserSubject.user_id == user_id).all())
        return [r.subject.name for r in rows]

    def get_required_names(self, user_id) -> list:
        rows = (self.db.query(UserSubject)
                .join(Subject, UserSubject.subject_id == Subject.id)
                .filter(UserSubject.user_id == user_id, UserSubject.is_required == True)  # noqa: E712
                .all())
        return [r.subject.name for r in rows]

    def set_subjects(self, user_id, subject_names, required_names=None, commit=True):
        """Replace the user's active-subject set with subject_names,
        marking any name in required_names as is_required=True. Subject
        rows in the global catalogue are looked up (and created if a name
        doesn't exist yet) so this always stores a valid FK relationship."""
        required_names = set(required_names or [])
        self.db.query(UserSubject).filter(UserSubject.user_id == user_id).delete()

        for name in subject_names:
            subj = self.db.query(Subject).filter(Subject.name == name).first()
            if not subj:
                subj = Subject(name=name, category="Other")
                self.db.add(subj)
                self.db.flush()
            self.db.add(UserSubject(
                user_id=user_id, subject_id=subj.id,
                is_required=name in required_names,
            ))
        if commit:
            self.db.commit()


class QuestionRepository:
    def __init__(self, session):
        self.db = session

    def all_subjects(self):
        rows = (self.db.query(Question.subject)
                .filter(Question.is_active.isnot(False)).distinct().all())
        return sorted({r[0] for r in rows})

    def all_topics(self, subject=None):
        q = self.db.query(Question.topic).filter(Question.is_active.isnot(False)).distinct()
        if subject:
            q = q.filter(Question.subject == subject)
        rows = q.all()
        return sorted({r[0] for r in rows if r[0]})

    def count(self, examination=None, subject=None):
        q = self.db.query(Question).filter(Question.is_active.isnot(False))
        if examination and examination != "Mixed Practice":
            q = q.filter(Question.examination == examination)
        if subject and subject not in {"All Subjects", "Mixed", "Mixed Subjects"}:
            q = q.filter(Question.subject == subject)
        return q.count()

    def count_for_subjects(self, subjects):
        """Count unique bank rows available for a subject-constrained exam."""
        q = self.db.query(Question).filter(Question.is_active.isnot(False))
        if subjects:
            q = q.filter(Question.subject.in_(subjects))
        return q.count()

    def filtered(self, examination=None, subject=None, topic=None,
                 difficulty=None, limit=None, randomize=False):
        q = self.db.query(Question).filter(Question.is_active.isnot(False))
        if examination and examination != "Mixed Practice":
            q = q.filter(Question.examination == examination)
        # "Mixed" is the legacy value stored by older practice sessions when
        # the student selected all subjects. It means no subject filter, not
        # a literal question-bank subject.
        if subject and subject not in {"All Subjects", "Mixed", "Mixed Subjects"}:
            q = q.filter(Question.subject == subject)
        if topic and topic != "All Topics":
            q = q.filter(Question.topic == topic)
        if difficulty and difficulty != "All Levels":
            q = q.filter(Question.difficulty == difficulty)
        rows = q.all()
        if randomize:
            random.shuffle(rows)
        if limit:
            rows = rows[:limit]
        return rows

    def by_id(self, qid: int):
        return self.db.get(Question, qid)

    def by_ids(self, question_ids):
        """Return questions in the exact order supplied by the caller.

        SQL ``IN`` queries do not guarantee ordering, so the rows are mapped
        back to the saved ID sequence. Missing IDs are skipped gracefully,
        which lets a resumed session survive a question-bank cleanup.
        """
        ids = []
        for qid in question_ids or []:
            try:
                ids.append(int(qid))
            except (TypeError, ValueError):
                continue
        if not ids:
            return []
        rows = self.db.query(Question).filter(Question.id.in_(ids)).all()
        by_id = {row.id: row for row in rows}
        return [by_id[qid] for qid in ids if qid in by_id]

    def random_set(self, subjects, count):
        """Return at most ``count`` unique questions.

        Repeating a question may make a demo exam reach its nominal blueprint
        size, but it produces an invalid examination and double-counts a
        student's work. Callers can use the returned length as the effective
        question count when the bank is smaller than the requested blueprint.
        """
        q = self.db.query(Question).filter(Question.is_active.isnot(False))
        if subjects:
            q = q.filter(Question.subject.in_(subjects))
        rows = q.all()
        random.shuffle(rows)
        return rows[:count]


class SessionRepository:
    """Practice sessions + exam attempts + answers."""

    def __init__(self, session):
        self.db = session

    # ---- practice sessions -------------------------------------------------
    def start_practice_session(self, user_id, examination, subject, topic,
                                difficulty, feedback_mode) -> PracticeSession:
        s = PracticeSession(
            user_id=user_id, examination=examination, subject=subject,
            topic=topic, difficulty=difficulty, feedback_mode=feedback_mode,
            status="in_progress",
        )
        self.db.add(s)
        self.db.commit()
        self.db.refresh(s)
        return s

    def record_answer(self, session_id, question: Question, selected_option,
                       time_spent=0, marked=False, commit=True):
        is_correct = bool(selected_option) and selected_option == question.correct_answer
        ans = Answer(
            session_id=session_id, question_id=question.id,
            selected_option=selected_option, is_correct=is_correct,
            time_spent_seconds=time_spent, marked_for_review=marked,
        )
        self.db.add(ans)
        if commit:
            self.db.commit()
        return ans

    def complete_practice_session(self, session_id, total, correct, time_spent,
                                  commit=True):
        s = self.db.get(PracticeSession, session_id)
        s.total_questions = total
        s.correct_answers = correct
        s.time_spent_seconds = time_spent
        s.completed_at = datetime.utcnow()
        s.status = "completed"
        s.resume_state = None
        if commit:
            self.db.commit()
        return s

    def save_resume_state(self, session_id, state: dict):
        s = self.db.get(PracticeSession, session_id)
        if not s:
            return None
        s.resume_state = state
        s.status = "in_progress"
        self.db.commit()
        return s

    def get_resumable_session(self, user_id):
        return (self.db.query(PracticeSession)
                .filter(PracticeSession.user_id == user_id,
                        PracticeSession.status == "in_progress",
                        PracticeSession.resume_state.isnot(None))
                .order_by(PracticeSession.started_at.desc())
                .first())

    def discard_resume_state(self, session_id):
        s = self.db.get(PracticeSession, session_id)
        if s:
            s.resume_state = None
            s.status = "completed" if s.completed_at else "abandoned"
            self.db.commit()

    def sessions_for_user(self, user_id, limit=None):
        q = (self.db.query(PracticeSession)
             .filter(PracticeSession.user_id == user_id,
                     PracticeSession.status == "completed")
             .order_by(PracticeSession.completed_at.desc()))
        if limit:
            q = q.limit(limit)
        return q.all()

    # ---- exam attempts -------------------------------------------------
    def start_exam_attempt(self, user_id, examination, subjects, duration_minutes,
                            total_questions, scoring_rules=None, timing_rules=None,
                            commit=True) -> ExamAttempt:
        a = ExamAttempt(
            user_id=user_id, examination=examination, subjects=subjects,
            duration_minutes=duration_minutes, total_questions=total_questions,
            scoring_rules=scoring_rules or {}, timing_rules=timing_rules or {},
            status="in_progress",
        )
        self.db.add(a)
        if commit:
            self.db.commit()
            self.db.refresh(a)
        else:
            self.db.flush()
        return a

    def record_exam_answer(self, attempt_id, question: Question, selected_option,
                           marked=False, commit=True):
        is_correct = bool(selected_option) and selected_option == question.correct_answer
        ans = Answer(
            attempt_id=attempt_id, question_id=question.id,
            selected_option=selected_option, is_correct=is_correct,
            marked_for_review=marked,
        )
        self.db.add(ans)
        if commit:
            self.db.commit()
        return ans

    def save_exam_resume_state(self, attempt_id, state: dict, commit=True):
        attempt = self.db.get(ExamAttempt, attempt_id)
        if not attempt or attempt.status != "in_progress":
            return None
        attempt.resume_state = state
        if commit:
            self.db.commit()
        else:
            self.db.flush()
        return attempt

    def resumable_exam_for_user(self, user_id):
        return (self.db.query(ExamAttempt)
                .filter(ExamAttempt.user_id == user_id,
                        ExamAttempt.status == "in_progress",
                        ExamAttempt.resume_state.isnot(None))
                .order_by(ExamAttempt.started_at.desc())
                .first())

    def discard_exam_resume(self, attempt_id, commit=True):
        attempt = self.db.get(ExamAttempt, attempt_id)
        if attempt:
            if isinstance(attempt.resume_state, dict):
                attempt.time_used_seconds = max(
                    int(attempt.time_used_seconds or 0),
                    int(attempt.resume_state.get("elapsed_seconds", 0) or 0),
                )
            attempt.resume_state = None
            attempt.status = "abandoned"
            if commit:
                self.db.commit()
            else:
                self.db.flush()
        return attempt

    def complete_exam_attempt(self, attempt_id, correct, time_used_seconds, breakdown,
                              score=0.0, max_score=0.0, negative_marks=0.0,
                              scoring_rules=None, timed_out=False, commit=True):
        a = self.db.get(ExamAttempt, attempt_id)
        a.correct_answers = correct
        a.time_used_seconds = time_used_seconds
        a.subject_breakdown = breakdown
        a.score = score
        a.max_score = max_score
        a.negative_marks = negative_marks
        if scoring_rules is not None:
            a.scoring_rules = scoring_rules
        a.timed_out = bool(timed_out)
        a.completed_at = datetime.utcnow()
        a.status = "completed"
        a.resume_state = None
        if commit:
            self.db.commit()
        return a

    def mark_attempt_incomplete(self, attempt_id, correct, time_used_seconds, breakdown,
                                score=0.0, max_score=0.0, negative_marks=0.0,
                                scoring_rules=None, commit=True):
        """Distinct from complete_exam_attempt: the student quit before
        finishing, so this is recorded as an incomplete attempt (not a
        finished result) — completed_at stays unset."""
        a = self.db.get(ExamAttempt, attempt_id)
        a.correct_answers = correct
        a.time_used_seconds = time_used_seconds
        a.subject_breakdown = breakdown
        a.score = score
        a.max_score = max_score
        a.negative_marks = negative_marks
        if scoring_rules is not None:
            a.scoring_rules = scoring_rules
        a.status = "incomplete"
        a.resume_state = None
        if commit:
            self.db.commit()
        else:
            self.db.flush()
        return a

    def attempts_for_user(self, user_id, limit=None):
        q = (self.db.query(ExamAttempt)
             .filter(ExamAttempt.user_id == user_id, ExamAttempt.status == "completed")
             .order_by(ExamAttempt.completed_at.desc()))
        if limit:
            q = q.limit(limit)
        return q.all()

    def attempt_by_id(self, attempt_id):
        return self.db.get(ExamAttempt, attempt_id)

    def session_by_id(self, session_id):
        return self.db.get(PracticeSession, session_id)

    def answers_for_session(self, session_id):
        return self.db.query(Answer).filter(Answer.session_id == session_id).all()

    def answers_for_attempt(self, attempt_id):
        return self.db.query(Answer).filter(Answer.attempt_id == attempt_id).all()


class BookmarkRepository:
    def __init__(self, session):
        self.db = session

    def toggle(self, user_id, question_id, commit=True):
        existing = (self.db.query(Bookmark)
                    .filter(Bookmark.user_id == user_id, Bookmark.question_id == question_id)
                    .first())
        from app.services.sync_service import queue_bookmark
        if existing:
            # Build the delete event before removing the row so its question
            # reference and stable local key are still available.
            queue_bookmark(self.db, existing, "delete")
            self.db.delete(existing)
            if commit:
                self.db.commit()
            return False
        bookmark = Bookmark(user_id=user_id, question_id=question_id)
        self.db.add(bookmark)
        self.db.flush()
        queue_bookmark(self.db, bookmark, "upsert")
        if commit:
            self.db.commit()
        return True

    def is_bookmarked(self, user_id, question_id):
        return (self.db.query(Bookmark)
                .filter(Bookmark.user_id == user_id, Bookmark.question_id == question_id)
                .first() is not None)

    def for_user(self, user_id):
        return (self.db.query(Bookmark)
                .filter(Bookmark.user_id == user_id)
                .order_by(Bookmark.created_at.desc()).all())

    def remove(self, bookmark_id):
        b = self.db.get(Bookmark, bookmark_id)
        if b:
            from app.services.sync_service import queue_bookmark
            queue_bookmark(self.db, b, "delete")
            self.db.delete(b)
            self.db.commit()


class StudyPlanRepository:
    def __init__(self, session):
        self.db = session

    def get_plan(self, user_id):
        return self.db.query(StudyPlan).filter(StudyPlan.user_id == user_id).first()

    def get_or_create_plan(self, user_id):
        plan = self.get_plan(user_id)
        if not plan:
            plan = StudyPlan(user_id=user_id, name="My Study Plan")
            self.db.add(plan)
            self.db.commit()
            self.db.refresh(plan)
        return plan

    def set_date_range(self, user_id, start_date, end_date):
        plan = self.get_or_create_plan(user_id)
        plan.start_date = start_date
        plan.end_date = end_date
        plan.updated_at = datetime.utcnow()
        self.db.commit()
        return plan

    def entries_for_user(self, user_id, start_date=None, end_date=None):
        q = self.db.query(StudyPlanEntry).filter(StudyPlanEntry.user_id == user_id)
        if start_date:
            q = q.filter(StudyPlanEntry.study_date >= start_date)
        if end_date:
            q = q.filter(StudyPlanEntry.study_date <= end_date)
        return q.order_by(StudyPlanEntry.study_date.asc()).all()

    def entry_for_date(self, user_id, study_date):
        return (self.db.query(StudyPlanEntry)
                .filter(StudyPlanEntry.user_id == user_id, StudyPlanEntry.study_date == study_date)
                .first())

    def entry_by_id(self, entry_id):
        return self.db.get(StudyPlanEntry, entry_id)

    def upsert_entry(self, user_id, plan_id, study_date, subject_id=None, is_review=False,
                      target_questions=20):
        entry = self.entry_for_date(user_id, study_date)
        if not entry:
            entry = StudyPlanEntry(user_id=user_id, study_plan_id=plan_id, study_date=study_date)
            self.db.add(entry)
        entry.subject_id = subject_id
        entry.is_review = is_review
        entry.target_questions = target_questions
        self.db.commit()
        self.db.refresh(entry)
        return entry

    def record_progress(self, entry_id, questions_answered, commit=True):
        entry = self.entry_by_id(entry_id)
        if not entry:
            return None
        entry.completed_questions = min(
            entry.target_questions, entry.completed_questions + questions_answered)
        if entry.completed_questions >= entry.target_questions and entry.target_questions > 0:
            entry.completed_at = datetime.utcnow()
        if commit:
            self.db.commit()
        return entry

    def set_status(self, entry_id, status):
        entry = self.entry_by_id(entry_id)
        if entry:
            entry.status = status
            self.db.commit()
        return entry


class AchievementRepository:
    def __init__(self, session):
        self.db = session

    def for_user(self, user_id):
        return self.db.query(Achievement).filter(Achievement.user_id == user_id).all()

    def unlock(self, user_id, key):
        a = (self.db.query(Achievement)
             .filter(Achievement.user_id == user_id, Achievement.key == key).first())
        if a and not a.unlocked:
            a.unlocked = True
            a.unlocked_at = datetime.utcnow()
            self.db.commit()
            return a
        return None


class SettingsRepository:
    def __init__(self, session):
        self.db = session

    def get(self, user_id) -> Setting:
        return self.db.query(Setting).filter(Setting.user_id == user_id).first()

    def save(self):
        self.db.commit()


class NotificationRepository:
    def __init__(self, session):
        self.db = session

    def for_user(self, user_id, limit=30):
        return (self.db.query(Notification)
                .filter(Notification.user_id == user_id)
                .order_by(Notification.created_at.desc()).limit(limit).all())

    def unread_count(self, user_id):
        return (self.db.query(Notification)
                .filter(Notification.user_id == user_id, Notification.is_read == False)  # noqa: E712
                .count())

    def add(self, user_id, title, message, icon="bell"):
        n = Notification(user_id=user_id, title=title, message=message, icon=icon)
        self.db.add(n)
        self.db.commit()
        return n

    def mark_all_read(self, user_id):
        for n in self.for_user(user_id, limit=1000):
            n.is_read = True
        self.db.commit()
