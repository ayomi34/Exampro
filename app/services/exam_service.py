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


def get_effective_blueprint(examination, user_id=None):
    """Resolve the actual exam size available in the local question bank.

    A mock exam must never repeat a question just to reach a nominal
    blueprint size. The UI and the attempt record both use this effective
    count, so the instructions cannot promise more questions than will be
    presented.
    """
    bp = dict(get_blueprint(examination))
    subjects = blueprint_subjects_for_user(examination, user_id)
    available = QuestionRepository(get_session()).count_for_subjects(subjects)
    bp["subjects"] = subjects
    bp["questions"] = min(bp["questions"], available)
    return bp


def build_mock_exam(examination, user_id=None):
    effective_bp = get_effective_blueprint(examination, user_id)
    db = get_session()
    repo = QuestionRepository(db)
    questions = repo.random_set(effective_bp["subjects"], effective_bp["questions"])
    # The bank could change between counting and selection. Keep the
    # blueprint aligned with the exact set handed to the exam UI.
    effective_bp["questions"] = len(questions)
    return effective_bp, questions


def start_attempt(user_id, examination, subjects, duration_minutes, total_questions):
    db = get_session()
    return SessionRepository(db).start_exam_attempt(
        user_id, examination, subjects, duration_minutes, total_questions)


def submit_attempt(attempt_id, user_id, questions, answers_map, time_used_seconds,
                   marked_questions=None):
    """Submit an exam and persist both answers and review marks.

    ``answers_map`` is ``{question_id: selected_option or None}`` and
    ``marked_questions`` contains question IDs flagged for later review.
    """
    db = get_session()
    repo = SessionRepository(db)
    marked_questions = {int(qid) for qid in (marked_questions or [])}

    breakdown = {}
    correct_total = 0
    for q in questions:
        selected = answers_map.get(q.id)
        repo.record_exam_answer(
            attempt_id, q, selected, marked=q.id in marked_questions)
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


def quit_attempt(attempt_id, user_id, questions, answers_map, time_used_seconds,
                 marked_questions=None):
    """Save an incomplete attempt, including marks on unanswered questions."""
    db = get_session()
    repo = SessionRepository(db)
    marked_questions = {int(qid) for qid in (marked_questions or [])}

    breakdown = {}
    correct_total = 0
    answered_count = 0
    for q in questions:
        selected = answers_map.get(q.id)
        if selected is None:
            if q.id in marked_questions:
                repo.record_exam_answer(attempt_id, q, None, marked=True)
            continue
        answered_count += 1
        repo.record_exam_answer(
            attempt_id, q, selected, marked=q.id in marked_questions)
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
