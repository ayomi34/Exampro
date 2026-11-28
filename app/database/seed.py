"""Seeds the database on first run: reference data, question bank, demo account."""
import json
import random
from datetime import datetime, timedelta

from app.config import (
    SAMPLE_QUESTIONS_PATH, SUBJECT_CATEGORIES, DEMO_EMAIL, DEMO_PASSWORD, DEMO_NAME,
)
from app.database.db import get_session
from app.models.models import (
    Exam, Subject, Topic, Question, User, Profile, Setting,
    PracticeSession, Answer, ExamAttempt, Bookmark, Notification,
)
from app.services.auth_service import hash_password
from app.services.achievement_service import ensure_achievement_rows
from app.services.onboarding_service import ensure_mandatory_subjects
from app.repositories.repo import UserSubjectRepository

EXAMS = [
    ("WAEC", "West African Examinations Council",
     "Regional examination body for O-level certification across West Africa."),
    ("NECO", "National Examinations Council",
     "Nigeria's national body conducting the SSCE examination."),
    ("UTME", "Unified Tertiary Matriculation Examination",
     "Joint Admissions and Matriculation Board (JAMB) entrance examination."),
]


def _seed_reference_data(db):
    if db.query(Exam).count() == 0:
        for code, name, desc in EXAMS:
            db.add(Exam(code=code, name=name, description=desc))

    if db.query(Subject).count() == 0:
        for category, subjects in SUBJECT_CATEGORIES.items():
            for s in subjects:
                db.add(Subject(name=s, category=category))
    db.commit()

    # topics derived from the question bank happen after import (see below)


