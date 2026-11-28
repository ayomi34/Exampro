from app.database.db import get_session
from app.repositories.repo import SettingsRepository, ProfileRepository
from app.database.db import engine
from app.models.models import (
    PracticeSession, ExamAttempt, Answer, Bookmark
)


def get_settings(user_id):
    db = get_session()
    return SettingsRepository(db).get(user_id)


def update_setting(user_id, field, value):
    db = get_session()
    s = SettingsRepository(db).get(user_id)
    setattr(s, field, value)
    db.commit()
    return s


def reset_progress(user_id):
    """Wipe practice/exam history but keep the account & question bank."""
    db = get_session()
    db.query(Answer).filter(
        Answer.session_id.in_(
            db.query(PracticeSession.id).filter(PracticeSession.user_id == user_id)
        )
    ).delete(synchronize_session=False)
    db.query(Answer).filter(
        Answer.attempt_id.in_(
            db.query(ExamAttempt.id).filter(ExamAttempt.user_id == user_id)
        )
    ).delete(synchronize_session=False)
    db.query(PracticeSession).filter(PracticeSession.user_id == user_id).delete()
    db.query(ExamAttempt).filter(ExamAttempt.user_id == user_id).delete()
    db.query(Bookmark).filter(Bookmark.user_id == user_id).delete()

    profile = ProfileRepository(db).get(user_id)
    profile.total_questions = 0
    profile.total_correct = 0
    profile.streak_days = 0
    profile.last_practice_date = None
    profile.weekly_progress_questions = 0
    db.commit()


def clear_question_history(user_id):
    db = get_session()
    db.query(Answer).filter(
        Answer.session_id.in_(
            db.query(PracticeSession.id).filter(PracticeSession.user_id == user_id)
        )
    ).delete(synchronize_session=False)
    db.query(PracticeSession).filter(PracticeSession.user_id == user_id).delete()
    db.commit()


def export_data(user_id, filepath):
    """Export the user's history/profile/settings to a JSON file."""
    import json
    from app.services.stats_service import history_rows, performance_summary
    from app.services.onboarding_service import get_profile

    profile = get_profile(user_id)
    data = {
        "profile": {
            "examination": profile.examination,
            "subjects": profile.subjects,
            "study_goal": profile.study_goal,
            "daily_target": profile.daily_target,
            "streak_days": profile.streak_days,
            "total_questions": profile.total_questions,
            "total_correct": profile.total_correct,
        },
        "performance": performance_summary(user_id),
        "history": [
            {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in row.items()}
            for row in history_rows(user_id)
        ],
    }
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)
    return filepath
