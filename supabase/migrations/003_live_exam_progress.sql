-- ExamPro live mock-exam progress.
-- Run after 001_admin_foundation.sql and 002_desktop_sync.sql.
-- Existing in-progress attempts are updated by the desktop outbox; this
-- migration makes new progress snapshots visible to admin users.

alter table public.exam_attempts
  add column if not exists answered_questions integer not null default 0,
  add column if not exists current_question_index integer not null default 0,
  add column if not exists progress_percent numeric(5, 2) not null default 0,
  add column if not exists remaining_seconds integer not null default 0;

create index if not exists attempts_status_updated_idx
  on public.exam_attempts(status, updated_at desc);

-- Enable the existing admin realtime subscription for live attempt updates
-- when the Supabase project exposes the standard realtime publication.
do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    begin
      execute 'alter publication supabase_realtime add table public.exam_attempts';
    exception when duplicate_object then
      null;
    end;
  end if;
end;
$$;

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
    answered_questions, current_question_index, progress_percent,
    duration_minutes, time_used_seconds, remaining_seconds,
    correct_answers, score, max_score, negative_marks, status, timed_out,
    started_at, submitted_at, subject_breakdown, scoring_rules, timing_rules
  ) values (
    auth.uid(), v_client_attempt_id, p_attempt ->> 'examination',
    coalesce(p_attempt -> 'subjects', '[]'::jsonb),
    coalesce((p_attempt ->> 'total_questions')::integer, 0),
    coalesce((p_attempt ->> 'answered_questions')::integer, 0),
    coalesce((p_attempt ->> 'current_question_index')::integer, 0),
    coalesce((p_attempt ->> 'progress_percent')::numeric, 0),
    coalesce((p_attempt ->> 'duration_minutes')::integer, 0),
    coalesce((p_attempt ->> 'time_used_seconds')::integer, 0),
    coalesce((p_attempt ->> 'remaining_seconds')::integer, 0),
    coalesce((p_attempt ->> 'correct_answers')::integer, 0),
    coalesce((p_attempt ->> 'score')::numeric, 0),
    coalesce((p_attempt ->> 'max_score')::numeric, 0),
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
    answered_questions = excluded.answered_questions,
    current_question_index = excluded.current_question_index,
    progress_percent = excluded.progress_percent,
    duration_minutes = excluded.duration_minutes,
    time_used_seconds = excluded.time_used_seconds,
    remaining_seconds = excluded.remaining_seconds,
    correct_answers = excluded.correct_answers,
    score = excluded.score,
    max_score = excluded.max_score,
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
