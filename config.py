"""Configuration stays on the server. No secrets are returned to the browser."""
import os
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines() if (ROOT / ".env").exists() else []:
    if line.strip() and not line.lstrip().startswith("#") and "=" in line:
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"'))

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
# Prefer current opaque keys. Legacy JWT key names stay accepted for existing projects.
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", os.getenv("SUPABASE_ANON_KEY", ""))
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY", os.getenv("SUPABASE_SERVICE_ROLE_KEY", ""))
APP_ORIGIN = os.getenv("APP_ORIGIN", "http://127.0.0.1:8766").rstrip("/")
AUTH_MODE = os.getenv("AUTH_MODE", "local")
PUBLIC_BETA = os.getenv("PUBLIC_BETA", "false").lower() == "true"
RETENTION_DAYS = int(os.getenv("RETENTION_DAYS", "7"))
GPU_MAX_TEMP = int(os.getenv("GPU_MAX_TEMP", "82"))
ENCODER = os.getenv("VIDEO_ENCODER", "auto")
TURNSTILE_SITE_KEY = os.getenv("TURNSTILE_SITE_KEY", "")
TURNSTILE_SECRET_KEY = os.getenv("TURNSTILE_SECRET_KEY", "")
RUNTIME = ROOT / "runtime"
CONFIGURED = bool(SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY and SUPABASE_SECRET_KEY)
if AUTH_MODE not in {"local", "supabase"}:
    raise RuntimeError("AUTH_MODE must be local or supabase.")
if AUTH_MODE == "supabase" and not CONFIGURED:
    raise RuntimeError("Configure Supabase in .env before enabling Supabase mode.")
if SUPABASE_URL and (urlsplit(SUPABASE_URL).scheme != "https" or not urlsplit(SUPABASE_URL).hostname):
    raise RuntimeError("SUPABASE_URL must use HTTPS.")
if PUBLIC_BETA and (AUTH_MODE != "supabase" or not APP_ORIGIN.startswith("https://") or not TURNSTILE_SECRET_KEY):
    raise RuntimeError("Public beta requires Supabase mode, HTTPS and Turnstile.")
