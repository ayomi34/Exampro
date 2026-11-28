"""Achievement definitions and unlock evaluation."""
from app.database.db import get_session
from app.repositories.repo import AchievementRepository, ProfileRepository, SessionRepository
from app.models.models import Achievement

DEFINITIONS = [
    {"key": "streak_7", "title": "7-Day Streak", "description": "Practice for 7 days in a row.", "icon": "flame"},
    {"key": "first_mock", "title": "First Mock Exam", "description": "Complete your first mock examination.", "icon": "trophy"},
    {"key": "questions_100", "title": "100 Questions", "description": "Answer 100 practice questions.", "icon": "target"},
    {"key": "score_90", "title": "90% Score", "description": "Score 90% or higher in a session or exam.", "icon": "star"},
    {"key": "questions_500", "title": "500 Questions", "description": "Answer 500 practice questions.", "icon": "book-open"},
    {"key": "perfect_score", "title": "Perfect Score", "description": "Score 100% in a practice session.", "icon": "medal"},
]


def ensure_achievement_rows(user_id):
    db = get_session()
    repo = AchievementRepository(db)
    existing = {a.key for a in repo.for_user(user_id)}
    for d in DEFINITIONS:
        if d["key"] not in existing:
            db.add(Achievement(user_id=user_id, **d, unlocked=False))
    db.commit()


def evaluate_achievements(user_id):
    """Check the user's stats and unlock any newly-earned achievements.
    Returns list of newly unlocked Achievement rows."""
    db = get_session()
    ensure_achievement_rows(user_id)
    profile_repo = ProfileRepository(db)
    session_repo = SessionRepository(db)
    achievement_repo = AchievementRepository(db)

    profile = profile_repo.get(user_id)
    attempts = session_repo.attempts_for_user(user_id)
    sessions = session_repo.sessions_for_user(user_id)

    newly_unlocked = []

    def try_unlock(key, condition):
        if condition:
            a = achievement_repo.unlock(user_id, key)
            if a:
                newly_unlocked.append(a)

    try_unlock("streak_7", profile.streak_days >= 7)
    try_unlock("first_mock", len(attempts) >= 1)
    try_unlock("questions_100", profile.total_questions >= 100)
    try_unlock("questions_500", profile.total_questions >= 500)

    best_pct = 0
    perfect = False
    for s in sessions:
        if s.total_questions:
            pct = (s.correct_answers / s.total_questions) * 100
            best_pct = max(best_pct, pct)
            if pct >= 100:
                perfect = True
    for a in attempts:
        if a.total_questions:
            pct = (a.correct_answers / a.total_questions) * 100
            best_pct = max(best_pct, pct)

    try_unlock("score_90", best_pct >= 90)
    try_unlock("perfect_score", perfect)

    return newly_unlocked
