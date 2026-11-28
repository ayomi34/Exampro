"""Practice-mode business logic: question retrieval, scoring, streaks."""
from datetime import date, timedelta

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


def complete_session(session_id, total, correct, time_spent, user_id,
                     answers_map=None, questions=None, marked_questions=None):
    """Complete a practice session and enqueue its cloud snapshot atomically.

    ``questions``/``answers_map`` are optional for compatibility with older
    callers that already persisted answer rows one by one.  The active Qt
    screen supplies them so the answer rows, aggregate counters, and outbox
    event share one SQLite transaction.
    """
    db = get_session()
    repo = SessionRepository(db)
    if questions is not None:
        existing = {answer.question_id for answer in repo.answers_for_session(session_id)}
        answers_map = answers_map or {}
        marked_questions = {int(qid) for qid in (marked_questions or [])}
        for question in questions:
            if question.id not in existing:
                repo.record_answer(
                    session_id, question, answers_map.get(question.id),
                    marked=question.id in marked_questions, commit=False)
    session = repo.complete_practice_session(
        session_id, total, correct, time_spent, commit=False)

    profile_repo = ProfileRepository(db)
    profile = profile_repo.get(user_id)
    if profile:
        profile.total_questions += total
        profile.total_correct += correct
        profile.weekly_progress_questions = min(
            profile.weekly_progress_questions + total, 999999)
        _update_streak(profile)

    from app.services.sync_service import queue_practice_session, queue_profile_progress
    db.flush()
    queue_practice_session(db, session)
    queue_profile_progress(db, user_id)
    db.commit()

    unlocked = evaluate_achievements(user_id)
    for a in unlocked:
        notify(user_id, f"Achievement unlocked: {a.title}", a.description, icon="award")

    if total and correct / total >= 0.7:
        notify(user_id, "Great practice session!",
               f"You scored {round(correct/total*100)}% on {session.subject}.", icon="trending-up")

    return session


def save_quit_state(session_id, current_index, answers: dict, seconds_elapsed,
                    question_ids=None):
    """Persist everything needed to resume the exact practice set.

    The question IDs and their order are stored alongside the answers. A
    filter-only reconstruction is not sufficient because randomized practice
    sets would otherwise reopen with a different set of questions.
    """
    db = get_session()
    state = {
        "current_index": current_index,
        "answers": {str(k): v for k, v in (answers or {}).items()},
        "seconds_elapsed": seconds_elapsed,
        "question_ids": [int(qid) for qid in (question_ids or [])],
    }
    return SessionRepository(db).save_resume_state(session_id, state)


def get_resumable_session(user_id):
    db = get_session()
    return SessionRepository(db).get_resumable_session(user_id)


def resume_session_data(user_id, session_id):
    """Reconstruct a quit-and-resumed session without changing its question set.

    New resume records contain the exact question IDs selected at session
    start. Older records did not, so they fall back to the original filters;
    the legacy ``Mixed`` subject value is treated as all subjects rather than
    as a literal subject name.
    """
    db = get_session()
    repo = SessionRepository(db)
    session = repo.session_by_id(session_id)
    if not session or session.user_id != user_id or not session.resume_state:
        return None

    state = session.resume_state or {}
    qrepo = QuestionRepository(db)
    question_ids = state.get("question_ids")
    if question_ids:
        questions = qrepo.by_ids(question_ids)
    else:
        # Compatibility path for sessions saved before question IDs were
        # recorded. It cannot restore a randomized set exactly, but it does
        # keep legacy mixed-subject sessions resumable instead of returning an
        # empty list and crashing the question renderer.
        subject = session.subject
        if subject in {"Mixed", "Mixed Subjects"}:
            subject = None
        questions = qrepo.filtered(session.examination, subject, session.topic,
                                   session.difficulty, limit=None, randomize=False)

    if not questions:
        return None

    valid_question_ids = {q.id for q in questions}
    answers = {}
    for key, value in (state.get("answers", {}) or {}).items():
        try:
            question_id = int(key)
        except (TypeError, ValueError):
            continue
        if question_id in valid_question_ids:
            answers[question_id] = value

    try:
        current_index = int(state.get("current_index", 0))
    except (TypeError, ValueError):
        current_index = 0
    current_index = max(0, min(current_index, len(questions) - 1))

    return {
        "session": session,
        "questions": questions,
        "current_index": current_index,
        "answers": answers,
        "seconds_elapsed": state.get("seconds_elapsed", 0),
    }


def discard_resume_state(session_id):
    db = get_session()
    SessionRepository(db).discard_resume_state(session_id)
