# ExamPro Admin Dashboard

The admin console is a React/Vite application for managing ExamPro's Supabase-backed workspace. It is intentionally separate from the PySide6 student desktop application.

## Responsive layout

The console is optimised for both desktop and mobile:

- **Desktop** keeps the persistent sidebar navigation with the full section list.
- **Mobile and small tablets** (≤860px, covering phones in every orientation and 768–834px portrait tablets) hide the sidebar and switch to a fixed bottom navigation bar with the four day-to-day sections (Overview, Users, Questions, Exams) plus a **More** sheet holding Attempts, Notifications, Settings, and Sign out. Forms, modals, tables, and touch targets are adapted for small screens.

## Run locally

```bash
cd admin
npm install
cp .env.example .env.local
# fill VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY when Supabase is ready
npm run dev
```

Supabase configuration is required. Without the environment variables, the dashboard shows a configuration screen and never fabricates records or metrics. With the variables configured, it signs administrators in through Supabase Auth and reads the protected tables.

## Supabase setup

1. Create a Supabase project.
2. In Supabase **SQL Editor**, open the local file
   `supabase/migrations/001_admin_foundation.sql`, copy its entire contents,
   paste them into a new query, and run it. The file path is not SQL.
3. Repeat with `supabase/migrations/002_desktop_sync.sql` to add idempotent
   desktop attempt/answer ingestion, practice history, bookmarks, study
   progress, and profile progress storage.
4. Run `supabase/migrations/003_live_exam_progress.sql` to add live in-progress
   mock-exam snapshots and realtime updates for the admin panel.
5. Run `supabase/migrations/004_admin_notifications.sql` to enable admin-authored
   messages for individual students or all active students.
6. Run `supabase/migrations/005_protect_admin_account_controls.sql` to prevent
   an administrator/editor from changing their own role or account status
   through direct API calls.
7. Run `supabase/migrations/006_admin_realtime_catalog.sql` so the dashboard's
   live refresh covers profiles, questions, and mock exams (including new
   student sign-ups) in addition to attempts and notifications.
8. Alternatively, from the repository root with the Supabase CLI linked to the
   project, run `supabase db push`.
9. Create an administrator in Supabase Auth.
10. Promote that user's row in `public.profiles` to `role = 'admin'`.
11. Add the project URL and browser-safe key to `admin/.env.local` using
    `VITE_SUPABASE_URL` and either `VITE_SUPABASE_ANON_KEY` or
    `VITE_SUPABASE_PUBLISHABLE_KEY`.
12. For a hosted deployment, add those same `VITE_` variables in the hosting
    provider's environment settings for the deployed admin project, then
    rebuild. A local `.env.local` file is ignored and is not deployed.

Never put a Supabase service-role key in this React application. Privileged operations belong in protected server routes or Supabase Edge Functions.

## Current dashboard areas

- Overview metrics, activity chart, exam health, and admin checklist
- Student directory with search, profile management, role/status controls, and password-reset email actions
- Question bank with search, filters, create/edit form, and CSV/JSON bulk import
- Mock-exam configuration management synchronized with the desktop app
- Exam-attempt monitoring with profile-name relationships and live in-progress progress
- Notification composer for individual students or all active students, with send history
- Supabase connection and security status

### Bulk question import

Open **Question bank** and choose **CSV template** to download a ready-to-fill file, or choose **Import questions** to upload a CSV or JSON file. Required fields are `examination`, `subject`, `question_text`, `option_a`, `option_b`, `option_c`, `option_d`, and `correct_answer`. Optional fields are `legacy_id`, `topic`, `explanation`, `difficulty`, `year`, `marks`, and `is_active`. The importer validates every row before writing, accepts common aliases such as `question`, `option_1`, and `correct`, and inserts the validated batch using the signed-in admin/editor account. Existing rows are not overwritten; a duplicate `legacy_id` is reported as an import error.

The desktop sync service consumes the same Supabase schema. Local SQLite remains the offline source for the student app, while the admin console is the shared online source for published content, configuration, live mock-exam progress, and student notifications. Active mock exams created here—including custom examination codes—appear in the desktop mock-exam selection after the next authenticated sync. The attempts and notification views refresh from Supabase Realtime when remote records change; the desktop inbox pulls messages in the background and retains them offline.
