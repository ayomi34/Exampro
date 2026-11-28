"""Subjects catalogue, study plan, leaderboard, and global search.

Personalization principle: the question bank (Question/Subject tables) is
global and can contain many more subjects than any one student uses. What
this module exposes to the UI is filtered down to the student's own
active-subject profile (see onboarding_service.get_active_subjects) —
English Language and Mathematics are always included; everything else is
exactly what the student picked during onboarding.
"""
import random
from datetime import date, timedelta

from app.config import SUBJECT_CATEGORIES
from app.database.db import get_session
from app.models.models import Question
from app.repositories.repo import (
    QuestionRepository, SessionRepository, ProfileRepository,
)
from app.services.onboarding_service import get_active_subjects


def subjects_overview(user_id):
    """Returns {category: [ {name, total_questions, completed, progress_pct} ]}
    restricted to the student's own active subjects — never the full
    catalogue of every subject the question bank happens to contain."""
    db = get_session()
    qrepo = QuestionRepository(db)
    srepo = SessionRepository(db)

    active = set(get_active_subjects(user_id))

    completed_by_subject = {}
    for s in srepo.sessions_for_user(user_id):
        completed_by_subject[s.subject] = completed_by_subject.get(s.subject, 0) + s.total_questions

    result = {}
    for category, subjects in SUBJECT_CATEGORIES.items():
        items = []
        for subj in subjects:
            if subj not in active:
                continue
            total = qrepo.count(subject=subj)
            done = completed_by_subject.get(subj, 0)
            pct = min(100, round((done / total) * 100)) if total else 0
            items.append({
                "name": subj, "category": category,
                "total_questions": total, "completed": done, "progress_pct": pct,
            })
        if items:
            result[category] = items
    return result


# ---------------- Study Plan ----------------
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def get_study_plan(user_id):
    """Return the legacy weekday-shaped view of the current dated plan.

    The application now stores dated ``StudyPlanEntry`` rows. This adapter
    keeps older callers working without reaching for the removed
    ``StudyPlanRepository.for_user`` API.
    """
    from app.services import study_plan_service

    view = study_plan_service.get_plan_view(user_id)
    by_weekday = {entry["weekday"]: entry for entry in view["entries"]}
    result = []
    for weekday in WEEKDAYS:
        entry = by_weekday.get(weekday)
        if not entry:
            activity = "Free Study"
        elif entry["is_review"]:
            activity = "Review Day"
        else:
            activity = entry["subject"] or "Free Study"
        result.append({"day": weekday, "activity": activity})
    return result


def update_study_plan(user_id, mapping: dict):
    """Compatibility adapter for the former weekday study-plan API.

    Subject names are scheduled on the corresponding day of the current
    Monday–Sunday week. ``Review``/``Review Day`` and ``Free Study`` become
    review entries because the dated plan model has no separate free-form
    activity column.
    """
    from app.services import study_plan_service

    mapping = mapping or {}
    today = date.today()
    start = today - timedelta(days=today.weekday())
    end = start + timedelta(days=6)
    study_plan_service.set_plan_range(user_id, start, end)
    active_subjects = set(get_active_subjects(user_id))

    for offset, weekday in enumerate(WEEKDAYS):
        activity = str(mapping.get(weekday, "")).strip()
        if not activity:
            continue
        study_date = start + timedelta(days=offset)
        if activity.lower() in {"review", "review day", "free study"}:
            study_plan_service.set_day(user_id, study_date, is_review=True)
        elif activity in active_subjects:
            study_plan_service.set_day(user_id, study_date, subject_name=activity)
        else:
            raise ValueError(
                f"{activity} is not one of the student's selected subjects.")

    return get_study_plan(user_id)


def today_goal(user_id):
    db = get_session()
    profile = ProfileRepository(db).get(user_id)
    # naive proxy: today's practiced count is derived from weekly progress modulo target
    done_today = min(profile.daily_target, profile.weekly_progress_questions % (profile.daily_target * 7 or 1)
                      if profile.weekly_progress_questions else 0)
    return {"target": profile.daily_target, "done": done_today}


# ---------------- Leaderboard (local sample users + current user) ----------------
_SAMPLE_NAMES = [
    "Chidinma Eze", "Tunde Bakare", "Fatima Yusuf", "Emeka Obi", "Blessing Ade",
    "Ibrahim Musa", "Ngozi Umeh", "Kelechi Nwosu", "Amaka Chukwu", "Yusuf Aliyu",
    "Grace Effiong", "Segun Alabi", "Halima Bello", "Chinedu Okafor", "Peace Daniel",
]


def _sample_leaderboard(seed):
    rnd = random.Random(seed)
    rows = []
    for name in _SAMPLE_NAMES:
        rows.append({
            "name": name,
            "score": rnd.randint(60, 98),
            "questions": rnd.randint(80, 1600),
            "streak": rnd.randint(0, 30),
        })
    return rows


def leaderboard(user_id, user_name, period="weekly"):
    db = get_session()
    profile = ProfileRepository(db).get(user_id)
    seed = {"weekly": 1, "monthly": 2, "all_time": 3}.get(period, 1)
    rows = _sample_leaderboard(seed)

    accuracy = round((profile.total_correct / profile.total_questions) * 100) if profile.total_questions else 0
    rows.append({
        "name": user_name, "score": accuracy,
        "questions": profile.total_questions, "streak": profile.streak_days,
        "is_current_user": True,
    })
    rows.sort(key=lambda r: r["score"], reverse=True)
    for i, r in enumerate(rows, start=1):
        r["rank"] = i
    return rows


# ---------------- Global Search ----------------
def global_search(user_id, query):
    query = (query or "").strip()
    if not query or len(query) < 2:
        return {"questions": [], "subjects": [], "topics": [], "history": []}

    db = get_session()
    like = f"%{query}%"
    questions = (db.query(Question)
                 .filter(Question.question_text.ilike(like))
                 .limit(6).all())

    active = get_active_subjects(user_id)
    matched_subjects = [s for s in QuestionRepository(db).all_subjects() if query.lower() in s.lower()]
    # the student's own subjects surface first, ahead of the rest of the
    # (global) catalogue that happens to match the search text
    subjects = sorted(matched_subjects, key=lambda s: (s not in active, s))

    topics = [t for t in QuestionRepository(db).all_topics() if query.lower() in t.lower()][:8]

    from app.services.stats_service import history_rows
    history = [h for h in history_rows(user_id)
               if query.lower() in (h["subject"] or "").lower() or query.lower() in (h["exam"] or "").lower()][:6]

    return {"questions": questions, "subjects": subjects[:8], "topics": topics, "history": history}
