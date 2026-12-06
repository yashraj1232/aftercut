-- Replace the UUID with the owner account UUID from Authentication > Users.
-- Run only through the Supabase SQL editor after that account verifies its email.
do $$
declare owner_id uuid := '00000000-0000-0000-0000-000000000000';
begin
 perform public.ensure_account(owner_id);
 insert into public.user_roles(user_id,role) values(owner_id,'owner')
 on conflict(user_id) do update set role='owner';
 insert into public.admin_audit_logs(actor_id,action,target)
 values(owner_id,'operator_assigned_owner',owner_id::text);
end $$;
