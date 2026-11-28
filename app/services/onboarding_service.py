"""Onboarding completion, progress-saving, and subject-profile personalization.

The onboarding wizard is the single source of truth for a student's active
subject profile (see UserSubject). Mathematics and English Language are
always guaranteed present, regardless of what the student picks.

Onboarding is a one-time, mandatory setup process — once
Profile.onboarding_complete is True there is no supported way to reopen
the wizard (no "Restart Onboarding" exists anywhere in the UI).
"""
from app.config import MANDATORY_SUBJECTS
from app.database.db import get_session
from app.repositories.repo import ProfileRepository, UserSubjectRepository


def normalize_subjects(selected_subjects):
    """Merges the student's picks with the mandatory subjects, preserving
    selection order and never dropping/duplicating anything."""
    merged = list(dict.fromkeys(list(selected_subjects or []) + list(MANDATORY_SUBJECTS)))
    return merged


def complete_onboarding(user_id: int, examination, subjects, goal, target):
    subjects = normalize_subjects(subjects)

    db = get_session()
    profile_repo = ProfileRepository(db)
    profile = profile_repo.complete_onboarding(
        user_id, examination, subjects, goal, target, commit=False)

    UserSubjectRepository(db).set_subjects(
        user_id, subjects, required_names=MANDATORY_SUBJECTS, commit=False)

    # The profile snapshot is queued before this transaction commits.  It
    # contains only profile fields and never the local password hash.
    from app.services.sync_service import queue_profile_progress
    queue_profile_progress(db, user_id)
    db.commit()

    # Lazy import: study_plan_service reads get_active_subjects() from this
    # module, so importing it at module scope would create a circular import.
    from app.services.study_plan_service import generate_default_plan
    generate_default_plan(user_id, subjects)

    return profile


def save_progress(user_id, step=None, examination=None, subjects=None, goal=None, target=None):
    """Persists the wizard's in-progress answers after every step, so
    closing the app mid-onboarding never loses what the student already
    answered (see ProfileRepository.save_progress)."""
    db = get_session()
    if subjects is not None:
        subjects = normalize_subjects(subjects)
        UserSubjectRepository(db).set_subjects(
            user_id, subjects, required_names=MANDATORY_SUBJECTS, commit=False)
    profile = ProfileRepository(db).save_progress(
        user_id, step=step, examination=examination, subjects=subjects,
        goal=goal, target=target, commit=False)
    from app.services.sync_service import queue_profile_progress
    queue_profile_progress(db, user_id)
    db.commit()
    return profile


def get_profile(user_id: int):
    db = get_session()
    return ProfileRepository(db).get(user_id)


def get_active_subjects(user_id: int) -> list:
    """The student's personal subject profile — this is what the rest of
    the app (dashboard, practice, mock exams, study plan, profile, search)
    should filter against. Always includes the mandatory subjects."""
    db = get_session()
    names = UserSubjectRepository(db).get_names(user_id)
    if not names:
        # Fall back to the denormalized profile cache (e.g. a legacy
        # account that completed onboarding before UserSubject existed).
        profile = ProfileRepository(db).get(user_id)
        names = list(profile.subjects or []) if profile else []
    return normalize_subjects(names)


def ensure_mandatory_subjects(user_id: int):
    """Safety net for existing accounts: guarantees English Language and
    Mathematics are present in a user's active-subject profile without
    touching anything else they've already selected, and without ever
    deleting practice history, scores, bookmarks, attempts, achievements,
    streaks, or any other profile data."""
    db = get_session()
    repo = UserSubjectRepository(db)
    current = repo.get_names(user_id)
    merged = normalize_subjects(current)
    changed = set(merged) != set(current)
    if changed:
        repo.set_subjects(
            user_id, merged, required_names=MANDATORY_SUBJECTS, commit=False)
    # keep the denormalized cache on Profile in sync too
    profile_repo = ProfileRepository(db)
    profile = profile_repo.get(user_id)
    if profile and set(profile.subjects or []) != set(merged):
        profile.subjects = merged
        changed = True
    if changed:
        from app.services.sync_service import queue_profile_progress
        queue_profile_progress(db, user_id)
        db.commit()
