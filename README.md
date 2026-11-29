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
- **Offline-first cloud sync** — SQLite remains the source of truth while
  offline; completed attempts/answers, practice sessions, bookmarks, and
  profile progress enter a transactional outbox and retry in a non-blocking
  background Qt worker when connectivity returns. Published questions and
  mock-exam settings download into the local bank for offline use.
- **React admin dashboard** in `admin/` for live Supabase-backed user,
  question, examination, and attempt management. Supabase configuration is
  required; the console never fabricates production records or metrics.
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
(under `~/.exampro/exampro.db`), applies additive sync migrations, seeds the
question bank, and creates a demo account:

- **Email:** `demo@exampro.local`
- **Password:** `Demo@12345`

The demo account comes pre-loaded with practice history, mock exam
attempts, bookmarks, a streak, and unlocked achievements, so the dashboard
and analytics look complete immediately. You can also register your own
brand-new account to see the full first-time onboarding experience.

## ☁️ Supabase desktop sync

The cloud bridge is optional. If the variables below are absent, the
student app remains a fully local/offline application and continues to keep
all pending cloud changes in SQLite. For a source checkout, copy
`desktop.env.example` to `desktop.env` and fill in the values; the desktop
loads that ignored local file automatically. You can also set the variables
in the process environment before launching:

```bash
EXAMPRO_SUPABASE_URL=https://YOUR_PROJECT.supabase.co
EXAMPRO_SUPABASE_ANON_KEY=your-public-anon-key
# or EXAMPRO_SUPABASE_PUBLISHABLE_KEY=sb_publishable_your-key
```

Run all six migrations in order. The lines below are **local file paths, not SQL**:

```text
supabase/migrations/001_admin_foundation.sql
supabase/migrations/002_desktop_sync.sql
supabase/migrations/003_live_exam_progress.sql
supabase/migrations/004_admin_notifications.sql
supabase/migrations/005_protect_admin_account_controls.sql
supabase/migrations/006_admin_realtime_catalog.sql
```

In the Supabase dashboard, open **SQL Editor → New query**, open each file
from this repository, copy its entire contents into the editor, and run the
queries in order. Do not paste the paths themselves (`supabase/migrations/...`)
into the SQL editor. Alternatively, from a terminal with the Supabase CLI
linked to the project, run `supabase db push` from the repository root.

Create/promote the admin user described in `admin/README.md`, then let
students register/sign in with the same email and password in the desktop
app. The password is used only for the short-lived Supabase Auth request;
ExamPro never uploads the local bcrypt hash. A Supabase Auth UUID is linked
to the local user, and the app persists only Auth refresh/access tokens in
Qt settings.

Sync behavior:

1. A started or completed mock exam, practice result, answer set, bookmark,
   or profile change is written to local SQLite and its `sync_outbox` event.
2. In-progress mock-exam snapshots include answered count and timer progress,
   so the admin console can show active students before submission.
3. The UI stays responsive while `SyncWorker` pulls published questions,
   mock-exam configuration, and admin notifications while uploading pending events.
4. Retries use stable client keys and the SQL RPCs in migrations 002 and 003,
   so a timeout after a successful upload cannot create a duplicate attempt.
5. Admin messages are delivered to each student's local notification inbox
   and remain available offline after the next successful pull.
6. Active mock examinations created in the admin console are synced into the
   desktop mock-exam selection, including custom examination codes and their
   duration, question count, and scoring rules. Unpublishing a question or
   deactivating a mock exam in the admin console is mirrored into the local
   bank on the next sync, so removed content stops appearing in practice and
   mock exams; re-publishing restores it.
7. Admin-controlled profile status is mirrored to the desktop app; suspended
   or pending accounts are locked after the next authenticated sync. The
   examination and progress students choose during onboarding are uploaded
   too, so the admin directory shows them without an admin edit.
8. The header shows a quiet sync state; the local question bank, history, and
   active mock-exam resume state remain usable if Supabase is unavailable. The
   durable outbox uploads the latest active snapshot when connectivity returns.
9. Passwords stay converged across both apps: changing or resetting a password
   in the desktop app updates Supabase Auth as well, a password set through
   the admin console's recovery email is accepted at the next desktop sign-in,
   and a locally changed password is pushed to Auth at the next successful
   link — so students keep signing in with the same email and password
   everywhere.

The packaged desktop build includes the configured public project URL and
publishable key, so users do not need to edit the executable. A nearby
`desktop.env` or process environment variables can override that public
configuration for another project. Never put a service-role key in the
executable, desktop environment, or React bundle.

## 📦 Windows installer

The Windows build includes both a portable executable and a normal setup
wizard. The installer creates Start-menu and desktop shortcuts, installs
ExamPro under the current user's Windows programs directory, and registers a
standard uninstaller. It does not require Python or administrator access.

To build locally on Windows, install Python, PyInstaller, and Inno Setup, then
run:

```powershell
python -m pip install -r requirements.txt pyinstaller
pyinstaller packaging/ExamPro.spec --clean --noconfirm
iscc packaging/ExamPro.iss
```

The setup file is created at `dist/installer/ExamPro-Setup.exe`. The portable
executable remains available at `dist/ExamPro.exe`.

The packaged application includes the question bank, branding assets, and
QtAwesome fonts. Each student's SQLite database is stored separately in their
user profile under `~/.exampro`, so installing or upgrading ExamPro does not
replace their data.

GitHub Actions builds both artifacts on pushes to an `arena/**` branch, manual
runs, and version tags such as `v1.0.0`. For the most reliable download, use
the direct `ExamPro-Setup.exe` asset from a GitHub Release instead of the
outer ZIP generated for an Actions artifact. The release also includes the
portable EXE and `SHA256SUMS.txt`, and tagged builds verify the downloaded
assets before publishing them.

If you use an Actions artifact, download it completely before extracting it.
The installer itself is an `.exe` and should be run directly after extraction;
it does not need to be extracted a second time.

### Windows code signing

The workflow supports signing both the desktop executable and the installer
with a trusted Authenticode certificate. To enable it, obtain a Windows code-
signing certificate from a trusted certificate authority, export it as a PFX,
and add these GitHub Actions repository secrets:

- `WINDOWS_CERTIFICATE_BASE64` — the Base64-encoded PFX file.
- `WINDOWS_CERTIFICATE_PASSWORD` — the PFX password.

The workflow uses SHA-256 signatures and a trusted timestamp server, removes
the temporary PFX file after signing, and requires signing secrets on tagged
builds. Branch builds remain available as unsigned test artifacts when the
secrets are not configured.

Code signing identifies the publisher and improves Windows reputation over
time, but SmartScreen warnings can still appear for a new publisher until
reputation is established. Never commit the PFX file or its password.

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
│   │                             #   sync client/worker, stats, achievements)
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
├── supabase/migrations/         # Supabase schema, RLS, and sync RPCs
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
  text; the cloud payload serializer has an allow-list and excludes
  `password_hash` entirely.
- Supabase calls use only the public anon key and run off the Qt UI thread;
  no service-role credential belongs in the desktop build.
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
