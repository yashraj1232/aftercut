"use strict";
const page=document.getElementById("page");
const route=location.pathname;
let configuration,accountInfo,poll;
const escape=value=>String(value??"").replace(/[&<>"']/g,char=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
const date=value=>value?new Date(value).toLocaleString():"—";
const bytes=value=>value==null?"Unavailable":(value/1024**3).toFixed(2)+" GB";
const button=(text,href,primary=false)=>`<a class="button ${primary?"primary":"secondary"}" href="${href}">${text}</a>`;
const heading=(title,subtitle,action="")=>`<div class="page-heading"><div><h1>${title}</h1><p>${subtitle}</p></div>${action}</div>`;
const message=()=>'<p class="form-status" role="status"></p>';

async function api(path,body) {
 const response=await fetch(path,body===undefined?{cache:"no-store",headers:{"ngrok-skip-browser-warning":"1"}}:{
  method:"POST",headers:{"Content-Type":"application/json","X-Aftercut-Request":"1","ngrok-skip-browser-warning":"1"},body:JSON.stringify(body)});
 const data=await response.json().catch(()=>({error:"The server returned an unexpected response."}));
 if(!response.ok){const error=new Error(data.error||"Request failed.");error.status=response.status;throw error}
 return data;
}
function status(form,text,error=false){
 const target=form.querySelector(".form-status");
 if(target){target.textContent=text;target.classList.toggle("error",error)}
}
function bindForm(id,action){
 const form=document.getElementById(id);
 form.addEventListener("submit",async event=>{
  event.preventDefault();
  const controls=[...form.querySelectorAll("button")];
  controls.forEach(control=>control.disabled=true);
  status(form,"Working…");
  try{await action(Object.fromEntries(new FormData(form)),form)}
  catch(error){status(form,error.message,true)}
  finally{controls.forEach(control=>control.disabled=false)}
 });
}
function notice(){
 return configuration.auth_mode==="local"?'<div class="notice">Local workspace mode. Connect your Supabase project to activate verified accounts and monthly credits. <a href="/settings">View setup status</a></div>':"";
}
function featureCards(){
 return `<div class="feature-grid">
 <article class="feature-card"><span class="feature-symbol">↗</span><h3>From link to clips</h3><p>Import an authorized YouTube video or upload your recording. Aftercut finds moments with strong motion and audio signals.</p></article>
 <article class="feature-card"><span class="feature-symbol">▯</span><h3>Built for the vertical feed</h3><p>Follow motion, set a crop, or keep the full view. Review and export portrait highlights at up to 1080p.</p></article>
 <article class="feature-card"><span class="feature-symbol">≋</span><h3>Give every line a voice</h3><p>Local English speech recognition creates editable captions. Correct the words and download a caption file alongside your clip.</p></article></div>`;
}
function steps(){
 return `<div class="feature-grid"><article class="feature-card"><h3>Bring your footage</h3><p>Paste a YouTube link or upload a recording you own or have permission to use.</p></article>
 <article class="feature-card"><h3>Let Aftercut scan</h3><p>The worker ranks highlights, reframes them and adds captions. Follow progress in your dashboard.</p></article>
 <article class="feature-card"><h3>Review and export</h3><p>Fine-tune the crop and captions. Multiple clips from one successfully processed video use one credit.</p></article></div>`;
}
async function home(){
 page.innerHTML=`<section class="landing-hero"><div class="eyebrow">YOUR FOOTAGE. YOUR NEXT HIGHLIGHT.</div>
 <h1>GOOD MOMENTS.<br><em>GREAT REPLAYS.</em></h1><p>Turn your gameplay into clips worth keeping. A link, a few moments, and a whole new point of view.</p>
 <div class="hero-actions">${button("Start clipping ↗","/studio",true)}${button("See how it works","#demonstration")}</div></section>
 <h2 class="section-title">Less time scrubbing. More time creating.</h2>${featureCards()}
 <h2 class="section-title" id="demonstration">One recording. A different perspective.</h2>
 <div class="demo-grid"><div><h3>Original recording · 16:9</h3><video poster="/static/coastal-run.webp" src="/static/demo-source.mp4" controls muted playsinline preload="metadata"></video></div>
 <div><h3>Selected highlight · 9:16</h3><video poster="/static/coastal-run.webp" class="portrait-demo" src="/static/demo-portrait.mp4" controls muted playsinline preload="metadata"></video></div></div>
 <p class="demo-caption">Original synthetic demonstration. Highlight accuracy depends on the recording. Review generated captions before publishing.</p>
 <h2 class="section-title">Three steps to your next replay</h2>${steps()}
 <h2 class="section-title">Start with 15 videos each month.</h2><p class="intro">The free beta includes clipping, English captions, and portrait exports. Your account must be verified. Monthly credits reset on the first day of each month at 00:00 UTC.</p>
 ${button("Explore the free beta","/pricing",true)}`;
}
async function pricing(){
 const data=await api("/api/plans");
 page.innerHTML=heading("A simple start for every creator.","Free beta today. Paid plans are proposed and unavailable for purchase.")+
 '<div class="plan-grid">'+data.plans.map(plan=>`<article class="plan-card ${plan.id==="free"?"featured":""}">
 <h3>${escape(plan.name)}</h3><div class="price">₹${plan.monthly_price_paise/100}<small> / month${plan.id==="free"?"":" · proposed"}</small></div>
 <p>${plan.monthly_credits} input videos per month</p><ul><li>Multiple clips per input video</li><li>Editable captions and portrait export</li><li>Account dashboard and project history</li></ul>
 ${plan.id==="free"?button("Start free","/studio",true):'<p>Coming after merchant verification</p>'}</article>`).join("")+
 '</div><p class="intro">Payments are disabled. Razorpay, Cashfree, UPI through an eligible provider, and PayPal are planned payment routes. No payment details are collected.</p>';
}
async function requireAccount(){
 try{const result=await api("/api/account");accountInfo=result.account;return result}
 catch(error){if(error.status===401){location.replace("/login");return null}throw error}
}
function stat(label,value,note=""){return `<div class="stat-card"><span>${label}</span><strong>${escape(value)}</strong><small>${escape(note)}</small></div>`}
function projectRows(projects){
 return projects.length?projects.sort((a,b)=>b.created-a.created).map(project=>{
  const active=["reserving","queued","analyzing","downloading","exporting","settling"].includes(project.state);
  return `<article class="project-row"><div><h3>${escape(project.name)}</h3><p><span class="state-pill">${escape(project.state)}</span> · ${date(project.created*1000)} · ${project.clips?.length||0} clips</p>
  ${active?`<progress max="100" value="${Number(project.progress)||0}"></progress><p>${escape(project.message)}</p>`:""}</div>
  <div class="toolbar">${button(project.state==="ready"?"Open clips":"View progress","/studio?project="+project.id)}
  <button class="button secondary project-action" data-id="${project.id}" data-action="${active?"cancel":"delete"}">${active?"Cancel":"Delete media"}</button></div></article>`;
 }).join(""):'<div class="panel"><h3>Your first highlight starts here.</h3><p class="intro">Import a recording to build your project library.</p>'+button("Create your first clips","/studio",true)+'</div>';
}
async function dashboard(){
 const data=await requireAccount();if(!data)return;
 const a=data.account;
 page.innerHTML=heading(route==="/projects"?"My projects":"Your creator workspace","Pick up your latest recording, or make something new.",button("New clips ↗","/studio",true))+notice()+
 `<div class="stat-grid">${stat("Available video credits",a.unlimited?"Unlimited":a.available,a.local?"Local workspace":a.unlimited?"Verified owner":"This monthly period")}
 ${stat("Reserved",a.reserved,"Processing inputs")}${stat("Consumed",a.consumed,"Successful inputs this period")}
 ${stat("Media stored",bytes(data.storage_bytes),"Stored on the processing computer")}</div>
 <p class="intro">${a.reset_at?"Next credit reset · "+date(a.reset_at):a.local?"Connect Supabase to enable per-user credit accounting.":"Owner access has no credit cap."}</p>
 <div class="toolbar">${button("Projects","/projects")}${button("Account settings","/settings")}${button("Billing","/billing")}${button("Feedback","/feedback")}${a.admin?button("Admin panel","/admin"):""}</div>
 <h2 class="section-title">Recordings</h2><div class="project-grid">${projectRows(data.projects)}</div><p id="dashboard-status" class="form-status" role="status"></p>
 <h2 class="section-title">Notifications</h2><div class="data-list">${data.notifications.length?data.notifications.map(n=>'<div>'+escape(n.message)+'<br>'+date(n.created_at)+'</div>').join(""):"No notifications yet."}</div>
 ${data.notifications.length?'<button id="read-notes" class="button secondary">Mark notifications read</button>':""}`;
 page.querySelectorAll(".project-action").forEach(control=>control.addEventListener("click",async()=>{
  if(control.dataset.action==="delete"&&!confirm("Delete this project's stored video and clips?"))return;
  control.disabled=true;
  try{await api("/api/projects/"+control.dataset.id+"/"+control.dataset.action,{});await dashboard()}
  catch(error){document.getElementById("dashboard-status").textContent=error.message;control.disabled=false}
 }));
 document.getElementById("read-notes")?.addEventListener("click",async()=>{await api("/api/notifications/read",{});await dashboard()});
 clearTimeout(poll);
 if(data.queue.length)poll=setTimeout(()=>{if(!document.hidden)dashboard().catch(showError)},5000);
}
async function authPage(){
 const signup=route==="/signup",forgot=route==="/forgot-password",reset=route==="/reset-password";
 const title=signup?"Create your account":forgot?"Reset your password":reset?"Choose a new password":"Welcome back";
 if(reset&&!(await requireAccount()))return;
 page.innerHTML=`<section class="auth-layout"><h1>${title}</h1><p>${signup?"Verify your email to unlock 15 free video credits per month.":forgot?"We’ll email you a link to reset your password.":"Your next highlight is waiting."}</p>${notice()}
 ${signup?'<p class="intro">Password must be 12–128 characters. After signup, verify the email before logging in.</p>':""}
 <form id="auth-form" class="account-form">
 ${!reset?'<label>Email<input name="email" type="email" autocomplete="email" required maxlength="254"></label>':""}
 ${!forgot?`<label>Password<input name="password" type="password" autocomplete="${signup||reset?"new-password":"current-password"}" minlength="12" maxlength="128" required></label>`:""}
 <div id="captcha"></div><button class="button primary">${signup?"Create account":forgot?"Send reset link":reset?"Update password":"Log in"}</button>${message()}</form>
 ${!reset&&!forgot&&configuration.auth_mode==="supabase"?`<button id="google-login" class="button secondary" style="width:100%;margin-top:12px" ${configuration.google_enabled?"":"disabled aria-disabled=\"true\" title=\"Google sign-in setup is required\""}>Continue with Google${configuration.google_enabled?"":" · setup required"}</button>`:""}
 ${!reset&&!forgot&&configuration.auth_mode==="supabase"&&!configuration.google_enabled?'<p class="intro">Google sign-in is not configured yet. A guardian must add a Google OAuth web client in Google Cloud and enable it in Supabase Auth → Sign In / Providers. For now, log in with your email and Aftercut password.</p>':""}
 <div class="auth-links"><a href="${signup?"/login":"/signup"}">${signup?"Already registered? Log in":"Create an account"}</a><a href="/forgot-password">Forgot password?</a></div></section>`;
 let captchaToken="";
 if(configuration.turnstile_site_key){
  const script=document.createElement("script");
  script.src="https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
  script.onload=()=>window.turnstile.render("#captcha",{sitekey:configuration.turnstile_site_key,callback:token=>captchaToken=token});
  document.head.append(script);
 }
 bindForm("auth-form",async(values,form)=>{
  values.captcha=captchaToken;
  const action=signup?"signup":forgot?"forgot":reset?"password":"login";
  const result=await api("/api/auth/"+action,values);
  if(result.redirect)location.assign(result.redirect);
  else status(form,result.message);
  if(window.turnstile){window.turnstile.reset();captchaToken=""}
 });
 document.getElementById("google-login")?.addEventListener("click",async()=>{
  try{const result=await api("/api/auth/google",{captcha:captchaToken});location.assign(result.url)}
  catch(error){status(document.getElementById("auth-form"),error.message,true)}
 });
}
async function callback(){
 page.innerHTML='<div class="loading-panel" role="status">Completing secure sign-in…</div>';
 const query=new URLSearchParams(location.search);
 const fragment=new URLSearchParams(location.hash.slice(1));
 const hasCode=query.has("code"),hasHash=query.has("token_hash");
 const authError=query.get("error_description")||fragment.get("error_description")||query.get("error")||fragment.get("error");
 history.replaceState({},"","/auth/callback");
 const showCallbackError=text=>{page.innerHTML=`<section class="auth-layout"><h1>We couldn’t complete that request.</h1><p class="intro">${escape(text)}</p><div class="auth-links"><a href="/login">Log in</a><a href="/signup">Create an account</a></div></section>`};
 if(authError){showCallbackError("This email link may have expired or already been used. Try logging in; if your email is not verified, request a new link after the email limit resets.");return}
 try{
  let result;
  if(hasCode)result=await api("/api/auth/exchange",{code:query.get("code")});
  else if(hasHash)result=await api("/api/auth/verify",{token_hash:query.get("token_hash"),type:query.get("type")});
  else if(fragment.has("access_token")&&fragment.has("refresh_token"))result=await api("/api/auth/session",{
   access_token:fragment.get("access_token"),refresh_token:fragment.get("refresh_token"),
   expires_in:Number(fragment.get("expires_in")||3600),type:fragment.get("type")||"signup"});
  else{showCallbackError("This link has expired, was already used, or did not include a session. Try logging in; otherwise request a fresh link after the email limit resets.");return}
  location.replace(result.redirect);
 }catch(error){showCallbackError(error.message||"This link could not be verified. Try logging in or request a new email after the send limit resets.")}
}
async function settings(){
 const data=await requireAccount();if(!data)return;
 page.innerHTML=heading("Account settings","Your profile, security, and stored media.")+notice()+
 `<div class="admin-layout"><section class="panel"><h2>Profile</h2><p class="intro">${escape(data.account.email)}</p>
 <form id="profile-form" class="account-form"><label>Display name<input name="display_name" maxlength="80" required value="${escape(data.account.display_name||"")}"></label><button class="button primary">Save profile</button>${message()}</form>
 <div class="toolbar">${button("Change password","/reset-password")}${button("Manage media","/projects")}<button id="logout" class="button secondary">Log out</button></div></section>
 <section class="panel"><h2>${data.account.local?"Supabase setup":"Delete account"}</h2>${data.account.local?
 '<p class="intro">Create a free Supabase project, apply the supplied migrations, and fill in the local .env file. Follow docs/SETUP.md in the project folder. Restart the server with AUTH_MODE=supabase.</p>':
 '<p class="intro">Account removal deletes your stored media and account records. Cancel active processing first.</p><form id="delete-form" class="account-form"><label>Type DELETE to confirm<input name="confirm" required pattern="DELETE"></label><button class="button secondary">Delete my account</button>'+message()+'</form>'}</section></div>`;
 bindForm("profile-form",async(values,form)=>{await api("/api/account",values);status(form,"Profile saved.")});
 document.getElementById("logout").addEventListener("click",async()=>{if(data.account.local){location.assign("/");return}await api("/api/auth/logout",{});location.assign("/")});
 if(document.getElementById("delete-form"))bindForm("delete-form",async values=>{await api("/api/account/delete",values);location.assign("/")});
}
async function feedback(){
 if(!(await requireAccount()))return;
 page.innerHTML=heading("Tell us what could be better.","Report a problem or share a feature request.")+
 '<form id="feedback-form" class="account-form"><label>Your feedback<textarea name="message" rows="7" required minlength="5" maxlength="3000"></textarea></label><button class="button primary">Send feedback</button>'+message()+'</form>';
 bindForm("feedback-form",async(values,form)=>{await api("/api/feedback",values);form.reset();status(form,"Feedback received. Thank you.")});
}
async function billing(){
 const data=await requireAccount();if(!data)return;
 const a=data.account;
 page.innerHTML=heading("Subscription & billing","Your plan and future upgrade options.")+
 `<div class="panel"><h2>${a.local?"Local workspace":a.unlimited?"Owner · lifetime access":escape(a.subscription?.plan_id||"free")}</h2>
 <p class="intro">${a.unlimited?"Unlimited processing, subject to hardware capacity.":"Your account uses the free monthly allocation."}</p>
 <p class="notice">Real payments are disabled during the free beta. Paid upgrades, credit purchases and checkout are unavailable until merchant verification and explicit activation approval.</p>
 ${button("View proposed plans","/pricing")}</div>`;
}
async function admin(){
 const data=await requireAccount();if(!data)return;
 if(!data.account.admin){page.innerHTML=heading("Administrator access required","Sign in with a verified account assigned an administrator role.");return}
 const result=await api("/api/admin"),s=result.stats,m=result.metrics,g=m.gpu;
 page.innerHTML=heading("Studio administration","Real account, queue and processor measurements.")+
 `<div class="stat-grid">${stat("Registered users",s.registered)}${stat("Daily active",s.active_daily)}${stat("Monthly active",s.active_monthly)}${stat("New this month",s.new_monthly)}
 ${stat("Successful videos",s.successful)}${stat("Failed videos",s.failed)}${stat("Generated clips",s.clips)}${stat("Page requests",result.traffic_since_start,"Since server start")}
 ${stat("CPU",m.cpu_percent==null?"Collecting":m.cpu_percent+"%")}${stat("RAM",bytes(m.ram_used_bytes),bytes(m.ram_total_bytes)+" total")}
 ${stat("GPU",g?g.utilization_percent+"%":"Unavailable",g?g.temperature_c+" °C":"Sensor unavailable")}${stat("Disk free",bytes(m.disk_free_bytes))}</div>
 <div class="toolbar"><button id="refresh-admin" class="button secondary">Refresh measurements</button></div>
 <div class="admin-layout"><section class="panel"><h2>Application limits</h2><form id="settings-form" class="account-form">
 ${["monthly_free_limit","max_upload_mb","max_duration_minutes","max_queue","retention_days"].map(key=>'<label>'+escape(key.replaceAll("_"," "))+'<input type="number" name="'+key+'" min="1" required value="'+result.settings[key]+'"></label>').join("")}
 ${["maintenance","youtube_enabled","uploads_enabled"].map(key=>'<label>'+escape(key.replaceAll("_"," "))+'<select name="'+key+'"><option value="true" '+(result.settings[key]?"selected":"")+'>Enabled</option><option value="false" '+(!result.settings[key]?"selected":"")+'>Disabled</option></select></label>').join("")}
 <button class="button primary">Save limits</button>${message()}</form></section>
 <section class="panel"><h2>Account controls</h2><form id="user-form" class="account-form"><label>User UUID<input name="target" required pattern="[a-fA-F0-9-]{36}"></label>
 <label>Action<select name="action"><option value="credits">Set monthly credit limit</option><option value="suspend">Suspend account</option><option value="unsuspend">Restore account</option></select></label>
 <label>Monthly limit<input name="limit" type="number" min="0" max="100000" value="15"></label><button class="button primary">Apply account change</button>${message()}</form>
 <h2 class="section-title">Plan configuration</h2><form id="plan-form" class="account-form"><label>Plan<select name="target"><option value="creator">Creator</option><option value="pro">Pro</option></select></label>
 <label>Proposed price in rupees<input name="price" type="number" min="0" value="199" required></label><label>Monthly credits<input name="credits" type="number" min="1" value="100" required></label>
 <button class="button secondary">Update proposed plan</button>${message()}</form></section></div>
 <h2 class="section-title">Users · latest 100</h2><div class="data-list">${s.users.map(u=>'<div><strong>'+escape(u.display_name||u.user_id)+'</strong>'+escape(u.user_id)+' · '+(u.suspended?"Suspended":"Active")+' · Registered '+date(u.created_at)+'</div>').join("")}</div>
 <h2 class="section-title">Queue</h2><div class="data-list">${s.queue.length?s.queue.map(j=>'<div>'+escape(j.id)+' · '+date(j.created_at)+'</div>').join(""):"Queue is empty."}</div>
 <h2 class="section-title">Feedback</h2><div class="data-list">${s.feedback.map(f=>'<div>'+escape(f.message)+'<br>'+date(f.created_at)+'</div>').join("")||"No feedback yet."}</div>
 <h2 class="section-title">Recent errors</h2><div class="data-list">${s.errors.map(e=>'<div>'+escape(e.error)+' · '+date(e.finished_at)+'</div>').join("")||"No recorded failures."}</div>
 <h2 class="section-title">Audit history</h2><div class="data-list">${s.audit.map(a=>'<div>'+escape(a.action)+' · '+escape(a.target)+' · '+date(a.created_at)+'</div>').join("")||"No administrative actions."}</div>`;
 document.getElementById("refresh-admin").addEventListener("click",()=>admin().catch(showError));
 bindForm("settings-form",async(values,form)=>{
  const changed=Object.fromEntries(Object.entries(values).map(([k,v])=>[k,["true","false"].includes(v)?v==="true":Number(v)]));
  await api("/api/admin/action",{action:"settings",target:"",values:changed});status(form,"Settings saved. Active credit periods keep their existing allowance.");
 });
 bindForm("user-form",async(values,form)=>{
  await api("/api/admin/action",{action:values.action==="credits"?"credits":"suspend",target:values.target,
   values:values.action==="credits"?{limit:Number(values.limit)}:{suspended:values.action==="suspend"}});
  status(form,"Account updated. Action recorded in the audit log.");
 });
 bindForm("plan-form",async(values,form)=>{
  await api("/api/admin/action",{action:"plan",target:values.target,values:{price:Math.round(Number(values.price)*100),credits:Number(values.credits)}});
  status(form,"Proposed pricing saved. Payments remain disabled.");
 });
}
function documents(){
 const content={
 "/privacy":["Privacy policy · beta draft",[
 ["What we process","Aftercut processes your account email, profile name, credit ledger, project metadata, feedback, recordings, generated captions and clips. Supabase handles authentication and account data. Media is stored on the operator’s processing computer."],
 ["Sessions and processing","The application uses an HttpOnly session cookie. Session credentials are protected on Windows using DPAPI. Uploaded footage is processed locally by FFmpeg and speech models. YouTube imports contact YouTube and related delivery services to obtain the selected video."],
 ["Retention and removal","You can delete media from My Projects and request account deletion from Settings. Credit and job records remain until account deletion for accounting purposes. Media retention is configurable by the operator. Administrative audit records may retain de-identified actions after account deletion."],
 ["Before public launch","This draft requires the operator’s legal name, contact details, jurisdiction, retention schedule and review before public launch. The local beta has no analytics trackers or live payments."]]],
 "/terms":["Terms of service · beta draft",[
 ["Using the beta","Use only recordings you own or have permission to process. Keep your account credentials private and use the service within its processing limits."],
 ["Credits and availability","Verified free accounts receive 15 input video credits per UTC calendar month by default. A successful input video uses one credit regardless of the number of clips. Failed or cancelled processing releases its reservation. Unused credits expire at the monthly boundary."],
 ["Output review","Automatic highlights and captions can contain errors. Review footage and text before publishing. The operator’s laptop capacity and service availability constrain processing."],
 ["Billing and legal review","Paid plans are proposals. Payments and purchases are disabled. Operator identity, contact details, jurisdiction, age requirements and applicable consumer terms must be reviewed before public launch."]]],
 "/copyright":["Content & copyright policy",[
 ["Authorized recordings","Process footage you own or have permission to reuse. A public YouTube URL alone does not establish permission. You are responsible for the rights needed to process and publish your clips."],
 ["Restricted content","The importer supports completed publicly accessible videos. Private, restricted or unavailable videos may fail. Access restrictions are respected."],
 ["Reporting a concern","Use the feedback page to identify the project and describe your concern. The operator must provide a dedicated public contact and notice-handling process before launch."]]],
 "/contact":["Contact the studio",[
 ["Feedback and support","Use your account’s feedback form to report an issue or request help. Include the project name and what happened, while keeping passwords and private keys out of the message."],
 ["Public contact","The operator’s public support address will be added before public launch."]]],
 "/maintenance":["The studio is taking a short break",[
 ["Processing paused","New jobs are paused during maintenance. Your existing recordings remain available in your dashboard. Please try again later."]]],
 };
 const [title,sections]=content[route];
 page.innerHTML='<article class="document"><h1>'+title+'</h1>'+sections.map(([title,body])=>'<h2>'+title+'</h2><p>'+body+'</p>').join("")+button("Open feedback","/feedback")+'</article>';
}
function faq(){
 page.innerHTML='<article class="document"><h1>Frequently asked questions</h1>'+
 [["What counts as one credit?","One successfully processed input video. Multiple clips and re-exports of that project do not consume another video credit."],
 ["When do credits reset?","At 00:00 UTC on the first day of each calendar month. Your dashboard shows the exact next reset in your local timezone. Reservations belong to the period in which they started."],
 ["Does this recognize GTA VI events?","The current analyzer ranks general motion, scene changes and audio signals. Game-specific event detection has not been validated."],
 ["Can I paste any YouTube link?","Use a completed, accessible video you own or have permission to process. Sign-in requirements, unavailable videos and platform restrictions can block imports."],
 ["What languages are supported?","The bundled speech model transcribes English. Review and edit generated captions before publishing."],
 ["Can I buy a paid plan?","Payments are disabled in the free beta. Proposed plans are displayed for future planning."]].map(([q,a])=>'<details><summary>'+q+'</summary><p>'+a+'</p></details>').join("")+'</article>';
}
function showError(error){
 page.innerHTML=heading("We couldn’t complete that request.",escape(error.message))+button("Back to the dashboard","/dashboard",true);
}
async function main(){
 configuration=await api("/api/config");
 if(route==="/")await home();
 else if(route==="/features")page.innerHTML=heading("Made for your next replay.","Tools that keep your footage moving.")+featureCards();
 else if(route==="/how-it-works")page.innerHTML=heading("Your link. Your highlights.","From authorized recording to downloadable clips.")+steps();
 else if(route==="/pricing")await pricing();
 else if(["/login","/signup","/forgot-password","/reset-password"].includes(route))await authPage();
 else if(route==="/auth/callback")await callback();
 else if(["/dashboard","/projects"].includes(route))await dashboard();
 else if(route==="/settings")await settings();
 else if(route==="/feedback")await feedback();
 else if(route==="/billing")await billing();
 else if(route==="/admin")await admin();
 else if(route==="/faq")faq();
 else documents();
 document.title=(page.querySelector("h1")?.textContent||"Studio")+" · Aftercut";
 if(accountInfo){const link=document.getElementById("session-link");link.textContent="Account";link.href="/settings"}
}
main().catch(showError);
