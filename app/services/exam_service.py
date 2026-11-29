"""Mock examination business logic.

The service owns the parts of a CBT attempt that must stay consistent across
persistence, the Qt screens, and reporting: the exact question order,
resume-state serialization, scoring, and timeout completion.  Admin-managed
mock-exam settings downloaded by the sync worker override the built-in
blueprint without making the offline app depend on the network.
"""
from copy import deepcopy

from app.config import EXAMINATIONS, MOCK_EXAM_BLUEPRINTS
from app.database.db import get_session
from app.models.models import Exam
from app.repositories.repo import QuestionRepository, SessionRepository, ProfileRepository
from app.services.achievement_service import evaluate_achievements
from app.services.notification_service import notify
from app.services.onboarding_service import get_active_subjects


_DEFAULT_EXAM_DESCRIPTIONS = {
    "WAEC": "West African Examinations Council",
    "NECO": "National Examinations Council",
    "UTME": "Joint Admissions and Matriculation Board",
    "Mixed Practice": "Practice across all examination types",
}


def available_examinations():
    """Return built-in and admin-published mock examinations.

    The built-in choices remain available offline. Active rows pulled from
    Supabase are appended so a new exam code created in the admin console is
    selectable in the desktop mock-exam flow after the next sync.
    """
    db = get_session()
    try:
        local_rows = (db.query(Exam)
                      .filter(Exam.is_active.isnot(False))
                      .order_by(Exam.code.asc())
                      .all())
        local_by_code = {
            str(row.code).strip(): row for row in local_rows
            if row.code and str(row.code).strip()
        }
    finally:
        db.close()

    result = []
    seen = set()
    for code in EXAMINATIONS:
        row = local_by_code.get(code)
        result.append({
            "code": code,
            "name": (row.name if row and row.name else code),
            "description": (
                row.description if row and row.description
                else _DEFAULT_EXAM_DESCRIPTIONS.get(code, "Admin-published mock examination")
            ),
        })
        seen.add(code)

    for code, row in local_by_code.items():
        if code in seen:
            continue
        result.append({
            "code": code,
            "name": row.name or code,
            "description": row.description or "Admin-published mock examination",
        })
    return result


def get_blueprint(examination):
    """Resolve a local/admin blueprint without mutating global config."""
    blueprint = deepcopy(
        MOCK_EXAM_BLUEPRINTS.get(examination, MOCK_EXAM_BLUEPRINTS["UTME"])
    )
    try:
        db = get_session()
        try:
            remote = db.query(Exam).filter(Exam.code == examination).first()
            if remote and remote.is_active is not False:
                if remote.duration_minutes:
                    blueprint["duration_minutes"] = int(remote.duration_minutes)
                if remote.question_count:
                    blueprint["questions"] = int(remote.question_count)
                if remote.negative_marking is not None:
                    blueprint["scoring"]["negative_marking"] = bool(remote.negative_marking)
                if remote.negative_mark_ratio is not None:
                    blueprint["scoring"]["negative_mark_ratio"] = float(
                        remote.negative_mark_ratio)
        finally:
            db.close()
    except Exception:
        # The built-in blueprint remains the safe offline fallback during an
        # upgrade or before the first database initialization.
        pass
    return blueprint


def get_timing_rules(examination):
    """Return normalized timing behavior for an examination."""
    timing = dict(get_blueprint(examination).get("timing", {}))
    return {
        "auto_submit_on_timeout": bool(timing.get("auto_submit_on_timeout", True)),
        "resume_on_exit": bool(timing.get("resume_on_exit", True)),
    }


def get_scoring_rules(examination):
    """Return normalized, serializable scoring rules for an examination."""
    scoring = dict(get_blueprint(examination).get("scoring", {}))
    return {
        "correct_mark": max(0.0, float(scoring.get("correct_mark", 1.0))),
        "negative_marking": bool(scoring.get("negative_marking", False)),
        "negative_mark_ratio": max(0.0, float(scoring.get("negative_mark_ratio", 0.0))),
        "floor_at_zero": bool(scoring.get("floor_at_zero", True)),
    }


def score_percentage(score, max_score, fallback_correct=0, fallback_total=0):
    """Get a result percentage, including a safe fallback for old attempts."""
    if max_score:
        return round((score / max_score) * 100)
    return round((fallback_correct / fallback_total) * 100) if fallback_total else 0


