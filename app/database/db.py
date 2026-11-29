"""Database engine and session management."""
import logging

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session

from app.config import DB_URL, LOG_PATH
from app.models.models import Base

logging.basicConfig(
    filename=LOG_PATH,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("exampro")

engine = create_engine(DB_URL, echo=False, connect_args={"check_same_thread": False})
SessionFactory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
SessionLocal = scoped_session(SessionFactory)


def init_db():
    """Create all tables if they do not already exist, then apply any
    lightweight schema migrations needed for existing databases.

    SQLAlchemy's create_all() only creates missing TABLES — it never adds
    missing COLUMNS to a table that already exists. Since this app ships
    without a full migration framework, new columns added to existing
    models (e.g. Profile.onboarding_step) need an explicit, additive
    ALTER TABLE here so upgrading never wipes or resets an existing
    user's data.
    """
    Base.metadata.create_all(engine)
    _migrate_schema()


def _migrate_schema():
    """Additive-only migrations: add missing columns with safe defaults.
    Never drops or renames anything, so existing rows (accounts, history,
    scores, bookmarks, achievements, streaks) are always preserved."""
    with engine.connect() as conn:
        user_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(users)")}
        for column, ddl in {
            "cloud_user_id": "ALTER TABLE users ADD COLUMN cloud_user_id VARCHAR(64)",
            "cloud_auth_linked_at": "ALTER TABLE users ADD COLUMN cloud_auth_linked_at DATETIME",
            "cloud_status": "ALTER TABLE users ADD COLUMN cloud_status VARCHAR(20)",
            "cloud_role": "ALTER TABLE users ADD COLUMN cloud_role VARCHAR(20)",
        }.items():
            if column not in user_cols:
                conn.exec_driver_sql(ddl)

        exam_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(exams)")}
        exam_migrations = {
            "remote_id": "ALTER TABLE exams ADD COLUMN remote_id VARCHAR(64)",
            "duration_minutes": "ALTER TABLE exams ADD COLUMN duration_minutes INTEGER",
            "question_count": "ALTER TABLE exams ADD COLUMN question_count INTEGER",
            "negative_marking": "ALTER TABLE exams ADD COLUMN negative_marking BOOLEAN",
            "negative_mark_ratio": "ALTER TABLE exams ADD COLUMN negative_mark_ratio FLOAT",
            "is_active": "ALTER TABLE exams ADD COLUMN is_active BOOLEAN DEFAULT 1",
            "remote_updated_at": "ALTER TABLE exams ADD COLUMN remote_updated_at DATETIME",
        }
        for column, ddl in exam_migrations.items():
            if column not in exam_cols:
                conn.exec_driver_sql(ddl)

        profile_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(profiles)")}
        if "onboarding_step" not in profile_cols:
            conn.exec_driver_sql(
                "ALTER TABLE profiles ADD COLUMN onboarding_step INTEGER DEFAULT 0")

        question_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(questions)")}
        question_migrations = {
            "remote_id": "ALTER TABLE questions ADD COLUMN remote_id VARCHAR(64)",
            "remote_updated_at": "ALTER TABLE questions ADD COLUMN remote_updated_at DATETIME",
            "is_active": "ALTER TABLE questions ADD COLUMN is_active BOOLEAN DEFAULT 1",
        }
        for column, ddl in question_migrations.items():
            if column not in question_cols:
                conn.exec_driver_sql(ddl)

        plan_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(study_plans)")}
        for col, ddl in [
            ("name", "ALTER TABLE study_plans ADD COLUMN name VARCHAR(120) DEFAULT 'My Study Plan'"),
            ("start_date", "ALTER TABLE study_plans ADD COLUMN start_date VARCHAR(10)"),
            ("end_date", "ALTER TABLE study_plans ADD COLUMN end_date VARCHAR(10)"),
            ("created_at", "ALTER TABLE study_plans ADD COLUMN created_at DATETIME"),
            ("updated_at", "ALTER TABLE study_plans ADD COLUMN updated_at DATETIME"),
        ]:
            if col not in plan_cols:
                conn.exec_driver_sql(ddl)

        session_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(practice_sessions)")}
        if "resume_state" not in session_cols:
            conn.exec_driver_sql("ALTER TABLE practice_sessions ADD COLUMN resume_state TEXT")

        notification_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(notifications)")}
        notification_migrations = {
            "remote_id": "ALTER TABLE notifications ADD COLUMN remote_id VARCHAR(64)",
            "remote_updated_at": "ALTER TABLE notifications ADD COLUMN remote_updated_at DATETIME",
        }
        for column, ddl in notification_migrations.items():
            if column not in notification_cols:
                conn.exec_driver_sql(ddl)

        sync_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(sync_state)")}
        if "notifications_cursor" not in sync_cols:
            conn.exec_driver_sql(
                "ALTER TABLE sync_state ADD COLUMN notifications_cursor VARCHAR(80)")

        attempt_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(exam_attempts)")}
        attempt_migrations = {
            "resume_state": "ALTER TABLE exam_attempts ADD COLUMN resume_state TEXT",
            "score": "ALTER TABLE exam_attempts ADD COLUMN score FLOAT DEFAULT 0.0",
            "max_score": "ALTER TABLE exam_attempts ADD COLUMN max_score FLOAT DEFAULT 0.0",
            "negative_marks": "ALTER TABLE exam_attempts ADD COLUMN negative_marks FLOAT DEFAULT 0.0",
            "scoring_rules": "ALTER TABLE exam_attempts ADD COLUMN scoring_rules TEXT",
            "timing_rules": "ALTER TABLE exam_attempts ADD COLUMN timing_rules TEXT",
            "timed_out": "ALTER TABLE exam_attempts ADD COLUMN timed_out BOOLEAN DEFAULT 0",
        }
        for column, ddl in attempt_migrations.items():
            if column not in attempt_cols:
                conn.exec_driver_sql(ddl)

        # SQLAlchemy creates these indexes for new installations; explicit
        # additive statements also upgrade an existing SQLite file.
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS users_cloud_user_id_idx "
            "ON users(cloud_user_id) WHERE cloud_user_id IS NOT NULL")
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS questions_remote_id_idx "
            "ON questions(remote_id) WHERE remote_id IS NOT NULL")
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS exams_remote_id_idx "
            "ON exams(remote_id) WHERE remote_id IS NOT NULL")
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS notifications_remote_id_idx "
            "ON notifications(remote_id) WHERE remote_id IS NOT NULL")
        conn.commit()


def get_session():
    """Return a new scoped session."""
    return SessionLocal()
