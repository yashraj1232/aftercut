-- Apply once with the Supabase SQL editor as postgres.
begin;
create table public.profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  display_name text not null default '', suspended boolean not null default false,
  monthly_limit integer check(monthly_limit between 0 and 100000),
  created_at timestamptz not null default now(), last_active_at timestamptz
);
create table public.user_roles (
  user_id uuid primary key references public.profiles(user_id) on delete cascade,
  role text not null check(role in ('owner','admin'))
);
create table public.subscription_plans (
  id text primary key, name text not null, monthly_price_paise integer not null check(monthly_price_paise>=0),
  monthly_credits integer not null check(monthly_credits>=0), features jsonb not null default '{}',
  enabled boolean not null default false
);
insert into public.subscription_plans values
 ('free','Free',0,15,'{"export1080":true}',true),
 ('creator','Creator',19900,100,'{"export1080":true}',false),
 ('pro','Pro',49900,300,'{"export1080":true,"priority":true}',false);
create table public.user_subscriptions (
 user_id uuid primary key references public.profiles(user_id) on delete cascade,
 plan_id text not null references public.subscription_plans(id) default 'free',
 status text not null default 'free' check(status in ('free','active','expired','cancelled')),
 expires_at timestamptz, provider text, provider_reference text unique
);
create table public.application_settings (
 id boolean primary key default true check(id), monthly_free_limit integer not null default 15 check(monthly_free_limit between 0 and 100000),
 max_upload_mb integer not null default 2048 check(max_upload_mb between 1 and 8192),
 max_duration_minutes integer not null default 180 check(max_duration_minutes between 1 and 180),
 max_queue integer not null default 4 check(max_queue between 1 and 20),
 retention_days integer not null default 7 check(retention_days between 1 and 90),
 maintenance boolean not null default false, youtube_enabled boolean not null default true,
 uploads_enabled boolean not null default true
);
insert into public.application_settings(id) values(true);
create table public.monthly_credit_periods (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references public.profiles(user_id) on delete cascade,
 starts_at timestamptz not null, ends_at timestamptz not null, allowance integer not null check(allowance>=0),
 reserved integer not null default 0 check(reserved>=0), consumed integer not null default 0 check(consumed>=0),
 unique(user_id,starts_at), check(ends_at>starts_at)
);
create table public.projects (
 id text primary key check(id ~ '^[0-9a-f]{32}$'), user_id uuid not null references public.profiles(user_id) on delete cascade,
 name text not null, created_at timestamptz not null default now(), deleted_at timestamptz
);
create table public.processing_jobs (
 id text primary key references public.projects(id) on delete cascade,
 user_id uuid not null references public.profiles(user_id) on delete cascade,
 period_id uuid not null references public.monthly_credit_periods(id),
 charged boolean not null, status text not null default 'reserved' check(status in ('reserved','succeeded','failed','cancelled')),
 created_at timestamptz not null default now(), finished_at timestamptz, error text
);
create table public.uploaded_videos (
 project_id text primary key references public.projects(id) on delete cascade,
 user_id uuid not null references public.profiles(user_id) on delete cascade,
 bytes bigint not null default 0 check(bytes>=0), duration_seconds numeric, source_type text not null check(source_type in ('upload','youtube','demo'))
);
create table public.generated_clips (
 project_id text references public.projects(id) on delete cascade, clip_id integer not null,
 user_id uuid not null references public.profiles(user_id) on delete cascade,
 start_seconds numeric not null, end_seconds numeric not null, metadata jsonb not null default '{}',
 primary key(project_id,clip_id)
);
create table public.credit_transactions (
 id bigint generated always as identity primary key, user_id uuid not null references public.profiles(user_id) on delete cascade,
 period_id uuid not null references public.monthly_credit_periods(id) on delete cascade,
 job_id text references public.processing_jobs(id) on delete cascade,
 kind text not null check(kind in ('reserve','consume','release','adjust')),
 amount integer not null, created_at timestamptz not null default now(), unique(job_id,kind)
);
create table public.feedback (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references public.profiles(user_id) on delete cascade,
 message text not null check(length(message) between 5 and 3000), created_at timestamptz not null default now()
);
create table public.notifications (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references public.profiles(user_id) on delete cascade,
 message text not null, read_at timestamptz, created_at timestamptz not null default now()
);
create table public.usage_analytics (
 id bigint generated always as identity primary key, user_id uuid references public.profiles(user_id) on delete cascade,
 event text not null, created_at timestamptz not null default now()
);
create table public.admin_audit_logs (
 id bigint generated always as identity primary key, actor_id uuid references auth.users(id) on delete set null,
 action text not null, target text, details jsonb not null default '{}', created_at timestamptz not null default now()
);
-- Future providers can record signed events, but payments are intentionally disabled in application code.
create table public.payment_events (
 provider text not null check(provider in ('razorpay','cashfree','paypal')),
 event_id text not null, body_hash text not null, received_at timestamptz not null default now(),
 primary key(provider,event_id)
);
create table public.credit_purchases (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references public.profiles(user_id) on delete cascade,
 credits integer not null check(credits>0), status text not null default 'pending' check(status in ('pending','paid','refunded')),
 provider text, reference text unique
);
create index jobs_user_time on public.processing_jobs(user_id,created_at desc);
create index jobs_status on public.processing_jobs(status) where status='reserved';
create index projects_user on public.projects(user_id,created_at desc);
create index analytics_time on public.usage_analytics(created_at,user_id);
create index notifications_user on public.notifications(user_id,created_at desc);
create index transactions_user on public.credit_transactions(user_id,created_at desc);
create view public.credit_balances with (security_invoker=true) as
 select user_id, starts_at, ends_at, allowance, reserved, consumed,
 greatest(0,allowance-reserved-consumed) as available
 from public.monthly_credit_periods
 where starts_at<=now() and ends_at>now();

