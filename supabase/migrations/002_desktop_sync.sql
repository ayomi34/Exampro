-- ExamPro desktop sync contract.
-- Run after 001_admin_foundation.sql.
-- The desktop app authenticates with a Supabase Auth access/refresh token and
-- the public anon key.  No local bcrypt password hash is ever sent here.

create extension if not exists pgcrypto;

-- Stable client keys make a retry of the same local attempt an upsert rather
-- than a second attempt.  Existing admin-created rows keep working because
-- the new columns are nullable.
alter table public.exam_attempts
  add column if not exists client_attempt_id text,
  add column if not exists subjects jsonb not null default '[]'::jsonb,
  add column if not exists duration_minutes integer not null default 0,
  add column if not exists time_used_seconds integer not null default 0,
  add column if not exists negative_marks numeric(10, 4) not null default 0,
  add column if not exists subject_breakdown jsonb not null default '{}'::jsonb,
  add column if not exists scoring_rules jsonb not null default '{}'::jsonb,
  add column if not exists timing_rules jsonb not null default '{}'::jsonb,
  add column if not exists updated_at timestamptz not null default timezone('utc', now());

-- PostgreSQL unique indexes already allow multiple NULL values, so keep
-- this index non-partial; that lets ON CONFLICT(client_attempt_id) infer it.
drop index if exists public.exam_attempts_client_attempt_idx;
create unique index exam_attempts_client_attempt_idx
  on public.exam_attempts(client_attempt_id);

create table if not exists public.exam_answers (
  id uuid primary key default gen_random_uuid(),
  attempt_id uuid not null references public.exam_attempts(id) on delete cascade,
  question_id uuid references public.questions(id) on delete set null,
  legacy_question_id integer,
  client_answer_key text not null,
  selected_option char(1),
  is_correct boolean not null default false,
  marked_for_review boolean not null default false,
  time_spent_seconds integer not null default 0,
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now()),
  unique (attempt_id, client_answer_key)
);

create table if not exists public.practice_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  client_session_id text not null unique,
  examination text,
  subject text,
  topic text,
  difficulty text,
  feedback_mode text,
  total_questions integer not null default 0,
  correct_answers integer not null default 0,
  time_spent_seconds integer not null default 0,
  status text not null default 'completed',
  started_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now())
);

create table if not exists public.practice_answers (
  id uuid primary key default gen_random_uuid(),
  practice_session_id uuid not null references public.practice_sessions(id) on delete cascade,
  question_id uuid references public.questions(id) on delete set null,
  legacy_question_id integer,
  client_answer_key text not null,
  selected_option char(1),
  is_correct boolean not null default false,
  marked_for_review boolean not null default false,
  time_spent_seconds integer not null default 0,
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now()),
  unique (practice_session_id, client_answer_key)
);

create table if not exists public.bookmarks (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  client_key text not null,
  question_id uuid references public.questions(id) on delete set null,
  legacy_question_id integer,
  created_at timestamptz not null default timezone('utc', now()),
  unique (user_id, client_key)
);

-- Profile progress is a cloud snapshot, not a second password-bearing user
-- table.  Admins can read it; only the owning Auth user can upsert it.
create table if not exists public.student_progress (
  user_id uuid primary key references auth.users(id) on delete cascade,
  profile jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default timezone('utc', now())
);

create table if not exists public.study_progress (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  client_entry_key text not null,
  study_date date,
  subject text,
  is_review boolean not null default false,
  target_questions integer not null default 0,
  completed_questions integer not null default 0,
  status text,
  completed_at timestamptz,
  updated_at timestamptz not null default timezone('utc', now()),
  unique (user_id, client_entry_key)
);