def score_answers(questions, answers_map, scoring_rules=None):
    """Score a submitted answer map without touching the database.

    Correct answers receive each question's ``marks`` value (or the exam's
    configured default). Wrong answers receive an optional proportional
    penalty; unanswered questions receive neither marks nor a penalty.
    """
    rules = dict(scoring_rules or {})
    correct_mark = max(0.0, float(rules.get("correct_mark", 1.0)))
    negative_enabled = bool(rules.get("negative_marking", False))
    negative_ratio = max(0.0, float(rules.get("negative_mark_ratio", 0.0)))
    floor_at_zero = bool(rules.get("floor_at_zero", True))

    breakdown = {}
    correct_total = 0
    wrong_total = 0
    unanswered_total = 0
    score = 0.0
    max_score = 0.0
    negative_marks = 0.0

    for question in questions:
        marks = float(question.marks or correct_mark or 1.0)
        max_score += marks
        bucket = breakdown.setdefault(question.subject, {
            "correct": 0, "wrong": 0, "unanswered": 0,
            "total": 0, "score": 0.0, "max_score": 0.0,
            "negative_marks": 0.0,
        })
        bucket["total"] += 1
        bucket["max_score"] += marks
        selected = answers_map.get(question.id)
        if not selected:
            unanswered_total += 1
            bucket["unanswered"] += 1
            continue
        if selected == question.correct_answer:
            correct_total += 1
            score += marks
            bucket["correct"] += 1
            bucket["score"] += marks
            continue

        wrong_total += 1
        bucket["wrong"] += 1
        if negative_enabled:
            penalty = marks * negative_ratio
            negative_marks += penalty
            score -= penalty
            bucket["negative_marks"] += penalty
            bucket["score"] -= penalty

    if floor_at_zero:
        score = max(0.0, score)
    # JSON and UI output are easier to read when whole-number marks remain
    # whole numbers, while still preserving fractional negative-mark scores.
    score = round(score, 4)
    max_score = round(max_score, 4)
    negative_marks = round(negative_marks, 4)
    for bucket in breakdown.values():
        if floor_at_zero:
            bucket["score"] = max(0.0, bucket["score"])
        bucket["score"] = round(bucket["score"], 4)
        bucket["max_score"] = round(bucket["max_score"], 4)
        bucket["negative_marks"] = round(bucket["negative_marks"], 4)

    return {
        "correct": correct_total,
        "wrong": wrong_total,
        "unanswered": unanswered_total,
        "score": score,
        "max_score": max_score,
        "negative_marks": negative_marks,
        "breakdown": breakdown,
        "percentage": score_percentage(score, max_score, correct_total, len(questions)),
    }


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
    attempt = SessionRepository(db).start_exam_attempt(
        user_id, examination, subjects, duration_minutes, total_questions,
        scoring_rules=get_scoring_rules(examination),
        timing_rules=get_timing_rules(examination), commit=False)
    # Publish an in-progress snapshot immediately. The outbox keeps this
    # offline-safe and lets the admin console see a started exam before it is
    # submitted.
    from app.services.sync_service import queue_exam_attempt
    queue_exam_attempt(db, attempt)
    db.commit()
    return attempt


def save_resume_state(attempt_id, index, answers, marked, remaining_seconds,
                      question_ids):
    """Persist an in-progress CBT attempt so it can be reopened exactly."""
    db = get_session()
    repo = SessionRepository(db)
    attempt = repo.attempt_by_id(attempt_id)
    if not attempt:
        return None
    duration_seconds = max(0, int(attempt.duration_minutes or 0) * 60)
    remaining = min(duration_seconds, max(0, int(remaining_seconds)))
    state = {
        "index": max(0, int(index)),
        "answers": {str(k): value for k, value in (answers or {}).items()},
        "marked": [int(qid) for qid in (marked or [])],
        "elapsed_seconds": max(0, duration_seconds - remaining),
        "remaining_seconds": remaining,
        "question_ids": [int(qid) for qid in (question_ids or [])],
    }
    saved = repo.save_exam_resume_state(attempt_id, state, commit=False)
    if saved:
        # Coalesce frequent autosaves into the same offline outbox entity so
        # the cloud row reflects the latest answered count and timer state.
        from app.services.sync_service import queue_exam_attempt
        queue_exam_attempt(db, saved)
        db.commit()
    return saved


def get_resumable_attempt(user_id):
    db = get_session()
    return SessionRepository(db).resumable_exam_for_user(user_id)


def resume_attempt_data(user_id, attempt_id):
    """Rebuild a saved exam using the original question order."""
    db = get_session()
    repo = SessionRepository(db)
    attempt = repo.attempt_by_id(attempt_id)
    if not attempt or attempt.user_id != user_id or not attempt.resume_state:
        return None
    state = attempt.resume_state or {}
    if not isinstance(state, dict):
        return None
    questions = QuestionRepository(db).by_ids(state.get("question_ids", []))
    if not questions:
        return None
    question_ids = {question.id for question in questions}
    answers = {
        int(key): value
        for key, value in (state.get("answers", {}) or {}).items()
        if str(key).isdigit() and int(key) in question_ids
    }
    marked = {
        int(qid) for qid in (state.get("marked", []) or [])
        if str(qid).isdigit() and int(qid) in question_ids
    }
    duration_seconds = max(0, int(attempt.duration_minutes or 0) * 60)
    remaining = min(
        duration_seconds,
        max(0, int(state.get("remaining_seconds", duration_seconds))),
    )
    return {
        "attempt": attempt,
        "questions": questions,
        "index": min(max(0, int(state.get("index", 0))), len(questions) - 1),
        "answers": answers,
        "marked": marked,
        "elapsed_seconds": max(
            0, int(state.get("elapsed_seconds", duration_seconds - remaining))),
        "remaining_seconds": remaining,
    }