def _seed_questions(db):
    if db.query(Question).count() > 0:
        return
    try:
        with open(SAMPLE_QUESTIONS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return
    for q in data:
        db.add(Question(
            examination=q["examination"], subject=q["subject"], topic=q.get("topic"),
            question_text=q["question_text"], option_a=q["option_a"], option_b=q["option_b"],
            option_c=q["option_c"], option_d=q["option_d"], correct_answer=q["correct_answer"],
            explanation=q.get("explanation", ""), difficulty=q.get("difficulty", "Medium"),
            year=q.get("year", 2023), image_path=q.get("image_path"), marks=q.get("marks", 1),
        ))
    db.commit()

    # populate Topic table from imported questions
    subj_map = {s.name: s.id for s in db.query(Subject).all()}
    seen = set()
    for q in db.query(Question).all():
        key = (q.subject, q.topic)
        if key in seen or not q.topic:
            continue
        seen.add(key)
        subj_id = subj_map.get(q.subject)
        if subj_id:
            db.add(Topic(subject_id=subj_id, name=q.topic))
    db.commit()


def _populate_demo_history(db, user: User):
    """Give the demo account realistic-looking progress so the dashboard,
    performance page, history, and bookmarks all look complete immediately."""
    questions = db.query(Question).all()
    if not questions:
        return

    by_subject = {}
    for q in questions:
        by_subject.setdefault(q.subject, []).append(q)

    profile = db.query(Profile).filter(Profile.user_id == user.id).first()
    profile.onboarding_complete = True
    profile.examination = "UTME"
    profile.subjects = ["Mathematics", "English Language", "Physics", "Chemistry", "Biology"]
    profile.study_goal = "Improve my score"
    profile.daily_target = 20
    profile.weekly_goal_questions = 140

    rnd = random.Random(7)
    total_q = 0
    total_c = 0
    today = datetime.utcnow()

    # 14 practice sessions over the last 3 weeks
    subjects_cycle = ["Mathematics", "English Language", "Physics", "Chemistry", "Biology"]
    for i in range(14):
        subj = subjects_cycle[i % len(subjects_cycle)]
        pool = by_subject.get(subj) or questions
        n = rnd.randint(8, 20)
        picks = rnd.sample(pool, min(n, len(pool)))
        correct = 0
        session_date = today - timedelta(days=(20 - i), hours=rnd.randint(0, 10))
        s = PracticeSession(
            user_id=user.id, examination="UTME", subject=subj, topic=None,
            difficulty="Medium", feedback_mode="instant",
            total_questions=len(picks), started_at=session_date,
            completed_at=session_date + timedelta(minutes=rnd.randint(5, 25)),
            time_spent_seconds=rnd.randint(300, 1500), status="completed",
        )
        db.add(s)
        db.flush()
        for q in picks:
            is_correct = rnd.random() < 0.78
            if is_correct:
                selected_option = q.correct_answer
                correct += 1
            else:
                wrong_options = [option for option in "ABCD" if option != q.correct_answer]
                selected_option = rnd.choice(wrong_options)
            db.add(Answer(
                session_id=s.id, question_id=q.id,
                selected_option=selected_option,
                is_correct=is_correct, time_spent_seconds=rnd.randint(10, 60),
            ))
        s.correct_answers = correct
        total_q += len(picks)
        total_c += correct

    # a few bookmarks
    for q in rnd.sample(questions, min(6, len(questions))):
        db.add(Bookmark(user_id=user.id, question_id=q.id,
                         created_at=today - timedelta(days=rnd.randint(1, 10))))

    # mock exam attempts (3)
    mock_subjects = ["English Language", "Mathematics", "Physics", "Chemistry"]
    for i in range(3):
        picks = rnd.sample(questions, min(40, len(questions)))
        breakdown = {}
        correct = 0
        outcomes = []
        for q in picks:
            is_correct = rnd.random() < 0.75
            outcomes.append((q, is_correct))
            bucket = breakdown.setdefault(q.subject, {"correct": 0, "total": 0})
            bucket["total"] += 1
            if is_correct:
                bucket["correct"] += 1
                correct += 1
        attempt_date = today - timedelta(days=(15 - i * 5))
        a = ExamAttempt(
            user_id=user.id, examination="UTME", subjects=mock_subjects,
            total_questions=len(picks), correct_answers=correct,
            duration_minutes=120, time_used_seconds=rnd.randint(4800, 7100),
            started_at=attempt_date, completed_at=attempt_date + timedelta(minutes=110),
            status="completed", subject_breakdown=breakdown,
        )
        db.add(a)
        db.flush()
        for q, is_correct in outcomes:
            if is_correct:
                selected_option = q.correct_answer
            else:
                wrong_options = [option for option in "ABCD" if option != q.correct_answer]
                selected_option = rnd.choice(wrong_options)
            db.add(Answer(attempt_id=a.id, question_id=q.id,
                           selected_option=selected_option,
                           is_correct=is_correct))
        total_q += len(picks)
        total_c += correct

    profile.total_questions = total_q
    profile.total_correct = total_c
    profile.weekly_progress_questions = 95
    profile.streak_days = 12
    profile.last_practice_date = today.date().isoformat()
    db.commit()

    UserSubjectRepository(db).set_subjects(
        user.id, profile.subjects, required_names=["Mathematics", "English Language"])

    from app.services.study_plan_service import generate_default_plan
    from app.repositories.repo import StudyPlanRepository as _SPR
    generate_default_plan(user.id, profile.subjects)
    # give the demo account a bit of visible "today" progress so the
    # dashboard's Today's Study Plan widget looks complete immediately
    today_entry = _SPR(db).entry_for_date(user.id, today.date().isoformat())
    if today_entry and not today_entry.is_review:
        _SPR(db).record_progress(today_entry.id, min(8, today_entry.target_questions))

    db.add(Notification(user_id=user.id, title="Welcome to ExamPro!",
                         message="Your account is set up. Good luck with your preparation.",
                         icon="star", created_at=today - timedelta(days=12)))
    db.add(Notification(user_id=user.id, title="7-day study streak reached",
                         message="You've practiced for 7 days in a row. Keep it up!",
                         icon="flame", created_at=today - timedelta(days=5)))
    db.add(Notification(user_id=user.id, title="Mathematics score improved",
                         message="Your Mathematics accuracy improved by 8% this week.",
                         icon="trending-up", created_at=today - timedelta(days=2)))
    db.add(Notification(user_id=user.id, title="Mock exam completed",
                         message="You scored well in your latest UTME mock exam.",
                         icon="check-circle", created_at=today - timedelta(hours=6)))

    db.commit()

    ensure_achievement_rows(user.id)
    from app.services.achievement_service import evaluate_achievements
    evaluate_achievements(user.id)


def _repair_demo_history(db):
    """Repair demo rows created by older seed versions.

    Earlier versions generated the stored exam summary and individual answer
    rows with separate random draws. Recomputing the summaries from the
    persisted answers keeps the demo dashboard and answer-review screen in
    agreement without touching any non-demo account.
    """
    user = db.query(User).filter(User.email == DEMO_EMAIL).first()
    if not user:
        return

    profile = db.query(Profile).filter(Profile.user_id == user.id).first()
    total_questions = 0
    total_correct = 0

    for session in db.query(PracticeSession).filter(
            PracticeSession.user_id == user.id,
            PracticeSession.status == "completed").all():
        if session.answers:
            for answer in session.answers:
                answer.is_correct = bool(
                    answer.selected_option and answer.question and
                    answer.selected_option == answer.question.correct_answer)
            session.total_questions = len(session.answers)
            session.correct_answers = sum(bool(a.is_correct) for a in session.answers)
        total_questions += session.total_questions or 0
        total_correct += session.correct_answers or 0

    for attempt in db.query(ExamAttempt).filter(
            ExamAttempt.user_id == user.id,
            ExamAttempt.status == "completed").all():
        breakdown = {}
        if attempt.answers:
            for answer in attempt.answers:
                answer.is_correct = bool(
                    answer.selected_option and answer.question and
                    answer.selected_option == answer.question.correct_answer)
                bucket = breakdown.setdefault(
                    answer.question.subject, {"correct": 0, "total": 0})
                bucket["total"] += 1
                if answer.is_correct:
                    bucket["correct"] += 1
            attempt.total_questions = len(attempt.answers)
            attempt.correct_answers = sum(
                value["correct"] for value in breakdown.values())
            attempt.subject_breakdown = breakdown
        total_questions += attempt.total_questions or 0
        total_correct += attempt.correct_answers or 0

    if profile:
        profile.total_questions = total_questions
        profile.total_correct = total_correct
    db.commit()


def _seed_demo_account(db):
    existing = db.query(User).filter(User.email == DEMO_EMAIL).first()
    if existing:
        return
    user = User(full_name=DEMO_NAME, email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD))
    db.add(user)
    db.commit()
    db.refresh(user)
    db.add(Profile(user_id=user.id))
    db.add(Setting(user_id=user.id))
    db.commit()
    _populate_demo_history(db, user)


def _backfill_existing_users(db):
    """Requirement: existing accounts that completed onboarding before
    Mathematics/English were made mandatory must be safely upgraded —
    never wiped. Adds only the missing mandatory subjects; leaves every
    other subject choice, and all history/scores/bookmarks/attempts/
    achievements/streak/profile data, untouched."""
    for user in db.query(User).all():
        profile = db.query(Profile).filter(Profile.user_id == user.id).first()
        if profile and profile.onboarding_complete:
            ensure_mandatory_subjects(user.id)


def run_seed():
    db = get_session()
    _seed_reference_data(db)
    _seed_questions(db)
    _seed_demo_account(db)
    _repair_demo_history(db)
    _backfill_existing_users(db)
    db.close()
