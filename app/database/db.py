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
        profile_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(profiles)")}
        if "onboarding_step" not in profile_cols:
            conn.exec_driver_sql(
                "ALTER TABLE profiles ADD COLUMN onboarding_step INTEGER DEFAULT 0")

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
        conn.commit()


def get_session():
    """Return a new scoped session."""
    return SessionLocal()