-- All mutation RPCs are backend-only. RLS allows authenticated users to read only their records.
do $$
declare t text;
begin
 foreach t in array array['profiles','user_roles','user_subscriptions','monthly_credit_periods','projects',
 'processing_jobs','uploaded_videos','generated_clips','credit_transactions','feedback','notifications','usage_analytics','credit_purchases']
 loop
  execute format('alter table public.%I enable row level security',t);
  execute format('create policy own_read on public.%I for select to authenticated using (user_id=auth.uid())',t);
  execute format('revoke all on public.%I from anon, authenticated',t);
  execute format('grant select on public.%I to authenticated',t);
 end loop;
 foreach t in array array['application_settings','subscription_plans','admin_audit_logs','payment_events']
 loop
  execute format('alter table public.%I enable row level security',t);
  execute format('revoke all on public.%I from anon, authenticated',t);
 end loop;
end $$;
grant select on public.credit_balances to authenticated;

create function public.ensure_account(p_user uuid) returns jsonb
language plpgsql security definer set search_path=public,pg_temp as $$
declare u auth.users%rowtype; pr public.profiles%rowtype; period public.monthly_credit_periods%rowtype;
 start_at timestamptz; limit_value integer; unlimited boolean;
begin
 select * into u from auth.users where id=p_user;
 if not found or u.email_confirmed_at is null then raise exception 'Verified account required'; end if;
 insert into profiles(user_id) values(p_user) on conflict do nothing;
 select * into pr from profiles where user_id=p_user for update;
 if pr.suspended then raise exception 'Account suspended'; end if;
 select exists(select 1 from user_roles where user_id=p_user and role='owner') into unlimited;
 update profiles set last_active_at=now() where user_id=p_user;
 insert into user_subscriptions(user_id) values(p_user) on conflict do nothing;
 update user_subscriptions set status='expired',plan_id='free'
 where user_id=p_user and status='active' and expires_at<=now();
 start_at := date_trunc('month',now() at time zone 'UTC') at time zone 'UTC';
 select coalesce(pr.monthly_limit,s.monthly_free_limit) into limit_value from application_settings s where id=true;
 select coalesce((select sp.monthly_credits from user_subscriptions us join subscription_plans sp on sp.id=us.plan_id
 where us.user_id=p_user and us.status='active' and us.expires_at>now()),limit_value) into limit_value;
 insert into monthly_credit_periods(user_id,starts_at,ends_at,allowance)
 values(p_user,start_at,start_at+interval '1 month',limit_value) on conflict(user_id,starts_at) do nothing;
 select * into period from monthly_credit_periods where user_id=p_user and starts_at=start_at;
 return jsonb_build_object('user_id',p_user,'display_name',pr.display_name,'unlimited',unlimited,
 'admin',exists(select 1 from user_roles where user_id=p_user),'allowance',period.allowance,
 'available',case when unlimited then null else greatest(0,period.allowance-period.reserved-period.consumed) end,
 'reserved',period.reserved,'consumed',period.consumed,'reset_at',period.ends_at,
 'subscription',(select to_jsonb(s) from user_subscriptions s where user_id=p_user));