create index if not exists exam_answers_attempt_idx on public.exam_answers(attempt_id);
create index if not exists practice_sessions_user_idx on public.practice_sessions(user_id);
create index if not exists practice_answers_session_idx on public.practice_answers(practice_session_id);
create index if not exists bookmarks_user_idx on public.bookmarks(user_id);
create index if not exists student_progress_updated_idx on public.student_progress(updated_at desc);
create index if not exists study_progress_user_idx on public.study_progress(user_id, study_date);

alter table public.exam_answers enable row level security;
alter table public.practice_sessions enable row level security;
alter table public.practice_answers enable row level security;
alter table public.bookmarks enable row level security;
alter table public.student_progress enable row level security;
alter table public.study_progress enable row level security;

-- The RPCs below run as security-definer functions and validate auth.uid()
-- before writing.  These policies still protect direct PostgREST access.
drop policy if exists exam_answers_owner_read on public.exam_answers;
create policy exam_answers_owner_read on public.exam_answers for select
using (exists (select 1 from public.exam_attempts a
              where a.id = attempt_id and
                    (a.user_id = auth.uid() or public.is_admin_or_editor())));

drop policy if exists practice_sessions_owner_all on public.practice_sessions;
create policy practice_sessions_owner_all on public.practice_sessions for all
using (user_id = auth.uid() or public.is_admin_or_editor())
with check (user_id = auth.uid() or public.is_admin_or_editor());

drop policy if exists practice_answers_owner_all on public.practice_answers;
create policy practice_answers_owner_all on public.practice_answers for all
using (exists (select 1 from public.practice_sessions s
              where s.id = practice_session_id and
                    (s.user_id = auth.uid() or public.is_admin_or_editor())))
with check (exists (select 1 from public.practice_sessions s
                   where s.id = practice_session_id and
                         (s.user_id = auth.uid() or public.is_admin_or_editor())));

drop policy if exists bookmarks_owner_all on public.bookmarks;
create policy bookmarks_owner_all on public.bookmarks for all
using (user_id = auth.uid() or public.is_admin_or_editor())
with check (user_id = auth.uid() or public.is_admin_or_editor());

drop policy if exists student_progress_owner_read on public.student_progress;
create policy student_progress_owner_read on public.student_progress for select
using (user_id = auth.uid() or public.is_admin_or_editor());

drop policy if exists student_progress_owner_insert on public.student_progress;
create policy student_progress_owner_insert on public.student_progress for insert
with check (user_id = auth.uid());

drop policy if exists student_progress_owner_update on public.student_progress;
create policy student_progress_owner_update on public.student_progress for update
using (user_id = auth.uid()) with check (user_id = auth.uid());

drop policy if exists study_progress_owner_all on public.study_progress;
create policy study_progress_owner_all on public.study_progress for all
using (user_id = auth.uid() or public.is_admin_or_editor())
with check (user_id = auth.uid() or public.is_admin_or_editor());

