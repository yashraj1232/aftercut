const {PGlite}=require('@electric-sql/pglite');
const fs=require('fs');
const path=require('path');
const assert=require('assert/strict');
(async()=>{
 const db=new PGlite();
 await db.exec(`create role anon; create role authenticated; create role service_role bypassrls;
 create schema auth;
 create table auth.users(id uuid primary key,email_confirmed_at timestamptz);
 create function auth.uid() returns uuid language sql as 'select nullif(current_setting(''request.jwt.claim.sub'',true),'''')::uuid';`);
 for (const file of ['001_saas.sql','002_admin_stats.sql']) {
  await db.exec(fs.readFileSync(path.join(__dirname,'../supabase/migrations',file),'utf8'));
 }
 const user='11111111-1111-1111-1111-111111111111',owner='22222222-2222-2222-2222-222222222222',unverified='33333333-3333-3333-3333-333333333333';
 await db.query('insert into auth.users values ($1,now()),($2,now()),($3,null)',[user,owner,unverified]);
 const account=async id=>(await db.query('select ensure_account($1) as a',[id])).rows[0].a;
 assert.equal((await account(user)).available,15);
 await assert.rejects(()=>account(unverified),/Verified/);
 await account(owner);
 await db.query("insert into user_roles values($1,'owner')",[owner]);
 assert.equal((await account(owner)).unlimited,true);
 const reserve=(id,n)=>db.query("select reserve_video($1,$2,'test','upload')",[id,n.toString(16).padStart(32,'0')]);
 const finish=(id,n,status)=>db.query("select finish_video($1,$2,$3,'{}')",[id,n.toString(16).padStart(32,'0'),status]);
 await reserve(user,1);await reserve(user,1);
 assert.equal((await account(user)).reserved,1);
 await finish(user,1,'failed');await finish(user,1,'failed');
 assert.equal((await account(user)).available,15);
 const simultaneous=await Promise.allSettled([reserve(user,2),reserve(user,3)]);
 assert.equal(simultaneous.filter(x=>x.status==='fulfilled').length,1);
 await finish(user,2,'cancelled');
 for(let n=10;n<25;n++){await reserve(user,n);await finish(user,n,'succeeded');await finish(user,n,'succeeded')}
 assert.equal((await account(user)).available,0);
 await assert.rejects(()=>reserve(user,30),/exhausted/);
 await db.query("update monthly_credit_periods set starts_at=starts_at-interval '1 month',ends_at=ends_at-interval '1 month' where user_id=$1",[user]);
 assert.equal((await account(user)).available,15);
 for(let n=100;n<117;n++){await reserve(owner,n);await finish(owner,n,'succeeded')}
 assert.equal((await account(owner)).consumed,0);
 await db.exec("set role authenticated");
 await db.query("select set_config('request.jwt.claim.sub',$1,false)",[user]);
 assert((await db.query('select * from projects')).rows.every(x=>x.user_id===user));
 await assert.rejects(()=>db.query("insert into user_roles values($1,'owner')",[user]),/permission denied/);
 await assert.rejects(()=>reserve(user,50),/permission denied/);
 await db.exec('reset role');
 await assert.rejects(()=>db.query("select admin_action($1,'settings','', '{}')",[user]),/Administrator/);
 await db.query("select admin_action($1,'settings','', '{\"monthly_free_limit\":20}')",[owner]);
 await db.query("select admin_action($1,'credits',$2, '{\"limit\":25}')",[owner,user]);
 assert.equal((await account(user)).allowance,25);
 await db.query("select admin_action($1,'suspend',$2, '{\"suspended\":true}')",[owner,user]);
 await assert.rejects(()=>account(user),/suspended/);
 const statistics=(await db.query('select admin_stats($1) as result',[owner])).rows[0].result;
 assert.equal(statistics.registered,3);
 assert(statistics.audit.length>=3);
 console.log('PASS migration, verified allocation, atomic admission, idempotency, failure/cancellation refund, 15 limit, month reset, unlimited owner, RLS and protected RPC/roles');
 await db.close();
})().catch(e=>{console.error(e);process.exitCode=1});