end $$;

create function public.reserve_video(p_user uuid,p_job text,p_name text,p_source text) returns jsonb
language plpgsql security definer set search_path=public,pg_temp as $$
declare a jsonb; period public.monthly_credit_periods%rowtype; j public.processing_jobs%rowtype; cfg public.application_settings%rowtype;
begin
 -- Serialize admission across users as well as credit changes within each user.
 perform pg_advisory_xact_lock(702431);
 a:=ensure_account(p_user);
 select * into j from processing_jobs where id=p_job;
 if found then
   if j.user_id<>p_user then raise exception 'Job not found'; end if;
   return jsonb_build_object('id',j.id,'status',j.status);
 end if;
 select * into cfg from application_settings where id=true;
 if cfg.maintenance then raise exception 'Studio is temporarily in maintenance'; end if;
 if (p_source='youtube' and not cfg.youtube_enabled) or (p_source='upload' and not cfg.uploads_enabled)
 then raise exception 'This import method is disabled'; end if;
 if (select count(*) from processing_jobs where status='reserved')>=cfg.max_queue then raise exception 'Processing queue is full'; end if;
 if exists(select 1 from processing_jobs where user_id=p_user and status='reserved')
 then raise exception 'An input video is already processing for this account'; end if;
 select * into period from monthly_credit_periods where user_id=p_user and starts_at<=now() and ends_at>now() for update;
 if not (a->>'unlimited')::boolean and period.reserved+period.consumed>=period.allowance then
 raise exception 'Monthly credits exhausted'; end if;
 insert into projects(id,user_id,name) values(p_job,p_user,left(p_name,240));
 insert into processing_jobs(id,user_id,period_id,charged) values(p_job,p_user,period.id,not (a->>'unlimited')::boolean);
 insert into uploaded_videos(project_id,user_id,source_type) values(p_job,p_user,p_source);
 if not (a->>'unlimited')::boolean then
  update monthly_credit_periods set reserved=reserved+1 where id=period.id;
  insert into credit_transactions(user_id,period_id,job_id,kind,amount) values(p_user,period.id,p_job,'reserve',1);
 end if;
 return jsonb_build_object('id',p_job,'status','reserved');
end $$;

create function public.finish_video(p_user uuid,p_job text,p_status text,p_result jsonb default '{}') returns text
language plpgsql security definer set search_path=public,pg_temp as $$
declare j public.processing_jobs%rowtype; c jsonb;
begin
 if p_status not in ('succeeded','failed','cancelled') then raise exception 'Invalid completion state'; end if;
 select * into j from processing_jobs where id=p_job and user_id=p_user for update;
 if not found then raise exception 'Job not found'; end if;
 if j.status<>'reserved' then return j.status; end if;
 if j.charged then
  update monthly_credit_periods set reserved=reserved-1,consumed=consumed+case when p_status='succeeded' then 1 else 0 end where id=j.period_id;
  insert into credit_transactions(user_id,period_id,job_id,kind,amount)
   values(p_user,j.period_id,p_job,case when p_status='succeeded' then 'consume' else 'release' end,1);
 end if;
 update processing_jobs set status=p_status,finished_at=now(),error=left(p_result->>'error',250) where id=p_job;
 if p_status='succeeded' then
  update projects set name=left(coalesce(p_result->>'name',name),240) where id=p_job;
  update uploaded_videos set bytes=coalesce((p_result->>'size')::bigint,0),duration_seconds=(p_result->'sourceInfo'->>'duration')::numeric where project_id=p_job;
  for c in select * from jsonb_array_elements(coalesce(p_result->'clips','[]')) loop
   insert into generated_clips(project_id,clip_id,user_id,start_seconds,end_seconds,metadata)
   values(p_job,(c->>'id')::integer,p_user,(c->>'start')::numeric,(c->>'end')::numeric,c);
  end loop;
 end if;
 insert into notifications(user_id,message) values(p_user,case when p_status='succeeded' then 'Your highlights are ready.' else 'Processing ended. Reserved credit restored.' end);
 return p_status;