-- Authenticated desktop writes are funneled through these functions so the
-- attempt and all answers are idempotent together.  The client key is the
-- local event's stable entity key, not a random request UUID.
create or replace function public.ingest_exam_attempt(p_attempt jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
  v_attempt_id uuid;
  v_client_attempt_id text;
  v_answer jsonb;
  v_answer_key text;
begin
  if auth.uid() is null then
    raise exception 'Authentication is required';
  end if;

  v_client_attempt_id := nullif(p_attempt ->> 'client_attempt_id', '');
  if v_client_attempt_id is null then
    raise exception 'client_attempt_id is required';
  end if;

  insert into public.exam_attempts (
    user_id, client_attempt_id, examination, subjects, total_questions,
    correct_answers, score, max_score, duration_minutes, time_used_seconds,
    negative_marks, status, timed_out, started_at, submitted_at,
    subject_breakdown, scoring_rules, timing_rules
  ) values (
    auth.uid(), v_client_attempt_id, p_attempt ->> 'examination',
    coalesce(p_attempt -> 'subjects', '[]'::jsonb),
    coalesce((p_attempt ->> 'total_questions')::integer, 0),
    coalesce((p_attempt ->> 'correct_answers')::integer, 0),
    coalesce((p_attempt ->> 'score')::numeric, 0),
    coalesce((p_attempt ->> 'max_score')::numeric, 0),
    coalesce((p_attempt ->> 'duration_minutes')::integer, 0),
    coalesce((p_attempt ->> 'time_used_seconds')::integer, 0),
    coalesce((p_attempt ->> 'negative_marks')::numeric, 0),
    coalesce(p_attempt ->> 'status', 'completed'),
    coalesce((p_attempt ->> 'timed_out')::boolean, false),
    nullif(p_attempt ->> 'started_at', '')::timestamptz,
    nullif(p_attempt ->> 'completed_at', '')::timestamptz,
    coalesce(p_attempt -> 'subject_breakdown', '{}'::jsonb),
    coalesce(p_attempt -> 'scoring_rules', '{}'::jsonb),
    coalesce(p_attempt -> 'timing_rules', '{}'::jsonb)
  )
  on conflict (client_attempt_id) do update set
    examination = excluded.examination,
    subjects = excluded.subjects,
    total_questions = excluded.total_questions,
    correct_answers = excluded.correct_answers,
    score = excluded.score,
    max_score = excluded.max_score,
    duration_minutes = excluded.duration_minutes,
    time_used_seconds = excluded.time_used_seconds,
    negative_marks = excluded.negative_marks,
    status = excluded.status,
    timed_out = excluded.timed_out,
    started_at = excluded.started_at,
    submitted_at = excluded.submitted_at,
    subject_breakdown = excluded.subject_breakdown,
    scoring_rules = excluded.scoring_rules,
    timing_rules = excluded.timing_rules,
    updated_at = timezone('utc', now())
  where public.exam_attempts.user_id = auth.uid()
  returning id into v_attempt_id;

  if v_attempt_id is null then
    raise exception 'Attempt key belongs to another user';
  end if;

  for v_answer in select value from jsonb_array_elements(
    coalesce(p_attempt -> 'answers', '[]'::jsonb)
  ) loop
    v_answer_key := coalesce(
      v_answer ->> 'local_answer_id',
      v_answer ->> 'local_question_id',
      gen_random_uuid()::text
    );
    insert into public.exam_answers (
      attempt_id, question_id, legacy_question_id, client_answer_key,
      selected_option, is_correct, marked_for_review, time_spent_seconds
    ) values (
      v_attempt_id,
      nullif(v_answer ->> 'remote_question_id', '')::uuid,
      nullif(v_answer ->> 'local_question_id', '')::integer,
      v_answer_key,
      nullif(v_answer ->> 'selected_option', ''),
      coalesce((v_answer ->> 'is_correct')::boolean, false),
      coalesce((v_answer ->> 'marked_for_review')::boolean, false),
      coalesce((v_answer ->> 'time_spent_seconds')::integer, 0)
    )
    on conflict (attempt_id, client_answer_key) do update set
      question_id = excluded.question_id,
      legacy_question_id = excluded.legacy_question_id,
      selected_option = excluded.selected_option,
      is_correct = excluded.is_correct,
      marked_for_review = excluded.marked_for_review,
      time_spent_seconds = excluded.time_spent_seconds,
      updated_at = timezone('utc', now());
  end loop;

  return jsonb_build_object(
    'id', v_attempt_id,
    'client_attempt_id', v_client_attempt_id
  );
end;
$$;

grant execute on function public.ingest_exam_attempt(jsonb) to authenticated;

create or replace function public.ingest_practice_session(p_session jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
  v_session_id uuid;
  v_client_session_id text;
  v_answer jsonb;
  v_answer_key text;
begin
  if auth.uid() is null then
    raise exception 'Authentication is required';
  end if;

  v_client_session_id := nullif(p_session ->> 'client_session_id', '');
  if v_client_session_id is null then
    raise exception 'client_session_id is required';
  end if;

  insert into public.practice_sessions (
    user_id, client_session_id, examination, subject, topic, difficulty,
    feedback_mode, total_questions, correct_answers, time_spent_seconds,
    status, started_at, completed_at
  ) values (
    auth.uid(), v_client_session_id, p_session ->> 'examination',
    p_session ->> 'subject', p_session ->> 'topic', p_session ->> 'difficulty',
    p_session ->> 'feedback_mode',
    coalesce((p_session ->> 'total_questions')::integer, 0),
    coalesce((p_session ->> 'correct_answers')::integer, 0),
    coalesce((p_session ->> 'time_spent_seconds')::integer, 0),
    coalesce(p_session ->> 'status', 'completed'),
    nullif(p_session ->> 'started_at', '')::timestamptz,
    nullif(p_session ->> 'completed_at', '')::timestamptz
  )
  on conflict (client_session_id) do update set
    examination = excluded.examination,
    subject = excluded.subject,
    topic = excluded.topic,
    difficulty = excluded.difficulty,
    feedback_mode = excluded.feedback_mode,
    total_questions = excluded.total_questions,
    correct_answers = excluded.correct_answers,
    time_spent_seconds = excluded.time_spent_seconds,
    status = excluded.status,
    started_at = excluded.started_at,
    completed_at = excluded.completed_at,
    updated_at = timezone('utc', now())
  where public.practice_sessions.user_id = auth.uid()
  returning id into v_session_id;

  if v_session_id is null then
    raise exception 'Practice session key belongs to another user';
  end if;

  for v_answer in select value from jsonb_array_elements(
    coalesce(p_session -> 'answers', '[]'::jsonb)
  ) loop
    v_answer_key := coalesce(
      v_answer ->> 'local_answer_id',
      v_answer ->> 'local_question_id',
      gen_random_uuid()::text
    );
    insert into public.practice_answers (
      practice_session_id, question_id, legacy_question_id, client_answer_key,
      selected_option, is_correct, marked_for_review, time_spent_seconds
    ) values (
      v_session_id,
      nullif(v_answer ->> 'remote_question_id', '')::uuid,
      nullif(v_answer ->> 'local_question_id', '')::integer,
      v_answer_key,
      nullif(v_answer ->> 'selected_option', ''),
      coalesce((v_answer ->> 'is_correct')::boolean, false),
      coalesce((v_answer ->> 'marked_for_review')::boolean, false),
      coalesce((v_answer ->> 'time_spent_seconds')::integer, 0)
    )
    on conflict (practice_session_id, client_answer_key) do update set
      question_id = excluded.question_id,
      legacy_question_id = excluded.legacy_question_id,
      selected_option = excluded.selected_option,
      is_correct = excluded.is_correct,
      marked_for_review = excluded.marked_for_review,
      time_spent_seconds = excluded.time_spent_seconds,
      updated_at = timezone('utc', now());
  end loop;

  return jsonb_build_object(
    'id', v_session_id,
    'client_session_id', v_client_session_id
  );
end;
$$;

grant execute on function public.ingest_practice_session(jsonb) to authenticated;

-- Keep the generic timestamps current for REST bookmark/progress updates.
drop trigger if exists exam_attempts_set_updated_at on public.exam_attempts;
create trigger exam_attempts_set_updated_at before update on public.exam_attempts
for each row execute procedure public.set_updated_at();

drop trigger if exists practice_sessions_set_updated_at on public.practice_sessions;
create trigger practice_sessions_set_updated_at before update on public.practice_sessions
for each row execute procedure public.set_updated_at();

drop trigger if exists student_progress_set_updated_at on public.student_progress;
create trigger student_progress_set_updated_at before update on public.student_progress
for each row execute procedure public.set_updated_at();

drop trigger if exists study_progress_set_updated_at on public.study_progress;
create trigger study_progress_set_updated_at before update on public.study_progress
for each row execute procedure public.set_updated_at();
