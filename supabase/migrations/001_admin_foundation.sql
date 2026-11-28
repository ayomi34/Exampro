-- ExamPro admin foundation for Supabase.
-- Run this migration in the Supabase SQL editor or through the Supabase CLI.
-- The desktop app must use the anon key only; never ship the service-role key.

create extension if not exists pgcrypto;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  email text not null,
  full_name text not null default '',
  role text not null default 'student' check (role in ('admin', 'editor', 'student')),
  status text not null default 'active' check (status in ('active', 'suspended', 'pending')),
  examination text,
  avatar_seed text,
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now())
);

create table if not exists public.questions (
  id uuid primary key default gen_random_uuid(),
  legacy_id integer unique,
  examination text not null,
  subject text not null,
  topic text,
  question_text text not null,
  option_a text not null,
  option_b text not null,
  option_c text not null,
  option_d text not null,
  correct_answer char(1) not null check (correct_answer in ('A', 'B', 'C', 'D')),
  explanation text,
  difficulty text not null default 'Medium',
  year integer,
  marks numeric(8, 2) not null default 1,
  is_active boolean not null default true,
  created_by uuid references auth.users(id),
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now()),
  deleted_at timestamptz
);

create table if not exists public.mock_exams (
  id uuid primary key default gen_random_uuid(),
  code text unique not null,
  name text not null,
  duration_minutes integer not null default 60,
  question_count integer not null default 0,
  negative_marking boolean not null default false,
  negative_mark_ratio numeric(8, 4) not null default 0,
  is_active boolean not null default true,
  updated_at timestamptz not null default timezone('utc', now())
);

create table if not exists public.exam_attempts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  examination text not null,
  total_questions integer not null default 0,
  correct_answers integer not null default 0,
  score numeric(10, 4) not null default 0,
  max_score numeric(10, 4) not null default 0,
  status text not null default 'completed',
  timed_out boolean not null default false,
  started_at timestamptz,
  submitted_at timestamptz,
  created_at timestamptz not null default timezone('utc', now())
);

create index if not exists questions_updated_at_idx on public.questions(updated_at);
create index if not exists questions_active_idx on public.questions(is_active) where is_active = true;
create index if not exists attempts_user_idx on public.exam_attempts(user_id);
create index if not exists attempts_created_at_idx on public.exam_attempts(created_at desc);

create or replace function public.set_updated_at()
returns trigger
language plpgsql
security invoker
as $$
begin
  new.updated_at = timezone('utc', now());
  return new;
end;
$$;

drop trigger if exists profiles_set_updated_at on public.profiles;
create trigger profiles_set_updated_at before update on public.profiles
for each row execute procedure public.set_updated_at();

drop trigger if exists questions_set_updated_at on public.questions;
create trigger questions_set_updated_at before update on public.questions
for each row execute procedure public.set_updated_at();

drop trigger if exists mock_exams_set_updated_at on public.mock_exams;
create trigger mock_exams_set_updated_at before update on public.mock_exams
for each row execute procedure public.set_updated_at();

-- SECURITY DEFINER avoids recursive RLS checks when policies ask whether the
-- current user is an administrator. The function itself never accepts a role
-- from the browser.
create or replace function public.is_admin_or_editor()
returns boolean
language sql
security definer
set search_path = public
stable
as $$
  select exists (
    select 1 from public.profiles
    where id = auth.uid() and role in ('admin', 'editor') and status = 'active'
  );
$$;

alter table public.profiles enable row level security;
alter table public.questions enable row level security;
alter table public.mock_exams enable row level security;
alter table public.exam_attempts enable row level security;

drop policy if exists profiles_admin_read on public.profiles;
create policy profiles_admin_read on public.profiles for select
using (public.is_admin_or_editor() or id = auth.uid());

drop policy if exists profiles_admin_update on public.profiles;
create policy profiles_admin_update on public.profiles for update
using (public.is_admin_or_editor())
with check (public.is_admin_or_editor());

drop policy if exists questions_admin_all on public.questions;
create policy questions_admin_all on public.questions for all
using (public.is_admin_or_editor())
with check (public.is_admin_or_editor());

drop policy if exists questions_student_read on public.questions;
create policy questions_student_read on public.questions for select
using (is_active = true and deleted_at is null and auth.uid() is not null);

drop policy if exists mock_exams_admin_all on public.mock_exams;
create policy mock_exams_admin_all on public.mock_exams for all
using (public.is_admin_or_editor())
with check (public.is_admin_or_editor());

drop policy if exists mock_exams_student_read on public.mock_exams;
create policy mock_exams_student_read on public.mock_exams for select
using (is_active = true and auth.uid() is not null);

drop policy if exists attempts_admin_read on public.exam_attempts;
create policy attempts_admin_read on public.exam_attempts for select
using (public.is_admin_or_editor() or user_id = auth.uid());

drop policy if exists attempts_student_insert on public.exam_attempts;
create policy attempts_student_insert on public.exam_attempts for insert
with check (user_id = auth.uid());

-- New Auth users receive a profile row. Promote the first trusted admin
-- manually in the Supabase dashboard after creating the account.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.profiles (id, email, full_name)
  values (
    new.id,
    coalesce(new.email, ''),
    coalesce(new.raw_user_meta_data ->> 'full_name', '')
  )
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
after insert on auth.users
for each row execute procedure public.handle_new_user();
