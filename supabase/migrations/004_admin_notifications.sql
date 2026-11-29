-- ExamPro admin-authored student notifications.
-- Run after 001_admin_foundation.sql, 002_desktop_sync.sql, and
-- 003_live_exam_progress.sql.

create table if not exists public.notifications (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null check (length(trim(title)) > 0),
  message text not null check (length(trim(message)) > 0),
  icon text not null default 'bell',
  created_by uuid references auth.users(id) on delete set null,
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now())
);

create index if not exists notifications_user_updated_idx
  on public.notifications(user_id, updated_at desc);
create index if not exists notifications_created_at_idx
  on public.notifications(created_at desc);

alter table public.notifications enable row level security;

drop policy if exists notifications_recipient_or_admin_read on public.notifications;
create policy notifications_recipient_or_admin_read on public.notifications for select
using (user_id = auth.uid() or public.is_admin_or_editor());

drop policy if exists notifications_admin_insert on public.notifications;
create policy notifications_admin_insert on public.notifications for insert
with check (public.is_admin_or_editor() and created_by = auth.uid());

drop trigger if exists notifications_set_updated_at on public.notifications;
create trigger notifications_set_updated_at before update on public.notifications
for each row execute procedure public.set_updated_at();

-- Admin Realtime refreshes the sent-message history after a successful send.
do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    begin
      execute 'alter publication supabase_realtime add table public.notifications';
    exception when duplicate_object then
      null;
    end;
  end if;
end;
$$;
