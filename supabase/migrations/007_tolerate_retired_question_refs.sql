-- Tolerate references to retired questions in desktop uploads.
--
-- Desktop clients capture question_id (the questions.id uuid) at sync time
-- and replay it with every outbox upload.  When the catalogue retires a
-- question (admin hard delete, clone cleanup), that reference dangles and
-- the questions(id) foreign key rejects the whole upload — one dead
-- reference permanently fails an otherwise valid attempt/practice/bookmark
-- and the desktop reports "Offline" while retrying forever.
--
-- The FKs stay: they keep genuine integrity for live rows.  These BEFORE
-- triggers simply mirror the existing "on delete set null" policy for the
-- case the delete happened before the client's upload arrived: a reference
-- to a question that no longer exists is stored as NULL (with the stable
-- legacy_question_id / client keys preserved) instead of raising 23503.

create or replace function public.null_missing_question_ref()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  if new.question_id is not null
     and not exists (select 1 from public.questions q where q.id = new.question_id) then
    new.question_id := null;
  end if;
  return new;
end;
$$;

drop trigger if exists exam_answers_question_ref on public.exam_answers;
create trigger exam_answers_question_ref
  before insert or update on public.exam_answers
  for each row execute function public.null_missing_question_ref();

drop trigger if exists practice_answers_question_ref on public.practice_answers;
create trigger practice_answers_question_ref
  before insert or update on public.practice_answers
  for each row execute function public.null_missing_question_ref();

drop trigger if exists bookmarks_question_ref on public.bookmarks;
create trigger bookmarks_question_ref
  before insert or update on public.bookmarks
  for each row execute function public.null_missing_question_ref();
