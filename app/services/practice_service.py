"""Practice-mode business logic: question retrieval, scoring, streaks."""
from datetime import datetime, date, timedelta

from app.database.db import get_session
from app.repositories.repo import (
    QuestionRepository, SessionRepository, ProfileRepository,
)
from app.services.achievement_service import evaluate_achievements
from app.services.notification_service import notify


def get_subjects(user_id=None):
    """Returns the subject list to offer in practice filters. When a
    user_id is given, this is restricted to the student's own active
    subjects (from onboarding) rather than the entire global question
    bank's subject list — practice should prioritize what they actually
    study."""
    db = get_session()
    all_subjects = QuestionRepository(db).all_subjects()
    if user_id is None:
        return all_subjects
    from app.services.onboarding_service import get_active_subjects
    active = get_active_subjects(user_id)
    # keep only the student's subjects that actually have question-bank
    # coverage, in their onboarding order
    return [s for s in active if s in all_subjects] or all_subjects


def get_topics(subject=None):
    db = get_session()
    return QuestionRepository(db).all_topics(subject)


def question_bank_size(examination=None, subject=None):
    db = get_session()
    return QuestionRepository(db).count(examination, subject)


def build_practice_set(examination, subject, topic, difficulty, count=10, randomize=False):
    db = get_session()
    repo = QuestionRepository(db)
    rows = repo.filtered(examination, subject, topic, difficulty, limit=None, randomize=randomize)
    if not rows:
        return []
    if count and len(rows) > count:
        rows = rows[:count]
    return rows


def start_session(user_id, examination, subject, topic, difficulty, feedback_mode):
    db = get_session()
    return SessionRepository(db).start_practice_session(
        user_id, examination, subject, topic, difficulty, feedback_mode)


def record_answer(session_id, question, selected_option, time_spent=0, marked=False):
    db = get_session()
    return SessionRepository(db).record_answer(session_id, question, selected_option, time_spent, marked)


def _update_streak(profile):
    today = date.today()
    last = None
    if profile.last_practice_date:
        try:
            last = date.fromisoformat(profile.last_practice_date)
        except ValueError:
            last = None
    if last == today:
        pass  # already counted today
    elif last == today - timedelta(days=1):
        profile.streak_days += 1
    else:
        profile.streak_days = 1
    profile.last_practice_date = today.isoformat()


def complete_session(session_id, total, correct, time_spent, user_id):
    db = get_session()
    repo = SessionRepository(db)
    session = repo.complete_practice_session(session_id, total, correct, time_spent)

    profile_repo = ProfileRepository(db)
    profile = profile_repo.get(user_id)
    profile.total_questions += total
    profile.total_correct += correct
    profile.weekly_progress_questions = min(
        profile.weekly_progress_questions + total, 999999)
    _update_streak(profile)
    db.commit()

    unlocked = evaluate_achievements(user_id)
    for a in unlocked:
        notify(user_id, f"Achievement unlocked: {a.title}", a.description, icon="award")

    if total and correct / total >= 0.7:
        notify(user_id, "Great practice session!",
               f"You scored {round(correct/total*100)}% on {session.subject}.", icon="trending-up")

    return session


def save_quit_state(session_id, current_index, answers: dict, seconds_elapsed):
    """Called when the student confirms 'Quit Practice' — persists exactly
    enough to resume: which question they were on, everything answered so
    far, and elapsed time. The session stays 'in_progress' (not counted as
    completed or abandoned) until they either resume and finish it, or
    start a fresh one."""
    db = get_session()
    state = {
        "current_index": current_index,
        "answers": {str(k): v for k, v in (answers or {}).items()},
        "seconds_elapsed": seconds_elapsed,
    }
    return SessionRepository(db).save_resume_state(session_id, state)


def get_resumable_session(user_id):
    db = get_session()
    return SessionRepository(db).get_resumable_session(user_id)


def resume_session_data(user_id, session_id):
    """Reconstructs everything a quit-and-resumed session needs: the
    original question set (same filters as when it was started), and the
    saved progress to restore into the UI."""
    db = get_session()
    repo = SessionRepository(db)
    session = repo.session_by_id(session_id)
    if not session or session.user_id != user_id or not session.resume_state:
        return None

    qrepo = QuestionRepository(db)
    questions = qrepo.filtered(session.examination, session.subject, session.topic,
                                session.difficulty, limit=None, randomize=False)
    # The original set size is implied by the saved answers/current_index;
    # if the bank changed size since, clip to what's available rather than
    # risk an index error.
    state = session.resume_state
    return {
        "session": session,
        "questions": questions,
        "current_index": min(state.get("current_index", 0), max(0, len(questions) - 1)),
        "answers": {int(k): v for k, v in state.get("answers", {}).items()},
        "seconds_elapsed": state.get("seconds_elapsed", 0),
    }


def discard_resume_state(session_id):
    db = get_session()
    SessionRepository(db).discard_resume_state(session_id)
