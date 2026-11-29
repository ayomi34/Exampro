"""SQLAlchemy ORM models for ExamPro.

The desktop database deliberately keeps the local identifiers that the app
has always used.  Cloud identity and synchronization metadata are additive
so an existing installation can upgrade without rewriting local history.
"""
from datetime import datetime
import uuid

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, JSON,
    Index,
)
from sqlalchemy.orm import declarative_base, relationship


def _uuid_string():
    return str(uuid.uuid4())

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    # Supabase Auth owns the cloud identity.  Only its public UUID is stored
    # locally; the bcrypt password_hash is never part of a sync payload.
    cloud_user_id = Column(String(64), unique=True, nullable=True, index=True)
    cloud_auth_linked_at = Column(DateTime, nullable=True)
    cloud_status = Column(String(20), nullable=True)
    cloud_role = Column(String(20), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    profile = relationship("Profile", back_populates="user", uselist=False,
                            cascade="all, delete-orphan")
    sessions = relationship("PracticeSession", back_populates="user",
                             cascade="all, delete-orphan")
    attempts = relationship("ExamAttempt", back_populates="user",
                             cascade="all, delete-orphan")
    bookmarks = relationship("Bookmark", back_populates="user",
                              cascade="all, delete-orphan")
    study_plans = relationship("StudyPlan", back_populates="user",
                                cascade="all, delete-orphan")
    achievements = relationship("Achievement", back_populates="user",
                                 cascade="all, delete-orphan")
    settings = relationship("Setting", back_populates="user", uselist=False,
                             cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user",
                                  cascade="all, delete-orphan")


class Profile(Base):
    __tablename__ = "profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)

    onboarding_complete = Column(Boolean, default=False)
    onboarding_step = Column(Integer, default=0)    # last step reached, for resuming after app close
    examination = Column(String(40), default="UTME")
    subjects = Column(JSON, default=list)          # list[str] — denormalized cache of UserSubject rows
    study_goal = Column(String(120), default="Improve my score")
    daily_target = Column(Integer, default=20)

    avatar_seed = Column(String(20), default="A")
    streak_days = Column(Integer, default=0)
    last_practice_date = Column(String(20), nullable=True)  # ISO date
    total_questions = Column(Integer, default=0)
    total_correct = Column(Integer, default=0)
    weekly_goal_questions = Column(Integer, default=140)
    weekly_progress_questions = Column(Integer, default=0)

    user = relationship("User", back_populates="profile")


class Exam(Base):
    __tablename__ = "exams"
    id = Column(Integer, primary_key=True)
    code = Column(String(20), unique=True)         # WAEC / NECO / UTME
    name = Column(String(120))
    description = Column(String(255))
    # These fields mirror the admin-managed mock_exams row when one has
    # been downloaded.  A null/zero value means the built-in local blueprint
    # remains the fallback, so old databases continue to work unchanged.
    remote_id = Column(String(64), unique=True, nullable=True, index=True)
    duration_minutes = Column(Integer, nullable=True)
    question_count = Column(Integer, nullable=True)
    negative_marking = Column(Boolean, nullable=True)
    negative_mark_ratio = Column(Float, nullable=True)
    is_active = Column(Boolean, default=True)
    remote_updated_at = Column(DateTime, nullable=True)


class Subject(Base):
    __tablename__ = "subjects"
    id = Column(Integer, primary_key=True)
    name = Column(String(80), unique=True)
    category = Column(String(40))


class UserSubject(Base):
    """The student's personal active-subject profile — distinct from the
    global Subject/Question catalogue. Populated during onboarding and
    used everywhere the app personalizes to 'this student's subjects'
    (dashboard, practice filters, mock exams, study plan, etc.)."""
    __tablename__ = "user_subjects"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    subject_id = Column(Integer, ForeignKey("subjects.id"))
    is_required = Column(Boolean, default=False)   # e.g. English/Mathematics
    selected_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")
    subject = relationship("Subject")


class Topic(Base):
    __tablename__ = "topics"
    id = Column(Integer, primary_key=True)
    subject_id = Column(Integer, ForeignKey("subjects.id"))
    name = Column(String(120))
    subject = relationship("Subject")


class Question(Base):
    __tablename__ = "questions"
    id = Column(Integer, primary_key=True)
    examination = Column(String(20))
    subject = Column(String(80))
    topic = Column(String(120))
    question_text = Column(Text)
    option_a = Column(Text)
    option_b = Column(Text)
    option_c = Column(Text)
    option_d = Column(Text)
    correct_answer = Column(String(1))              # A/B/C/D
    explanation = Column(Text)
    difficulty = Column(String(10), default="Medium")
    year = Column(Integer, default=2024)
    image_path = Column(String(255), nullable=True)
    marks = Column(Integer, default=1)
    # A downloaded question keeps the Supabase UUID separately from the
    # local integer primary key so local resumes and answer history remain
    # valid even when the cloud catalogue changes.
    remote_id = Column(String(64), unique=True, nullable=True, index=True)
    remote_updated_at = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)


