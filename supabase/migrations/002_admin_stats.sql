create function public.admin_stats(p_actor uuid) returns jsonb
language plpgsql security definer set search_path=public,pg_temp as $$
begin
 perform ensure_account(p_actor);
 if not exists(select 1 from user_roles where user_id=p_actor) then raise exception 'Administrator required'; end if;
 return jsonb_build_object(
 'registered',(select count(*) from auth.users),
 'active_daily',(select count(*) from profiles where last_active_at>now()-interval '1 day'),
 'active_monthly',(select count(*) from profiles where last_active_at>now()-interval '1 month'),
 'new_monthly',(select count(*) from profiles where created_at>now()-interval '1 month'),
 'successful',(select count(*) from processing_jobs where status='succeeded'),
 'failed',(select count(*) from processing_jobs where status='failed'),
 'clips',(select count(*) from generated_clips),
 'queue',(select coalesce(jsonb_agg(j),'[]') from (select id,user_id,created_at from processing_jobs where status='reserved' order by created_at) j),
 'users',(select coalesce(jsonb_agg(p),'[]') from (select * from profiles order by created_at desc limit 100) p),
 'feedback',(select coalesce(jsonb_agg(f),'[]') from (select * from feedback order by created_at desc limit 100) f),
 'errors',(select coalesce(jsonb_agg(e),'[]') from (select id,error,finished_at from processing_jobs where status='failed' order by finished_at desc limit 50) e),
 'audit',(select coalesce(jsonb_agg(a),'[]') from (select * from admin_audit_logs order by created_at desc limit 100) a));
end $$;
revoke all on function public.admin_stats(uuid) from public,anon,authenticated;
grant execute on function public.admin_stats(uuid) to service_role;
