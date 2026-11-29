-- ExamPro admin realtime coverage for the catalogue and directory tables.
-- Run after 001_admin_foundation.sql … 005_protect_admin_account_controls.sql.
--
-- The admin dashboard already subscribes to postgres_changes on profiles,
-- questions, and mock_exams so the directory, question bank, and exam
-- configuration refresh live (including new student sign-ups creating their
-- profile row).  Those events only flow for tables that belong to the
-- supabase_realtime publication — earlier migrations added exam_attempts and
-- notifications, leaving these three subscriptions silently dead.  This
-- migration completes the set.

do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    begin
      execute 'alter publication supabase_realtime add table public.profiles';
    exception when duplicate_object then
      null;
    end;
    begin
      execute 'alter publication supabase_realtime add table public.questions';
    exception when duplicate_object then
      null;
    end;
    begin
      execute 'alter publication supabase_realtime add table public.mock_exams';
    exception when duplicate_object then
      null;
    end;
  end if;
end;
$$;
