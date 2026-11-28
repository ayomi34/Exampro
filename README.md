# ExamPro — WAEC • NECO • UTME Practice Platform

A premium, native desktop examination-practice application built with
**Python 3.11+** and **PySide6**. Students can register, complete a guided
onboarding flow, practice questions with instant or end-of-set feedback, sit
full timed mock examinations, review detailed results, track performance
analytics, manage bookmarks, follow a personalized study plan, and more —
all backed by a local SQLite database.

## ✨ Features

- **Authentication** — Register, login, logout, forgot-password, all backed
  by bcrypt-hashed passwords stored in SQLite.
- **Onboarding wizard** — 6-step guided setup (examination, subjects, study
  goal, daily target) shown once per account, restartable from Settings.
- **Dashboard** — Live stat cards, a "Continue Learning" hero card with
  weekly-goal progress, and exam shortcut cards (WAEC / NECO / UTME).
- **Practice mode** — Filter by examination, subject, topic, and difficulty;
  instant or end-of-set feedback; bookmark and report questions; keyboard
  friendly.
- **Mock examinations** — Full-screen timed CBT-style exam with a live
  countdown, a question navigator (answered / marked / unanswered states),
  mark-for-review, and a submit-confirmation dialog.
- **Results & review** — Animated circular score gauge, subject-by-subject
  breakdown chart, and a full answer-by-answer review screen.
- **Subjects catalogue** — Categorized (Science, Commercial, Arts,
  Languages) subject cards with per-subject progress.
- **Performance analytics** — Score-over-time and daily-activity charts,
  subject performance chart, streaks, accuracy, and study time — all
  rendered with lightweight custom-painted Qt charts (no external chart
  dependency required).
- **Bookmarks, History, Leaderboard, Study Plan, Notifications,
  Achievements, Profile, Settings** — all functional and backed by the
  local database.
- **Light & Dark themes**, collapsible sidebar, toast notifications,
  confirmation dialogs, and empty states throughout.
- **React admin dashboard** in `admin/` for Supabase-backed user, question,
  examination, and attempt management, with a safe demo mode before the
  Supabase project is connected.
- **Demo account** pre-populated with realistic progress so the app looks
  complete on first run.

## 🖥 Requirements

- Python 3.11 or newer
- Windows, macOS, or Linux (built with PySide6 — runs natively, no browser)

## 🚀 Getting started

```bash
# 1. (Recommended) create a virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app
python main.py
```

On first launch the app automatically creates its local SQLite database
(under `~/.exampro/exampro.db`), seeds the question bank, and creates a demo
account:

- **Email:** `demo@exampro.local`
- **Password:** `Demo@12345`

The demo account comes pre-loaded with practice history, mock exam
attempts, bookmarks, a streak, and unlocked achievements, so the dashboard
and analytics look complete immediately. You can also register your own
brand-new account to see the full first-time onboarding experience.

## 📦 Windows executable

A Windows build is defined in `packaging/ExamPro.spec` and is produced by
GitHub Actions on a Windows runner. To build it locally on Windows:

```powershell
python -m pip install -r requirements.txt pyinstaller
pyinstaller packaging/ExamPro.spec --clean --noconfirm
```

The executable is created at `dist/ExamPro.exe`. The packaged application
includes the question bank, branding assets, and QtAwesome fonts; each
student's SQLite database is still stored in their user profile under
`~/.exampro`, so upgrading the executable does not replace their data.

To create a downloadable build from GitHub, run the **Build Windows
executable** workflow manually or push a version tag such as `v1.0.0`. The
workflow publishes an `ExamPro-Windows` artifact. GitHub supplies the outer
ZIP automatically; extract it once to get `ExamPro.exe`.

## 🗂 Project structure

