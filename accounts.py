"""Supabase REST integration with opaque HttpOnly sessions and Windows DPAPI storage."""
import base64
import ctypes
from contextlib import contextmanager
from ctypes import wintypes
import hashlib
from http.cookies import SimpleCookie
import json
import secrets
import sqlite3
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import config


class AccountError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_byte))]


def protect(value, decode=False):
    """DPAPI binds session secrets to the current Windows account."""
    buffer = ctypes.create_string_buffer(value)
    source = Blob(len(value), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)))
    target = Blob()
    routine = ctypes.windll.crypt32.CryptUnprotectData if decode else ctypes.windll.crypt32.CryptProtectData
    if not routine(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)):
        raise AccountError("Secure session storage is unavailable.", 503)
    try:
        return ctypes.string_at(target.data, target.size)
    finally:
        ctypes.windll.kernel32.LocalFree(target.data)


def remote(path, body=None, method=None, token=None, service=False):
    key = config.SUPABASE_SECRET_KEY if service else config.SUPABASE_PUBLISHABLE_KEY
    headers = {"apikey": key, "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    elif service and not key.startswith("sb_secret_"):
        # Legacy service_role keys are JWTs; opaque sb_secret keys belong only in apikey.
        headers["Authorization"] = "Bearer " + key
    headers["Prefer"] = "return=representation"
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urlopen(Request(config.SUPABASE_URL + path, data, headers, method=method), timeout=25) as response:
            content = response.read()
            return json.loads(content) if content else None
    except HTTPError as exc:
        try:
            error = json.loads(exc.read())
            if not isinstance(error, dict):
                error = {}
            message = error.get("msg") or error.get("message") or error.get("error_description") or "Account request failed."
            error_code = error.get("code") or error.get("error_code") or error.get("error")
        except ValueError:
            message = "Account request failed."
            error_code = None
        # Never return raw stack traces, SQL details or tokens to a client.
        safe = ["Monthly credits exhausted", "Processing queue is full", "Account suspended",
                "Verified account required", "An input video is already processing for this account",
                "Studio is temporarily in maintenance", "This import method is disabled",
                "Administrator required", "Owner account is protected"]
        if message in safe:
            raise AccountError(message, 409 if "queue" in message else 403) from None
        if path.startswith("/auth/"):
            if error_code == "email_address_not_authorized":
                raise AccountError("Supabase's built-in email sender only delivers to project-team addresses. Use a permitted mailbox or configure SMTP.", 403) from None
            if error_code == "over_email_send_rate_limit":
                raise AccountError("Supabase's built-in email limit is 2 messages per hour for the whole project. Wait for the hourly limit to reset before requesting another email.", 429) from None
            if any(endpoint in path for endpoint in ("/signup", "/recover", "/resend")):
                if exc.code == 429:
                    raise AccountError("Supabase is rate-limiting email requests. Stop retries and wait for the project's hourly email limit to reset.", 429) from None
                if exc.code in {400, 422}:
                    raise AccountError("Supabase rejected signup. Check the local callback allow-list and use a password of at least 12 characters.", exc.code) from None
                raise AccountError("Supabase could not complete signup or send its verification email. Check Auth email delivery and URL Configuration.", 503) from None
            if "/verify" in path and exc.code in {400, 401, 403, 422}:
                raise AccountError("This email link has expired or was already used. Try logging in; otherwise request a fresh link after the email limit resets.", 401) from None
            if exc.code == 429:
                raise AccountError("Supabase authentication rate limit reached. Wait a few minutes before retrying.", 429) from None
            raise AccountError("Sign-in failed. Check your details and confirm your email address.", 401) from None
        raise AccountError("The account database request failed. Check the migration and server configuration.", 503) from None
    except (URLError, TimeoutError):
        raise AccountError("The account service is temporarily unavailable.", 503) from None


def rpc(name, values):
    return remote("/rest/v1/rpc/" + name, values, service=True)


class Accounts:
    def __init__(self):
        self.local = config.AUTH_MODE == "local"
        self.lock = threading.RLock()
        self.pending = {}
        self.provider_cache = (0.0, False)
        config.RUNTIME.mkdir(exist_ok=True)
        self.db = config.RUNTIME / "sessions.sqlite"
        with self.connect() as db:
            db.execute("create table if not exists sessions (id text primary key, user_id text, secret blob, expires real)")
            db.execute("delete from sessions where expires<?", (time.time(),))

    @contextmanager
    def connect(self):
        connection=sqlite3.connect(self.db,timeout=15)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def cookie(self, handler, value, age=2592000):
        suffix = "; Secure" if config.APP_ORIGIN.startswith("https://") else ""
        handler.cookies.append(f"aftercut_session={value}; HttpOnly; SameSite=Lax; Path=/; Max-Age={age}{suffix}")

    def session_id(self, handler):
        try:
            jar = SimpleCookie(handler.headers.get("Cookie", ""))
            value = jar.get("aftercut_session")
            if value and len(value.value) <= 100:
                return hashlib.sha256(value.value.encode()).hexdigest()
        except Exception:
            pass
        return ""

    def create_session(self, handler, tokens):
        user = remote("/auth/v1/user", token=tokens["access_token"])
        if not user.get("email_confirmed_at"):
            raise AccountError("Verify your email before using the studio.", 403)
        # Supabase's user ID is authoritative. Browser metadata never assigns privileges.
        rpc("ensure_account", {"p_user": user["id"]})
        session = secrets.token_urlsafe(32)
        payload = {k: tokens[k] for k in ("access_token", "refresh_token")}
        payload["refresh_at"] = time.time() + min(tokens.get("expires_in", 3600), 3600) - 60
        with self.connect() as db:
            db.execute("insert into sessions values(?,?,?,?)",
                       (hashlib.sha256(session.encode()).hexdigest(), user["id"],
                        protect(json.dumps(payload).encode()), time.time()+2592000))
        self.cookie(handler, session)
        return user

    def identity(self, handler):
        if self.local:
            return {"id": "local", "email": "Local workspace", "local": True}
        with self.lock:
            with self.connect() as db:
                row = db.execute("select user_id,secret,expires from sessions where id=?", (self.session_id(handler),)).fetchone()
                if not row or row[2] < time.time():
                    raise AccountError("Sign in to continue.", 401)
                tokens = json.loads(protect(row[1], True))
                if tokens["refresh_at"] < time.time():
                    refreshed = remote("/auth/v1/token?grant_type=refresh_token", {"refresh_token": tokens["refresh_token"]})
                    tokens.update({k: refreshed[k] for k in ("access_token", "refresh_token")})
                    tokens["refresh_at"] = time.time() + refreshed.get("expires_in",3600)-60
                    db.execute("update sessions set secret=? where id=?",
                               (protect(json.dumps(tokens).encode()), self.session_id(handler)))
            user = remote("/auth/v1/user", token=tokens["access_token"])
            if user["id"] != row[0] or not user.get("email_confirmed_at"):
                raise AccountError("Verify your email before using the studio.", 403)
            return user

    def access_token(self, handler):
        self.identity(handler)
        with self.connect() as db:
            row = db.execute("select secret from sessions where id=?", (self.session_id(handler),)).fetchone()
        return json.loads(protect(row[0], True))["access_token"]

    def account(self, user):
        if self.local:
            return {"user_id":"local", "email":"Local workspace", "local":True, "admin":False,
                    "unlimited":True, "available":None, "reserved":0, "consumed":0, "reset_at":None}
        return {**rpc("ensure_account", {"p_user":user["id"]}), "email":user.get("email",""), "local":False}

    def logout(self, handler):
        sid = self.session_id(handler)
        with self.connect() as db:
            db.execute("delete from sessions where id=?", (sid,))
        self.cookie(handler, "", 0)

    def bot_check(self, handler, values):
        if not config.TURNSTILE_SECRET_KEY:
            if config.PUBLIC_BETA:
                raise AccountError("Bot protection must be configured.", 503)
            return
        payload = urlencode({"secret":config.TURNSTILE_SECRET_KEY,
                             "response":values.get("captcha","")}).encode()
        try:
            with urlopen(Request("https://challenges.cloudflare.com/turnstile/v0/siteverify",payload),timeout=15) as response:
                verified = json.load(response)
        except (URLError, ValueError):
            raise AccountError("Bot verification is unavailable. Try again.",503) from None
        if not verified.get("success"):
            raise AccountError("Complete the bot verification.",403)

    def google_enabled(self):
        now = time.monotonic()
        with self.lock:
            expires, enabled = self.provider_cache
            if expires > now:
                return enabled
        settings = remote("/auth/v1/settings")
        external = settings.get("external", {}) if isinstance(settings, dict) else {}
        enabled = bool(external.get("google")) if isinstance(external, dict) else False
        with self.lock:
            self.provider_cache = (now + 60, enabled)
        return enabled

    def auth_action(self, handler, action, values):
        if self.local or not config.CONFIGURED:
            raise AccountError("Connect your Supabase project using the setup guide to enable accounts.",503)
        # Password flows forward their single-use CAPTCHA to Supabase Auth.
        # Verifying it here as well would consume it twice and reject valid users.
        if action == "google":
            self.bot_check(handler, values)
            try:
                enabled = self.google_enabled()
            except AccountError:
                raise AccountError("Could not check Google sign-in setup. Try again shortly.", 503) from None
            if not enabled:
                raise AccountError("Google sign-in is not enabled. Configure a Google OAuth client in Supabase Auth > Sign In / Providers.", 503)
        if action in {"login","signup","forgot"} and config.PUBLIC_BETA and not values.get("captcha"):
            raise AccountError("Complete the bot verification.",403)
        if action in {"login","signup","forgot"}:
            email = values.get("email","")
            password = values.get("password","")
            if not isinstance(email,str) or not isinstance(password,str):
                raise AccountError("Enter valid account details.")
            email=email.strip()
            if len(email)>254 or "@" not in email:
                raise AccountError("Enter a valid email address.")
            if action != "forgot" and (len(password)<12 or len(password)>128):
                raise AccountError("Use a password between 12 and 128 characters.")
        if action == "login":
            body={"email":email,"password":password}
            if values.get("captcha"):
                body["gotrue_meta_security"]={"captcha_token":values["captcha"]}
            tokens = remote("/auth/v1/token?grant_type=password", body)
            self.create_session(handler,tokens)
            return {"ok":True,"redirect":"/dashboard"}
        if action in {"signup","forgot"}:
            endpoint = "/signup" if action=="signup" else "/recover"
            body = {"email":email}
            if action=="signup":
                body["password"]=password
            if values.get("captcha"):
                body["gotrue_meta_security"]={"captcha_token":values["captcha"]}
            remote("/auth/v1"+endpoint+"?redirect_to="+config.APP_ORIGIN+"/auth/callback",body)
            return {"ok":True,"message":"Check your email for the next step."}
        if action == "verify":
            kind = values.get("type")
            if kind not in {"signup","email","recovery"} or not values.get("token_hash"):
                raise AccountError("This email link did not include usable verification data. If your email is confirmed, try logging in; otherwise request a fresh link after the email limit resets.", 401)
            tokens=remote("/auth/v1/verify",{"type":kind,"token_hash":values["token_hash"]})
            self.create_session(handler,tokens)
            return {"ok":True,"redirect":"/reset-password" if kind=="recovery" else "/dashboard"}
        if action == "session":
            access_token=values.get("access_token")
            refresh_token=values.get("refresh_token")
            kind=values.get("type") or "signup"
            if (kind not in {"signup","email","recovery"} or
                    not isinstance(access_token,str) or not 1<=len(access_token)<=8192 or
                    not isinstance(refresh_token,str) or not 1<=len(refresh_token)<=8192):
                raise AccountError("This email link has expired or does not contain a complete session. Try logging in; otherwise request a fresh link after the email limit resets.",401)
            try:
                expires_in=int(values.get("expires_in",3600))
            except (TypeError,ValueError):
                expires_in=3600
            if not 1<=expires_in<=86400:
                expires_in=3600
            self.create_session(handler,{"access_token":access_token,"refresh_token":refresh_token,
                                         "expires_in":expires_in})
            return {"ok":True,"redirect":"/reset-password" if kind=="recovery" else "/dashboard"}
        if action == "google":
            verifier=secrets.token_urlsafe(48)
            challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
            state=secrets.token_urlsafe(32)
            with self.lock:
                self.pending={k:v for k,v in self.pending.items() if v[1]>time.time()}
                self.pending[state]=(verifier,time.time()+600)
            secure="; Secure" if config.APP_ORIGIN.startswith("https://") else ""
            handler.cookies.append(f"aftercut_oauth={state}; HttpOnly; SameSite=Lax; Path=/; Max-Age=600{secure}")
            query=urlencode({"provider":"google","redirect_to":config.APP_ORIGIN+"/auth/callback",
                             "code_challenge":challenge,"code_challenge_method":"s256"})
            return {"url":config.SUPABASE_URL+"/auth/v1/authorize?"+query}
        if action=="exchange":
            jar=SimpleCookie(handler.headers.get("Cookie",""))
            state=jar.get("aftercut_oauth")
            with self.lock:
                pending=self.pending.pop(state.value if state else "",None)
            if not pending or pending[1]<time.time():
                raise AccountError("Sign-in expired. Start again.",401)
            tokens=remote("/auth/v1/token?grant_type=pkce",{"auth_code":values.get("code",""),"code_verifier":pending[0]})
            self.create_session(handler,tokens)
            return {"ok":True,"redirect":"/dashboard"}
        if action=="password":
            password=values.get("password","")
            if not isinstance(password,str) or not 12<=len(password)<=128:
                raise AccountError("Use a password between 12 and 128 characters.")
            remote("/auth/v1/user",{"password":password},method="PUT",token=self.access_token(handler))
            return {"ok":True,"message":"Password updated."}
        if action=="logout":
            self.logout(handler)
            return {"ok":True}
        raise AccountError("Unknown account action.",404)