end $$;

create function public.admin_action(p_actor uuid,p_action text,p_target text,p_values jsonb) returns jsonb
language plpgsql security definer set search_path=public,pg_temp as $$
declare actor_role text; target_user uuid; current_period uuid;
begin
 perform ensure_account(p_actor);
 select role into actor_role from user_roles where user_id=p_actor;
 if actor_role is null then raise exception 'Administrator required'; end if;
 if p_action in ('suspend','credits') then
  target_user:=p_target::uuid;
  if exists(select 1 from user_roles where user_id=target_user and role='owner') then raise exception 'Owner account is protected'; end if;
  if p_action='suspend' then update profiles set suspended=(p_values->>'suspended')::boolean where user_id=target_user;
  else
   perform ensure_account(target_user);
   update profiles set monthly_limit=(p_values->>'limit')::integer where user_id=target_user;
   update monthly_credit_periods set allowance=greatest((p_values->>'limit')::integer,reserved+consumed)
    where user_id=target_user and starts_at<=now() and ends_at>now() returning id into current_period;
   insert into credit_transactions(user_id,period_id,kind,amount) values(target_user,current_period,'adjust',(p_values->>'limit')::integer);
  end if;
 elsif p_action='settings' and actor_role='owner' then
  update application_settings set
   monthly_free_limit=coalesce((p_values->>'monthly_free_limit')::integer,monthly_free_limit),
   max_upload_mb=coalesce((p_values->>'max_upload_mb')::integer,max_upload_mb),
   max_duration_minutes=coalesce((p_values->>'max_duration_minutes')::integer,max_duration_minutes),
   max_queue=coalesce((p_values->>'max_queue')::integer,max_queue),
   retention_days=coalesce((p_values->>'retention_days')::integer,retention_days),
   maintenance=coalesce((p_values->>'maintenance')::boolean,maintenance),
   youtube_enabled=coalesce((p_values->>'youtube_enabled')::boolean,youtube_enabled),
   uploads_enabled=coalesce((p_values->>'uploads_enabled')::boolean,uploads_enabled) where id=true;
 elsif p_action='plan' and actor_role='owner' then
  update subscription_plans set monthly_price_paise=(p_values->>'price')::integer,
    monthly_credits=(p_values->>'credits')::integer where id=p_target;
 else raise exception 'Unsupported administrative action'; end if;
 insert into admin_audit_logs(actor_id,action,target,details) values(p_actor,p_action,p_target,p_values);
 return '{"ok":true}';
end $$;

-- Owner assignment is intentionally absent. Run the separate operator script with the verified UUID.
revoke all on function public.ensure_account(uuid) from public,anon,authenticated;
revoke all on function public.reserve_video(uuid,text,text,text) from public,anon,authenticated;
revoke all on function public.finish_video(uuid,text,text,jsonb) from public,anon,authenticated;
revoke all on function public.admin_action(uuid,text,text,jsonb) from public,anon,authenticated;
grant execute on function public.ensure_account(uuid),public.reserve_video(uuid,text,text,text),
 public.finish_video(uuid,text,text,jsonb),public.admin_action(uuid,text,text,jsonb) to service_role;
grant all on all tables in schema public to service_role;
grant usage,select on all sequences in schema public to service_role;
commit;
