-- Protect the signed-in administrator/editor from changing their own
-- role or account status through direct API calls.
-- Run after 001_admin_foundation.sql and the desktop sync migrations.

create or replace function public.prevent_self_account_control_changes()
returns trigger
language plpgsql
security invoker
set search_path = public
as $$
begin
  if auth.uid() is not null
     and old.id = auth.uid()
     and (
       new.role is distinct from old.role
       or new.status is distinct from old.status
     ) then
    raise exception 'Administrators cannot change their own role or status';
  end if;
  return new;
end;
$$;

drop trigger if exists profiles_protect_self_account_controls on public.profiles;
create trigger profiles_protect_self_account_controls
before update on public.profiles
for each row execute procedure public.prevent_self_account_control_changes();