def discard_resume_state(attempt_id, user_id=None):
    db = get_session()
    repo = SessionRepository(db)
    attempt = repo.attempt_by_id(attempt_id)
    if not attempt or (user_id is not None and attempt.user_id != user_id):
        return None
    attempt = repo.discard_exam_resume(attempt_id, commit=False)
    if attempt:
        from app.services.sync_service import queue_exam_attempt
        queue_exam_attempt(db, attempt)
        db.commit()
    return attempt


def submit_attempt(attempt_id, user_id, questions, answers_map, time_used_seconds,
                   marked_questions=None, timed_out=False):
    """Submit an exam and persist answers, marks, and weighted scoring.

    ``answers_map`` is ``{question_id: selected_option or None}`` and
    ``marked_questions`` contains question IDs flagged for later review.
    """
    db = get_session()
    repo = SessionRepository(db)
    attempt = repo.attempt_by_id(attempt_id)
    if (not attempt or attempt.user_id != user_id
            or attempt.status != "in_progress"):
        return None
    marked_questions = {int(qid) for qid in (marked_questions or [])}
    answers_map = answers_map or {}
    rules = attempt.scoring_rules or get_scoring_rules(attempt.examination)
    result = score_answers(questions, answers_map, rules)

    for question in questions:
        # Answers, completion metadata, profile counters, and the outbox
        # event are committed together below.  This is what makes a power
        # loss immediately after submit recoverable offline.
        repo.record_exam_answer(
            attempt_id, question, answers_map.get(question.id),
            marked=question.id in marked_questions, commit=False)

    attempt = repo.complete_exam_attempt(
        attempt_id,
        result["correct"],
        max(0, int(time_used_seconds)),
        result["breakdown"],
        score=result["score"],
        max_score=result["max_score"],
        negative_marks=result["negative_marks"],
        scoring_rules=rules,
        timed_out=timed_out,
        commit=False,
    )

    profile_repo = ProfileRepository(db)
    profile = profile_repo.get(user_id)
    if profile:
        profile.total_questions += len(questions)
        profile.total_correct += result["correct"]

    # Flush answer rows so the payload contains them, then commit the local
    # completion and its durable cloud event in one SQLite transaction.
    from app.services.sync_service import queue_exam_attempt, queue_profile_progress
    db.flush()
    queue_exam_attempt(db, attempt)
    queue_profile_progress(db, user_id)
    db.commit()

    unlocked = evaluate_achievements(user_id)
    for achievement in unlocked:
        notify(user_id, f"Achievement unlocked: {achievement.title}",
               achievement.description, icon="award")

    timeout_text = " Time expired and the exam was submitted automatically." if timed_out else ""
    notify(
        user_id,
        "Mock exam completed",
        f"You scored {result['percentage']}% in your {attempt.examination} mock exam."
        f"{timeout_text}",
        icon="check-circle",
    )
    return attempt


def quit_attempt(attempt_id, user_id, questions, answers_map, time_used_seconds,
                 marked_questions=None):
    """Retain the legacy explicit-incomplete flow for callers that need it.

    The active CBT screen uses ``save_resume_state`` instead, so a normal
    interruption remains resumable. This method is intentionally preserved
    for older integrations and for an explicit discard/quit action.
    """
    db = get_session()
    repo = SessionRepository(db)
    attempt = repo.attempt_by_id(attempt_id)
    if (not attempt or attempt.user_id != user_id
            or attempt.status != "in_progress"):
        return None
    marked_questions = {int(qid) for qid in (marked_questions or [])}
    answers_map = answers_map or {}
    rules = attempt.scoring_rules or get_scoring_rules(attempt.examination)
    result = score_answers(questions, answers_map, rules)

    for question in questions:
        selected = answers_map.get(question.id)
        if selected is not None or question.id in marked_questions:
            repo.record_exam_answer(
                attempt_id, question, selected,
                marked=question.id in marked_questions)

    attempt = repo.mark_attempt_incomplete(
        attempt_id,
        result["correct"],
        max(0, int(time_used_seconds)),
        result["breakdown"],
        score=result["score"],
        max_score=result["max_score"],
        negative_marks=result["negative_marks"],
        scoring_rules=rules,
        commit=False,
    )
    from app.services.sync_service import queue_exam_attempt
    queue_exam_attempt(db, attempt)
    db.commit()

    answered_count = sum(bool(answers_map.get(question.id)) for question in questions)
    if answered_count:
        notify(user_id, "Mock exam saved as incomplete",
               f"You answered {answered_count} of {len(questions)} questions in your "
               f"{attempt.examination} mock exam before quitting.", icon="warning")
    return attempt
