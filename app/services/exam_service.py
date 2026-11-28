"""Mock examination business logic."""
from app.config import MOCK_EXAM_BLUEPRINTS
from app.database.db import get_session
from app.repositories.repo import QuestionRepository, SessionRepository, ProfileRepository
from app.services.achievement_service import evaluate_achievements
from app.services.notification_service import notify
from app.services.onboarding_service import get_active_subjects


def get_blueprint(examination):
    return MOCK_EXAM_BLUEPRINTS.get(examination, MOCK_EXAM_BLUEPRINTS["UTME"])


def blueprint_subjects_for_user(examination, user_id):
    """Restricts a mock exam's subject list to the student's own active
    subjects. Mathematics and English Language are mandatory for every
    student, so the intersection is never empty; anything else in the
    blueprint (Physics, Chemistry, Economics, ...) only appears if the
    student actually selected it during onboarding."""
    bp = get_blueprint(examination)
    if user_id is None:
        return bp["subjects"]
    active = set(get_active_subjects(user_id))
    filtered = [s for s in bp["subjects"] if s in active]
    return filtered if len(filtered) >= 2 else bp["subjects"]


def build_mock_exam(examination, user_id=None):
    bp = get_blueprint(examination)
    subjects = blueprint_subjects_for_user(examination, user_id)
    db = get_session()
    repo = QuestionRepository(db)
    questions = repo.random_set(subjects, bp["questions"])
    effective_bp = dict(bp)
    effective_bp["subjects"] = subjects
    return effective_bp, questions


def start_attempt(user_id, examination, subjects, duration_minutes, total_questions):
    db = get_session()
    return SessionRepository(db).start_exam_attempt(
        user_id, examination, subjects, duration_minutes, total_questions)


def submit_attempt(attempt_id, user_id, questions, answers_map, time_used_seconds):
    """answers_map: {question_id: selected_option or None}"""
    db = get_session()
    repo = SessionRepository(db)

    breakdown = {}
    correct_total = 0
    for q in questions:
        selected = answers_map.get(q.id)
        repo.record_exam_answer(attempt_id, q, selected)
        bucket = breakdown.setdefault(q.subject, {"correct": 0, "total": 0})
        bucket["total"] += 1
        if selected == q.correct_answer:
            bucket["correct"] += 1
            correct_total += 1

    attempt = repo.complete_exam_attempt(attempt_id, correct_total, time_used_seconds, breakdown)

    profile_repo = ProfileRepository(db)
    profile = profile_repo.get(user_id)
    profile.total_questions += len(questions)
    profile.total_correct += correct_total
    db.commit()

    unlocked = evaluate_achievements(user_id)
    for a in unlocked:
        notify(user_id, f"Achievement unlocked: {a.title}", a.description, icon="award")

    score_pct = round((correct_total / len(questions)) * 100) if questions else 0
    notify(user_id, "Mock exam completed", f"You scored {score_pct}% in your {attempt.examination} mock exam.",
           icon="check-circle")

    return attempt


def quit_attempt(attempt_id, user_id, questions, answers_map, time_used_seconds):
    """Records whatever was answered before the student chose to quit, as
    a distinct *incomplete* attempt — never silently treated as a
    completed result, and never overwrites a genuine submission."""
    db = get_session()
    repo = SessionRepository(db)

    breakdown = {}
    correct_total = 0
    answered_count = 0
    for q in questions:
        selected = answers_map.get(q.id)
        if selected is None:
            continue
        answered_count += 1
        repo.record_exam_answer(attempt_id, q, selected)
        bucket = breakdown.setdefault(q.subject, {"correct": 0, "total": 0})
        bucket["total"] += 1
        if selected == q.correct_answer:
            bucket["correct"] += 1
            correct_total += 1

    attempt = repo.mark_attempt_incomplete(attempt_id, correct_total, time_used_seconds, breakdown)

    if answered_count:
        notify(user_id, "Mock exam saved as incomplete",
               f"You answered {answered_count} of {len(questions)} questions in your "
               f"{attempt.examination} mock exam before quitting.", icon="warning")

    return attempt
