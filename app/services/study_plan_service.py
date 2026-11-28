"""Date-based study plan: scheduling, validation, status, and the handoff
into a practice session for a specific scheduled day.

Personalization rule enforced throughout: every subject dropdown/option
this module offers is sourced from the student's own active-subject
profile (onboarding_service.get_active_subjects) — never the full global
subject catalogue.
"""
from datetime import date, timedelta

from app.database.db import get_session
from app.repositories.repo import StudyPlanRepository
from app.models.models import Subject
from app.services.onboarding_service import get_active_subjects

DEFAULT_PLAN_LENGTH_DAYS = 7
DEFAULT_TARGET_QUESTIONS = 20


class StudyPlanError(Exception):
    pass


def _iso(d) -> str:
    return d.isoformat() if hasattr(d, "isoformat") else str(d)


def _parse(d) -> date:
    return date.fromisoformat(d) if isinstance(d, str) else d


def _get_or_create_subject(db, name):
    subj = db.query(Subject).filter(Subject.name == name).first()
    if not subj:
        subj = Subject(name=name, category="Other")
        db.add(subj)
        db.flush()
    return subj


def generate_default_plan(user_id, subjects, start=None, length_days=DEFAULT_PLAN_LENGTH_DAYS):
    """Creates (or extends) a sensible starting schedule right after
    onboarding: a length_days-day plan cycling through the student's own
    subjects, with the last day set aside for review."""
    start = start or date.today()
    end = start + timedelta(days=length_days - 1)

    db = get_session()
    repo = StudyPlanRepository(db)
    plan = repo.set_date_range(user_id, _iso(start), _iso(end))

    pool = [s for s in subjects if s] or subjects
    for i in range(length_days):
        d = start + timedelta(days=i)
        is_last_day = i == length_days - 1
        if is_last_day:
            repo.upsert_entry(user_id, plan.id, _iso(d), subject_id=None, is_review=True,
                               target_questions=0)
        else:
            subj_name = pool[i % len(pool)] if pool else None
            subj = _get_or_create_subject(db, subj_name) if subj_name else None
            repo.upsert_entry(user_id, plan.id, _iso(d), subject_id=subj.id if subj else None,
                               is_review=False, target_questions=DEFAULT_TARGET_QUESTIONS)
    return plan


def set_plan_range(user_id, start_date, end_date):
    """Validates and (re)creates the plan's date range. Existing entries
    within the new range are preserved; new blank days are added for any
    date newly covered by the range."""
    start = _parse(start_date)
    end = _parse(end_date)
    if end < start:
        raise StudyPlanError("End date cannot be before the start date.")
    if (end - start).days > 60:
        raise StudyPlanError("Please choose a study plan period of 60 days or less.")

    db = get_session()
    repo = StudyPlanRepository(db)
    plan = repo.set_date_range(user_id, _iso(start), _iso(end))

    active_subjects = get_active_subjects(user_id)
    d = start
    i = 0
    while d <= end:
        existing = repo.entry_for_date(user_id, _iso(d))
        if not existing:
            subj_name = active_subjects[i % len(active_subjects)] if active_subjects else None
            subj = _get_or_create_subject(db, subj_name) if subj_name else None
            repo.upsert_entry(user_id, plan.id, _iso(d), subject_id=subj.id if subj else None,
                               is_review=False, target_questions=DEFAULT_TARGET_QUESTIONS)
        d += timedelta(days=1)
        i += 1
    return plan


def set_day(user_id, study_date, subject_name=None, target_questions=DEFAULT_TARGET_QUESTIONS,
            is_review=False):
    """Assigns a subject + target to a specific scheduled day, enforcing:
    the subject must belong to the student's own active subjects, and the
    target must be a positive number of questions (unless it's a review
    day, which has no subject/target)."""
    if not is_review:
        if not subject_name:
            raise StudyPlanError("Please select a subject before saving this study session.")
        active = set(get_active_subjects(user_id))
        if subject_name not in active:
            raise StudyPlanError(
                f"{subject_name} is not one of your selected subjects. "
                f"Only subjects from your onboarding profile can be scheduled.")
        if not target_questions or target_questions <= 0:
            raise StudyPlanError("Target questions must be greater than zero.")

    db = get_session()
    repo = StudyPlanRepository(db)
    plan = repo.get_or_create_plan(user_id)
    subj = None
    if not is_review:
        subj = _get_or_create_subject(db, subject_name)
    entry = repo.upsert_entry(user_id, plan.id, _iso(study_date),
                               subject_id=subj.id if subj else None,
                               is_review=is_review,
                               target_questions=0 if is_review else target_questions)
    return entry