```
exampro/
├── main.py                     # Entry point
├── app/
│   ├── config.py                # App-wide constants & paths
│   ├── state.py                 # In-memory session state (current user, theme)
│   ├── database/                # Engine/session + first-run seeding
│   ├── models/                  # SQLAlchemy ORM models
│   ├── repositories/            # Data-access layer
│   ├── services/                # Business logic (auth, practice, exams,
│   │                             #   stats, achievements, settings, search)
│   ├── utils/                   # Icons (qtawesome) & formatting helpers
│   └── ui/
│       ├── components/          # Reusable widgets: Sidebar, Header, Card,
│       │                         #   StatCard, ExamCard, SubjectCard, Toast,
│       │                         #   Modal, Avatar, charts (ring/bar/line)
│       ├── auth/                # Welcome, Login, Register, Forgot Password
│       ├── onboarding/          # Multi-step onboarding wizard
│       ├── dashboard/           # Overview dashboard
│       ├── practice/            # Practice setup + question interface
│       ├── mock_exam/           # Intro, full exam UI, results
│       ├── subjects/            # Subjects catalogue
│       ├── performance/         # Analytics & charts
│       ├── bookmarks/           # Saved questions
│       ├── history/             # Session/exam history + answer review
│       ├── leaderboard/         # Weekly/Monthly/All-time rankings
│       ├── study_plan/          # Weekly planner
│       ├── notifications/       # In-app notification center
│       ├── profile/             # Profile summary
│       ├── settings/            # Appearance/Practice/Notifications/Data/Account
│       └── main_window.py       # App shell & routing
├── admin/                       # React/Vite Supabase admin dashboard
├── supabase/migrations/         # Supabase schema and security policies
├── styles/theme.py              # Brand palette + generated QSS stylesheet
├── data/sample_data/
│   ├── questions.json           # Sample question bank (generated)
│   └── generate_questions.py    # Script that produced questions.json
└── requirements.txt
```

## 🎨 Brand

- **Primary:** Navy Blue `#0B1F3A` / Deep Navy `#071426`
- **Accent:** Orange `#F97316` / Light Orange `#FF8A3D`
- **Surfaces:** White `#FFFFFF`, Background `#F5F7FA`
- **Text:** `#172033` (primary), `#667085` (muted), `#E4E7EC` (borders)
- **Dark mode:** Background `#071426`, Cards `#0D2038`, same orange accent

## 📚 Question bank

Sample questions are stored in `data/sample_data/questions.json` and
imported into SQLite on first run. They are original practice questions
(not reproductions of copyrighted past questions) covering Mathematics,
English Language, Biology, Chemistry, Physics, Economics, Government,
Literature-in-English, Accounting, Commerce, Agricultural Science, CRS,
History, and the three major Nigerian languages, across WAEC, NECO, and
UTME. The `Question` model (`app/models/models.py`) is intentionally
structured so a much larger bank (thousands of questions) can later be
imported the same way — see `generate_questions.py` for the format, or
extend `app/database/seed.py::_seed_questions` to import from CSV as well.

## 🔐 Security

- Passwords are hashed with **bcrypt** — never stored or logged in plain
  text.
- Unhandled errors are caught, logged to `~/.exampro/exampro.log`, and
  shown to the user as a friendly dialog — no raw tracebacks are ever
  displayed.

## ⌨️ Keyboard & accessibility

- Tab / Shift+Tab move focus through all interactive controls.
- All buttons and inputs have visible focus and hover states.
- Tooltips are provided on icon-only buttons.
- Color choices maintain strong contrast against both light and dark
  backgrounds.

## 🧩 Extending

- **More questions:** add entries to `data/sample_data/questions.json`
  (or write a CSV importer following the same field names) and delete
  `~/.exampro/exampro.db` to force a reseed, or add an in-app importer that
  calls `Question(...)` rows through `app/repositories/repo.py`.
- **New pages:** follow the pattern in `app/ui/<section>/` — a `QWidget`
  subclass with a `refresh(user_id)` method — then register it in
  `app/ui/main_window.py`'s `_build_app_shell` and `_refresh_page`.

---

Built as a demonstration commercial-grade desktop education product. All
question content is original sample material created for practice
purposes.
