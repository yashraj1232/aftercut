"""Account, administration, and lifecycle endpoints for the existing studio."""
from collections import deque
import json
from pathlib import Path
import re
import shutil
import threading
import time
from urllib.parse import quote

import accounts
import config
import resources

ACTIVE={"reserving","queued","analyzing","downloading","exporting","settling"}
DEFAULTS={"max_upload_mb":2048,"max_duration_minutes":180,"max_queue":4,"retention_days":7,
          "maintenance":False,"youtube_enabled":True,"uploads_enabled":True,"monthly_free_limit":15}
PAYMENTS={"enabled":False,"mode":"disabled","providers":["razorpay","cashfree","upi","paypal"],
          "message":"Free beta. Paid plans require merchant verification and explicit owner approval."}


class SaaS:
    def __init__(self):
        self.auth=accounts.Accounts()
        self.limits={}
        self.lock=threading.RLock()
        self.settings_cache=(0,DEFAULTS)
        self.visits=0
        self.started=time.time()

    def rate_limit(self,key,maximum=120,window=60):
        now=time.monotonic()
        with self.lock:
            queue=self.limits.setdefault(key,deque())
            while queue and queue[0]<now-window:
                queue.popleft()
            if len(queue)>=maximum:
                raise accounts.AccountError("Too many requests. Please wait and try again.",429)
            queue.append(now)
            if len(self.limits)>10000:
                self.limits={k:v for k,v in self.limits.items() if v and v[-1]>now-3600}

    def settings(self):
        if self.auth.local:
            return DEFAULTS
        with self.lock:
            if time.monotonic()-self.settings_cache[0]>15:
                rows=accounts.remote("/rest/v1/application_settings?select=*&id=eq.true",service=True)
                self.settings_cache=(time.monotonic(),rows[0])
            return self.settings_cache[1]

    def owner(self,user):
        return self.auth.local or self.auth.account(user)["unlimited"]

    def can_access(self,user,project):
        return project.get("user_id")==user["id"] or (project.get("user_id") in {None,"local"} and self.owner(user))

    def authorize(self,user,project):
        if not self.can_access(user,project):
            raise accounts.AccountError("Recording not found.",404)

    def reserve(self,user,project):
        if not self.auth.local:
            accounts.rpc("reserve_video",{"p_user":user["id"],"p_job":project["id"],"p_name":project["name"],
                         "p_source":"youtube" if project.get("youtube") else "demo" if project["demo"] else "upload"})

    def settle(self,project,status):
        if project.get("user_id") not in {None,"local"}:
            rows=accounts.remote("/rest/v1/processing_jobs?id=eq."+project["id"]+"&select=id",service=True)
            if not rows and status!="succeeded":
                return
            accounts.rpc("finish_video",{"p_user":project["user_id"],"p_job":project["id"],"p_status":status,
                                        "p_result":{**project,"error":project.get("message")}})

    def admin(self,user):
        if self.auth.local or not self.auth.account(user).get("admin"):
            raise accounts.AccountError("Administrator access requires a verified assigned account.",403)

    def delete_project(self,studio,user,ID):
        project=studio.get(ID)
        self.authorize(user,project)
        with studio.lock:
            if project["state"] in ACTIVE or any(r["project"]==ID and r["state"] in {"queued","rendering"} for r in studio.renders.values()):
                raise accounts.AccountError("Cancel processing and wait for it to stop before deleting.",409)
            target=(studio.data/ID).resolve()
            if target.parent!=studio.data.resolve() or not re.fullmatch("[0-9a-f]{32}",ID) or target.is_symlink():
                raise accounts.AccountError("Invalid recording path.",400)
            if not self.auth.local and project.get("user_id"):
                accounts.remote("/rest/v1/projects?id=eq."+ID,{"deleted_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())},method="PATCH",service=True)
            # Credit ledger persists after media deletion to preserve accounting.
            shutil.rmtree(target)
            studio.projects.pop(ID,None)
        return {"ok":True}

    def dispatch(self,handler,path):
        if path=="/api/config":
            google_enabled=False
            if not self.auth.local:
                try:
                    google_enabled=self.auth.google_enabled()
                except accounts.AccountError:
                    pass
            handler.json_response({"auth_mode":config.AUTH_MODE,"configured":config.CONFIGURED,
                                  "google_enabled":google_enabled,
                                  "turnstile_site_key":config.TURNSTILE_SITE_KEY,"payments":PAYMENTS})
            return True
        if path.startswith("/api/auth/"):
            self.rate_limit(("auth",handler.client_address[0]),12,60)
            if handler.command!="POST":
                raise accounts.AccountError("Use POST.",405)
            action=path.rsplit("/",1)[-1]
            handler.json_response(self.auth.auth_action(handler,action,handler.values()))
            return True
        if path=="/api/plans":
            plans=([{"id":"free","name":"Free","monthly_price_paise":0,"monthly_credits":15},
                    {"id":"creator","name":"Creator","monthly_price_paise":19900,"monthly_credits":100},
                    {"id":"pro","name":"Pro","monthly_price_paise":49900,"monthly_credits":300}]
                   if self.auth.local else accounts.remote("/rest/v1/subscription_plans?select=*&order=monthly_price_paise",service=True))
            handler.json_response({"plans":plans,"payments":PAYMENTS})
            return True
        if path.startswith("/api/billing/"):
            raise accounts.AccountError(PAYMENTS["message"],403)
        if path.startswith("/api/webhooks/"):
            raise accounts.AccountError("Payment webhooks are disabled during the free beta.",403)
        if path not in {"/api/account","/api/dashboard","/api/feedback","/api/notifications/read",
                        "/api/account/delete","/api/admin","/api/admin/action"}:
            return False
        user=self.auth.identity(handler)
        account=self.auth.account(user)
        studio=handler.studio
        if path=="/api/account" and handler.command=="POST":
            name=handler.values().get("display_name","")
            if not isinstance(name,str) or not 1<=len(name.strip())<=80:
                raise accounts.AccountError("Use a display name of 1–80 characters.")
            if self.auth.local:
                raise accounts.AccountError("Connect Supabase to save an account profile.",503)
            accounts.remote("/rest/v1/profiles?user_id=eq."+user["id"],{"display_name":name.strip()},method="PATCH",service=True)
            handler.json_response({"ok":True})
        elif path in {"/api/account","/api/dashboard"}:
            with studio.lock:
                projects=[dict(p) for p in studio.projects.values() if self.can_access(user,p)]
            usage=0
            for project in projects:
                for file in (studio.data/project["id"]).glob("*"):
                    try:
                        if file.is_file():
                            usage+=file.stat().st_size
                    except FileNotFoundError:
                        pass
            notes=[] if self.auth.local else accounts.remote("/rest/v1/notifications?user_id=eq."+user["id"]+"&order=created_at.desc&limit=20",service=True)
            handler.json_response({"account":account,"projects":projects,"storage_bytes":usage,"notifications":notes,
                                  "queue":[{"id":p["id"],"state":p["state"],"progress":p["progress"],"message":p["message"]} for p in projects if p["state"] in ACTIVE],
                                  "payments":PAYMENTS})
        elif path=="/api/feedback" and handler.command=="POST":
            message=handler.values().get("message","")
            if not isinstance(message,str) or not 5<=len(message.strip())<=3000:
                raise accounts.AccountError("Write feedback between 5 and 3000 characters.")
            if self.auth.local:
                raise accounts.AccountError("Connect Supabase to submit feedback.",503)
            self.rate_limit(("feedback",user["id"]),5,3600)
            accounts.remote("/rest/v1/feedback",{"user_id":user["id"],"message":message.strip()},service=True)
            handler.json_response({"ok":True})
        elif path=="/api/notifications/read" and handler.command=="POST":
            if not self.auth.local:
                accounts.remote("/rest/v1/notifications?user_id=eq."+user["id"]+"&read_at=is.null",
                                {"read_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())},method="PATCH",service=True)
            handler.json_response({"ok":True})
        elif path=="/api/account/delete" and handler.command=="POST":
            if handler.values().get("confirm")!="DELETE":
                raise accounts.AccountError("Type DELETE to confirm account removal.")
            if self.auth.local or account["unlimited"]:
                raise accounts.AccountError("Owner deletion requires a separate operator transfer and removal.",409)
            owned=[p for p in studio.projects.values() if p.get("user_id")==user["id"]]
            if any(p["state"] in ACTIVE for p in owned):
                raise accounts.AccountError("Cancel all active jobs before deleting your account.",409)
            for p in owned:
                self.delete_project(studio,user,p["id"])
            accounts.remote("/auth/v1/admin/users/"+user["id"],method="DELETE",service=True)
            with self.auth.connect() as db:
                db.execute("delete from sessions where user_id=?",(user["id"],))
            self.auth.logout(handler)
            handler.json_response({"ok":True})
        elif path=="/api/admin":
            self.admin(user)
            handler.json_response({"stats":accounts.rpc("admin_stats",{"p_actor":user["id"]}),
                                   "metrics":resources.metrics(),"settings":self.settings(),
                                   "traffic_since_start":self.visits,"server_started":self.started,"payments":PAYMENTS})
        elif path=="/api/admin/action" and handler.command=="POST":
            self.admin(user)
            values=handler.values()
            result=accounts.rpc("admin_action",{"p_actor":user["id"],"p_action":values.get("action",""),
                               "p_target":values.get("target",""),"p_values":values.get("values",{})})
            self.settings_cache=(0,DEFAULTS)
            handler.json_response(result)
        else:
            raise accounts.AccountError("Unsupported method.",405)
        return True