class Answer(Base):
    """A single recorded answer (belongs to a practice session or exam attempt)."""
    __tablename__ = "answers"
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("practice_sessions.id"), nullable=True)
    attempt_id = Column(Integer, ForeignKey("exam_attempts.id"), nullable=True)
    question_id = Column(Integer, ForeignKey("questions.id"))
    selected_option = Column(String(1), nullable=True)
    is_correct = Column(Boolean, default=False)
    marked_for_review = Column(Boolean, default=False)
    time_spent_seconds = Column(Integer, default=0)

    question = relationship("Question")


class PracticeSession(Base):
    __tablename__ = "practice_sessions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    examination = Column(String(20))
    subject = Column(String(80))
    topic = Column(String(120), nullable=True)
    difficulty = Column(String(10), nullable=True)
    feedback_mode = Column(String(20), default="instant")   # instant | end
    total_questions = Column(Integer, default=0)
    correct_answers = Column(Integer, default=0)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    time_spent_seconds = Column(Integer, default=0)
    status = Column(String(20), default="completed")
    resume_state = Column(JSON, nullable=True)   # {current_index, answers, seconds_elapsed}

    user = relationship("User", back_populates="sessions")
    answers = relationship("Answer", backref="session")


class ExamAttempt(Base):
    __tablename__ = "exam_attempts"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    examination = Column(String(20))
    subjects = Column(JSON, default=list)
    total_questions = Column(Integer, default=0)
    correct_answers = Column(Integer, default=0)
    duration_minutes = Column(Integer, default=0)
    time_used_seconds = Column(Integer, default=0)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    status = Column(String(20), default="completed")
    subject_breakdown = Column(JSON, default=dict)   # per-subject correct/score totals
    resume_state = Column(JSON, nullable=True)   # {index, answers, marked, elapsed_seconds, remaining_seconds, question_ids}
    score = Column(Float, default=0.0)
    max_score = Column(Float, default=0.0)
    negative_marks = Column(Float, default=0.0)
    scoring_rules = Column(JSON, default=dict)
    timing_rules = Column(JSON, default=dict)
    timed_out = Column(Boolean, default=False)

    user = relationship("User", back_populates="attempts")
    answers = relationship("Answer", backref="attempt")


class Bookmark(Base):
    __tablename__ = "bookmarks"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    question_id = Column(Integer, ForeignKey("questions.id"))
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="bookmarks")
    question = relationship("Question")


