"""Dashboard & performance analytics aggregation."""
from collections import defaultdict
from datetime import datetime, timedelta

from app.database.db import get_session
from app.repositories.repo import ProfileRepository, SessionRepository
from app.services.exam_service import score_percentage


def dashboard_stats(user_id):
    db = get_session()
    profile = ProfileRepository(db).get(user_id)
    session_repo = SessionRepository(db)
    attempts = session_repo.attempts_for_user(user_id)

    accuracy = 0
    if profile.total_questions:
        accuracy = round((profile.total_correct / profile.total_questions) * 100)

    weekly_pct = 0
    if profile.weekly_goal_questions:
        weekly_pct = min(100, round(
            (profile.weekly_progress_questions / profile.weekly_goal_questions) * 100))

    return {
        "questions_practiced": profile.total_questions,
        "average_score": accuracy,
        "study_streak": profile.streak_days,
        "mock_exams_completed": len(attempts),
        "weekly_goal_pct": weekly_pct,
        "weekly_progress_questions": profile.weekly_progress_questions,
        "weekly_goal_questions": profile.weekly_goal_questions,
        "daily_target": profile.daily_target,
    }


def performance_summary(user_id):
    db = get_session()
    repo = SessionRepository(db)
    profile = ProfileRepository(db).get(user_id)
    sessions = repo.sessions_for_user(user_id)
    attempts = repo.attempts_for_user(user_id)

    total_attempted = profile.total_questions
    total_correct = profile.total_correct
    total_incorrect = max(0, total_attempted - total_correct)
    accuracy = round((total_correct / total_attempted) * 100) if total_attempted else 0

    total_time = sum(s.time_spent_seconds or 0 for s in sessions) + \
        sum(a.time_used_seconds or 0 for a in attempts)
    study_hours = round(total_time / 3600, 1)

    best_score = 0
    for s in sessions:
        if s.total_questions:
            best_score = max(best_score, round((s.correct_answers / s.total_questions) * 100))
    for a in attempts:
        best_score = max(best_score, score_percentage(
            a.score or 0.0, a.max_score or 0.0,
            a.correct_answers or 0, a.total_questions or 0))

    # Subject performance keeps both raw answer counts and weighted marks so
    # negative-marked mock exams are represented honestly in analytics.
    subject_perf = defaultdict(lambda: {
        "correct": 0, "total": 0, "score": 0.0, "max_score": 0.0,
    })
    for s in sessions:
        subject_perf[s.subject]["correct"] += s.correct_answers
        subject_perf[s.subject]["total"] += s.total_questions
        subject_perf[s.subject]["score"] += s.correct_answers
        subject_perf[s.subject]["max_score"] += s.total_questions
    for a in attempts:
        for subj, d in (a.subject_breakdown or {}).items():
            subject_perf[subj]["correct"] += d.get("correct", 0)
            subject_perf[subj]["total"] += d.get("total", 0)
            subject_perf[subj]["score"] += d.get("score", d.get("correct", 0))
            subject_perf[subj]["max_score"] += d.get("max_score", d.get("total", 0))

    subject_scores = {
        subj: score_percentage(
            d["score"], d["max_score"], d["correct"], d["total"])
        for subj, d in subject_perf.items()
    }

    # score-over-time series (last 10 completed activities chronologically)
    timeline = []
    for s in sessions:
        if s.completed_at and s.total_questions:
            timeline.append((s.completed_at, round((s.correct_answers / s.total_questions) * 100)))
    for a in attempts:
        if a.completed_at and a.total_questions:
            timeline.append((a.completed_at, score_percentage(
                a.score or 0.0, a.max_score or 0.0,
                a.correct_answers or 0, a.total_questions or 0)))
    timeline.sort(key=lambda t: t[0])
    timeline = timeline[-10:]

    # questions practiced per day, last 7 days
    today = datetime.utcnow().date()
    per_day = {(today - timedelta(days=i)): 0 for i in range(6, -1, -1)}
    for s in sessions:
        if s.completed_at:
            d = s.completed_at.date()
            if d in per_day:
                per_day[d] += s.total_questions

    return {
        "overall_score": accuracy,
        "average_score": accuracy,
        "questions_attempted": total_attempted,
        "correct_answers": total_correct,
        "incorrect_answers": total_incorrect,
        "accuracy": accuracy,
        "study_hours": study_hours,
        "current_streak": profile.streak_days,
        "best_score": best_score,
        "subject_scores": subject_scores,
        "score_timeline": [(d.strftime("%d %b"), v) for d, v in timeline],
        "per_day": [(d.strftime("%a"), v) for d, v in per_day.items()],
    }


def history_rows(user_id):
    db = get_session()
    repo = SessionRepository(db)
    rows = []
    for s in repo.sessions_for_user(user_id):
        pct = round((s.correct_answers / s.total_questions) * 100) if s.total_questions else 0
        rows.append({
            "kind": "practice",
            "id": s.id,
            "date": s.completed_at,
            "exam": s.examination,
            "subject": s.subject,
            "questions": s.total_questions,
            "score": pct,
            "time_seconds": s.time_spent_seconds,
            "status": "Completed",
        })
    for a in repo.attempts_for_user(user_id):
        pct = score_percentage(
            a.score or 0.0, a.max_score or 0.0,
            a.correct_answers or 0, a.total_questions or 0)
        rows.append({
            "kind": "exam",
            "id": a.id,
            "date": a.completed_at,
            "exam": a.examination,
            "subject": " / ".join(a.subjects or []),
            "questions": a.total_questions,
            "score": pct,
            "time_seconds": a.time_used_seconds,
            "status": "Time expired" if a.timed_out else "Completed",
        })
    rows.sort(key=lambda r: r["date"] or datetime.min, reverse=True)
    return rows