def compute_status(entry, today=None):
    today = today or date.today()
    entry_date = _parse(entry.study_date)
    if entry.is_review:
        return "review"
    if entry.target_questions and entry.completed_questions >= entry.target_questions:
        return "completed"
    if entry_date < today:
        return "missed"
    if entry_date == today:
        return "in_progress" if entry.completed_questions > 0 else "today"
    return "upcoming"


def entry_score(user_id, entry):
    """Accuracy for a completed day, computed from the practice session(s)
    actually answered for that subject on that date (not stored
    redundantly — always derived from the real session records)."""
    if entry.is_review or not entry.subject or entry.completed_questions == 0:
        return None
    db = get_session()
    from app.models.models import PracticeSession
    entry_date = _parse(entry.study_date)
    sessions = (db.query(PracticeSession)
                .filter(PracticeSession.user_id == user_id,
                        PracticeSession.subject == entry.subject.name,
                        PracticeSession.status == "completed")
                .all())
    matching = [s for s in sessions if s.completed_at and s.completed_at.date() == entry_date]
    total = sum(s.total_questions for s in matching)
    correct = sum(s.correct_answers for s in matching)
    if not total:
        return None
    return round((correct / total) * 100)


def _entry_view(entry, today=None, user_id=None):
    status = compute_status(entry, today)
    return {
        "id": entry.id,
        "date": entry.study_date,
        "weekday": _parse(entry.study_date).strftime("%A"),
        "date_display": _parse(entry.study_date).strftime("%d %b %Y"),
        "subject": entry.subject.name if entry.subject else None,
        "is_review": entry.is_review,
        "target": entry.target_questions,
        "completed": entry.completed_questions,
        "status": status,
        "score": entry_score(user_id, entry) if status == "completed" and user_id else None,
    }


def get_plan_view(user_id):
    db = get_session()
    repo = StudyPlanRepository(db)
    plan = repo.get_or_create_plan(user_id)
    entries = repo.entries_for_user(user_id, plan.start_date, plan.end_date) if plan.start_date else []
    today = date.today()
    return {
        "start_date": plan.start_date,
        "end_date": plan.end_date,
        "entries": [_entry_view(e, today, user_id) for e in entries],
    }


def get_today_view(user_id):
    db = get_session()
    repo = StudyPlanRepository(db)
    entry = repo.entry_for_date(user_id, _iso(date.today()))
    if not entry:
        return None
    return _entry_view(entry, date.today(), user_id)


def record_practice_progress(user_id, subject_name, questions_answered):
    """Called after any practice session finishes — if today's scheduled
    entry is for this same subject, its progress is updated automatically
    so completing practice from anywhere in the app (not just the 'Start
    Practice' button) still reflects in the study plan."""
    if not subject_name or not questions_answered:
        return None
    db = get_session()
    repo = StudyPlanRepository(db)
    today_iso = _iso(date.today())
    entry = repo.entry_for_date(user_id, today_iso)
    if not entry or entry.is_review or not entry.subject or entry.subject.name != subject_name:
        return None
    updated = repo.record_progress(entry.id, questions_answered, commit=False)
    from app.services.sync_service import queue_profile_progress, queue_study_progress
    queue_profile_progress(db, user_id)
    queue_study_progress(db, updated)
    db.commit()
    return updated


def practice_config_for_entry(user_id, entry_id):
    """Builds the exact practice-session config for a scheduled day's
    'Start Practice' button — subject and question count come only from
    the schedule, never a random or unrelated subject. Enforced here (not
    just disabled in the UI) so a future-dated session can never be
    started early through any code path."""
    db = get_session()
    repo = StudyPlanRepository(db)
    entry = repo.entry_by_id(entry_id)
    if not entry or entry.is_review or not entry.subject:
        raise StudyPlanError("This day has no practice session scheduled.")

    status = compute_status(entry)
    if status == "upcoming":
        display = _parse(entry.study_date).strftime("%d %B %Y")
        raise StudyPlanError(f"Available on {display}.")

    from app.services.onboarding_service import get_profile
    profile = get_profile(user_id)
    remaining = max(1, entry.target_questions - entry.completed_questions)
    return {
        "examination": profile.examination if profile else "Mixed Practice",
        "subject": entry.subject.name,
        "topic": None,
        "difficulty": None,
        "feedback_mode": "instant",
        "count": remaining,
        "randomize": True,
    }
