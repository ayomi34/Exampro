# ExamPro Admin Dashboard

The admin console is a React/Vite application for managing ExamPro's Supabase-backed workspace. It is intentionally separate from the PySide6 student desktop application.

## Run locally

```bash
cd admin
npm install
cp .env.example .env.local
# fill VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY when Supabase is ready
npm run dev
```

Without Supabase environment variables, the dashboard opens in a safe demo mode so the UI can be reviewed without credentials. With the variables configured, it signs administrators in through Supabase Auth and reads the protected tables.

## Supabase setup

1. Create a Supabase project.
2. Run `supabase/migrations/001_admin_foundation.sql`.
3. Create an administrator in Supabase Auth.
4. Promote that user's row in `public.profiles` to `role = 'admin'`.
5. Add the project URL and anon key to `admin/.env.local`.

Never put a Supabase service-role key in this React application. Privileged operations belong in protected server routes or Supabase Edge Functions.

## Current dashboard areas

- Overview metrics, activity chart, exam health, and admin checklist
- Student directory with search and status filters
- Question bank with search, filters, and create/edit form
- Mock-exam configuration summary
- Exam-attempt monitoring
- Supabase connection and security setup guidance

The desktop sync service will consume the same Supabase schema in the next integration phase. Local SQLite remains the offline source for the student app.