class StudyPlan(Base):
    """A student's dated study schedule (start_date..end_date). The old
    day_of_week/activity columns are kept only so an existing SQLite file
    never loses columns during migration — new code reads/writes via
    StudyPlanEntry instead."""
    __tablename__ = "study_plans"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    day_of_week = Column(String(12), nullable=True)     # legacy, unused
    activity = Column(String(120), nullable=True)        # legacy, unused
    name = Column(String(120), default="My Study Plan")
    start_date = Column(String(10), nullable=True)   # ISO date, e.g. 2026-09-09
    end_date = Column(String(10), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="study_plans")
    entries = relationship("StudyPlanEntry", backref="plan", cascade="all, delete-orphan")


class StudyPlanEntry(Base):
    """One dated day within a StudyPlan — the actionable unit that drives
    'Start Practice' and daily progress tracking."""
    __tablename__ = "study_plan_entries"
    id = Column(Integer, primary_key=True)
    study_plan_id = Column(Integer, ForeignKey("study_plans.id"))
    user_id = Column(Integer, ForeignKey("users.id"))
    study_date = Column(String(10))              # ISO date
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=True)
    is_review = Column(Boolean, default=False)    # a "Review" day has no subject/target
    target_questions = Column(Integer, default=20)
    completed_questions = Column(Integer, default=0)
    status = Column(String(20), default="upcoming")   # upcoming|today|in_progress|completed|missed
    completed_at = Column(DateTime, nullable=True)

    subject = relationship("Subject")


class Achievement(Base):
    __tablename__ = "achievements"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    key = Column(String(40))
    title = Column(String(120))
    description = Column(String(200))
    icon = Column(String(40))
    unlocked = Column(Boolean, default=False)
    unlocked_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="achievements")


class Setting(Base):
    __tablename__ = "settings"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)

    theme_mode = Column(String(10), default="light")     # light | dark | system
    instant_feedback = Column(Boolean, default=True)
    sound_effects = Column(Boolean, default=True)
    auto_next_question = Column(Boolean, default=False)
    show_explanations = Column(Boolean, default=True)
    daily_reminder = Column(Boolean, default=True)
    streak_reminder = Column(Boolean, default=True)
    exam_reminder = Column(Boolean, default=True)
    remember_me = Column(Boolean, default=False)

    user = relationship("User", back_populates="settings")


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    # Remote notifications are additive so seeded/local notifications keep
    # working and can never be confused with a cloud message.
    remote_id = Column(String(64), unique=True, nullable=True, index=True)
    title = Column(String(160))
    message = Column(Text)
    icon = Column(String(30), default="bell")
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    remote_updated_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="notifications")


class SyncState(Base):
    """Per-user cursors and diagnostics for background synchronization.

    Content cursors are harmless to reset: a full pull simply upserts the
    same rows again.  They are kept in SQLite so an app restart does not
    require downloading the entire catalogue on every launch.
    """
    __tablename__ = "sync_state"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    questions_cursor = Column(String(80), nullable=True)
    mock_exams_cursor = Column(String(80), nullable=True)
    notifications_cursor = Column(String(80), nullable=True)
    last_success_at = Column(DateTime, nullable=True)
    last_error = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class SyncOutbox(Base):
    """Transactional local queue for every cloud-bound student change.

    Rows are intentionally retained after success.  The event UUID is the
    idempotency key sent to the cloud (or represented by the entity's stable
    client key), while the status/attempt columns make failures observable
    and retryable after a process or network interruption.
    """
    __tablename__ = "sync_outbox"
    __table_args__ = (
        Index("sync_outbox_pending_idx", "user_id", "status", "available_at"),
        Index("sync_outbox_entity_idx", "entity_type", "entity_id"),
    )

    id = Column(Integer, primary_key=True)
    event_id = Column(String(36), unique=True, nullable=False, default=_uuid_string)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    entity_type = Column(String(40), nullable=False)
    entity_id = Column(String(128), nullable=False)
    operation = Column(String(20), nullable=False)
    payload = Column(JSON, nullable=False, default=dict)
    status = Column(String(20), nullable=False, default="pending")
    retry_count = Column(Integer, nullable=False, default=0)
    last_error = Column(Text, nullable=True)
    available_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    processed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
