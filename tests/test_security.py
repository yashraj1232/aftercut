"""Standard-library tests. Provider responses are mocked, never production statistics."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import secrets
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request,urlopen
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import accounts
import config
import resources
import saas
import server
import youtube


class SecurityTests(unittest.TestCase):
    def test_supabase_key_headers(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def read(self): return b"{}"
        captured=[]
        def send(request,timeout):
            captured.append(request)
            return Response()
        with patch.object(config,"SUPABASE_URL","https://project.supabase.co"), \
             patch.object(config,"SUPABASE_PUBLISHABLE_KEY","sb_publishable_public"), \
             patch.object(config,"SUPABASE_SECRET_KEY","sb_secret_private"), \
             patch.object(accounts,"urlopen",side_effect=send):
            accounts.remote("/rest/v1/profiles")
            accounts.remote("/rest/v1/rpc/ensure_account",{},service=True)
        self.assertEqual(captured[0].get_header("Apikey"),"sb_publishable_public")
        self.assertIsNone(captured[0].get_header("Authorization"))
        self.assertEqual(captured[1].get_header("Apikey"),"sb_secret_private")
        self.assertIsNone(captured[1].get_header("Authorization"))

    def test_dpapi(self):
        value=secrets.token_bytes(60)
        encrypted=accounts.protect(value)
        self.assertNotEqual(encrypted,value)
        self.assertEqual(accounts.protect(encrypted,True),value)

    def test_url_allowlist(self):
        for url in ("http://127.0.0.1/","https://youtube.com.evil.example/watch?v=12345678901",
                    "https://user@youtube.com/watch?v=12345678901","file:///private"):
            with self.assertRaises(ValueError):
                youtube.canonical_url(url)
        self.assertEqual(youtube.canonical_url("https://youtu.be/12345678901?t=3"),
                         "https://www.youtube.com/watch?v=12345678901")

    def test_billing_disabled(self):
        self.assertFalse(saas.PAYMENTS["enabled"])
        self.assertEqual(set(saas.PAYMENTS["providers"]),{"razorpay","cashfree","upi","paypal"})

    def test_unverified_cannot_start_session(self):
        auth=accounts.Accounts()
        with patch.object(accounts,"remote",return_value={"id":"u","email_confirmed_at":None}):
            with self.assertRaisesRegex(accounts.AccountError,"Verify"):
                auth.create_session(None,{"access_token":"test"})

    def test_default_email_fragment_creates_protected_session_for_verified_user(self):
        with tempfile.TemporaryDirectory() as temp, \
             patch.object(config,"AUTH_MODE","supabase"), \
             patch.object(config,"CONFIGURED",True), \
             patch.object(config,"PUBLIC_BETA",False), \
             patch.object(config,"RUNTIME",Path(temp)):
            auth=accounts.Accounts()
            class Handler:
                headers={}
                cookies=[]
            handler=Handler()
            tokens={"access_token":"test-access","refresh_token":"test-refresh","expires_in":3600}
            values={**tokens,"type":"signup"}
            def fake_protect(value,decode=False):
                return value if decode else b"protected-session"
            with patch.object(accounts,"remote",return_value={"id":"verified-user","email_confirmed_at":"now"}) as remote, \
                 patch.object(accounts,"rpc") as ensure_account, \
                 patch.object(accounts,"protect",side_effect=fake_protect):
                result=auth.auth_action(handler,"session",values)
            remote.assert_called_once_with("/auth/v1/user",token="test-access")
            ensure_account.assert_called_once_with("ensure_account",{"p_user":"verified-user"})
            self.assertEqual(result,{"ok":True,"redirect":"/dashboard"})
            self.assertIn("HttpOnly",handler.cookies[0])
            with auth.connect() as db:
                session=db.execute("select user_id,secret from sessions").fetchone()
            self.assertEqual(session,("verified-user",b"protected-session"))

    def test_default_email_fragment_rejects_incomplete_tokens(self):
        with tempfile.TemporaryDirectory() as temp, \
             patch.object(config,"AUTH_MODE","supabase"), \
             patch.object(config,"CONFIGURED",True), \
             patch.object(config,"PUBLIC_BETA",False), \
             patch.object(config,"RUNTIME",Path(temp)):
            auth=accounts.Accounts()
            with self.assertRaisesRegex(accounts.AccountError,"complete session"):
                auth.auth_action(None,"session",{"access_token":"test-access","type":"signup"})

    def test_builtin_email_rate_limit_error_is_actionable(self):
        payload=json.dumps({"code":"over_email_send_rate_limit","msg":"email rate limit exceeded"}).encode()
        failure=HTTPError("https://project.supabase.co/auth/v1/signup",429,"Too Many Requests",None,BytesIO(payload))
        with patch.object(config,"SUPABASE_URL","https://project.supabase.co"), \
             patch.object(config,"SUPABASE_PUBLISHABLE_KEY","sb_publishable_test"), \
             patch.object(accounts,"urlopen",side_effect=failure):
            with self.assertRaisesRegex(accounts.AccountError,"2 messages per hour"):
                accounts.remote("/auth/v1/signup",{"email":"test@example.com"})

    def test_cookie_security(self):
        class Handler:
            cookies=[]
        auth=accounts.Accounts()
        with patch.object(config,"APP_ORIGIN","https://example.test"):
            auth.cookie(Handler,"opaque")
        self.assertIn("HttpOnly",Handler.cookies[-1])
        self.assertIn("SameSite=Lax",Handler.cookies[-1])
        self.assertIn("Secure",Handler.cookies[-1])

    def test_cancel_subprocess(self):
        cancel=threading.Event()
        timer=threading.Timer(.5,cancel.set)
        timer.start()
        start=time.monotonic()
        with self.assertRaises(resources.Cancelled):
            with resources.job_scope(cancel,config.ROOT):
                resources.run([sys.executable,"-c","import time;time.sleep(30)"],timeout=40)
        self.assertLess(time.monotonic()-start,10)
        timer.join()


class BoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder=tempfile.TemporaryDirectory()
        with patch.object(server.media,"capabilities",return_value={"speech":True}):
            cls.studio=server.Studio(Path(cls.folder.name))
        cls.studio.saas.auth.local=False
        cls.web=server.LimitedServer(("127.0.0.1",0),server.Handler)
        cls.web.studio=cls.studio
        cls.url="http://127.0.0.1:"+str(cls.web.server_address[1])
        cls.thread=threading.Thread(target=cls.web.serve_forever,daemon=True)
        cls.thread.start()
        cls.ID="a"*32
        (cls.studio.data/cls.ID).mkdir()
        (cls.studio.data/cls.ID/"clip-1.mp4").write_bytes(b"private-test-content")
        cls.studio.projects[cls.ID]={"id":cls.ID,"user_id":"alice","name":"Private","created":time.time(),
                                   "state":"ready","progress":100,"demo":False}
        cls.studio.renders["b"*32]={"id":"b"*32,"project":cls.ID,"state":"ready"}

    @classmethod
    def tearDownClass(cls):
        cls.web.shutdown()
        cls.web.server_close()
        cls.studio.stopping.set()
        cls.studio.pool.shutdown()
        cls.studio.maintenance_thread.join(2)
        cls.folder.cleanup()

    def request(self,path,body=None,origin=None,csrf=True):
        headers={}
        if body is not None:
            headers={"Content-Type":"application/json","Origin":origin or self.url}
            if csrf: headers["X-Aftercut-Request"]="1"
        request=Request(self.url+path,json.dumps(body).encode() if body is not None else None,headers)
        try:
            with urlopen(request,timeout=10) as response:return response.status,response.read()
        except HTTPError as error:return error.code,error.read()

    def test_media_and_project_tenant_isolation(self):
        with patch.object(self.studio.saas.auth,"identity",return_value={"id":"bob"}),patch.object(
                self.studio.saas.auth,"account",return_value={"admin":False,"unlimited":False}):
            for path in ("/media/"+self.ID+"/clip-1.mp4","/api/projects/"+self.ID,"/api/renders/"+"b"*32):
                self.assertEqual(self.request(path)[0],404,path)
            self.assertEqual(json.loads(self.request("/api/projects")[1]),[])
            self.assertEqual(self.request("/api/admin")[0],403)

    def test_authorized_range_and_csrf(self):
        with patch.object(self.studio.saas.auth,"identity",return_value={"id":"alice"}),patch.object(
                self.studio.saas.auth,"account",return_value={"admin":False,"unlimited":False}),patch.object(config,"AUTH_MODE","supabase"):
            request=Request(self.url+"/media/"+self.ID+"/clip-1.mp4",headers={"Range":"bytes=0-6"})
            with urlopen(request) as result:
                self.assertEqual(result.status,206)
                self.assertEqual(result.read(),b"private")
                self.assertIn("no-store",result.headers["Cache-Control"])
            self.assertEqual(self.request("/api/projects/"+self.ID+"/cancel",{},csrf=False)[0],403)
            self.assertEqual(self.request("/api/projects/"+self.ID+"/cancel",{},origin="https://evil.test")[0],403)

    def test_google_signup_reports_disabled_provider(self):
        with tempfile.TemporaryDirectory() as temp, \
             patch.object(config,"AUTH_MODE","supabase"), \
             patch.object(config,"CONFIGURED",True), \
             patch.object(config,"PUBLIC_BETA",False), \
             patch.object(config,"RUNTIME",Path(temp)), \
             patch.object(accounts,"remote",return_value={"external":{"google":False}}):
            auth=accounts.Accounts()
            with self.assertRaisesRegex(accounts.AccountError,"Google sign-in is not enabled"):
                auth.auth_action(None,"google",{})

    def test_billing_and_path_traversal(self):
        self.assertEqual(self.request("/api/billing/checkout",{})[0],403)
        self.assertEqual(self.request("/api/webhooks/razorpay",{})[0],403)
        self.assertEqual(self.request("/static/../.env")[0],404)
        self.assertEqual(self.request("/static/.env")[0],404)

    def test_unauthenticated_media(self):
        with patch.object(self.studio.saas.auth,"identity",side_effect=accounts.AccountError("Sign in",401)):
            self.assertEqual(self.request("/media/"+self.ID+"/clip-1.mp4")[0],401)


if __name__=="__main__":
    unittest.main()
