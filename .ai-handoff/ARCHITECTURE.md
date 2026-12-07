# Architecture

Project root: `outputs/aftercut`. Python standard-library server binds loopback port 8766.

- `server.py`: HTTP routes, session gates, uploads, protected media, queue and job recovery.
- `pipeline.py`, `youtube.py`: local FFmpeg analysis/captions/reframe/export and authorized YouTube URL processing.
- `config.py`: reads ignored `.env`; current keys are `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, `AUTH_MODE=supabase`. Legacy key aliases remain supported. Keep the secret key server-side only.
- `accounts.py`: Supabase Auth + PostgREST/RPC. Opaque `sb_secret_` keys are sent as `apikey` only; authenticated API calls use the user's bearer token. Local opaque sessions are stored in SQLite and protected by Windows DPAPI.
- Auth configuration: Supabase Site URL is `http://127.0.0.1:8766`; only the exact local `/auth/callback` URL is allowed. `/api/config` exposes whether Google OAuth is enabled (never credentials); the signup UI hides the Google action unless enabled. Callback handles OAuth `code`, custom email `token_hash`, and default Supabase confirmation/recovery URL fragments. Fragment tokens are removed from browser history and POSTed same-origin; `Accounts.create_session()` validates the access token with Supabase and stores tokens only in DPAPI-protected SQLite behind an HttpOnly cookie.
- `saas.py`, `resources.py`: account/credit/admin entitlements, billing lock, queue limits, CPU/GPU/disk/thermal metrics.
- `supabase/migrations/001_saas.sql` and `002_admin_stats.sql`: applied to the connected project. RLS is enabled; mutations are server-only RPCs. `supabase/assign_owner.sql` is intentionally separate and still has a placeholder UUID.
- `.ai-handoff/`: status and continuation notes. `.env`, runtime sessions, recordings, models and bundled downloader are excluded from Git.

Commands from project root: `python -B server.py`; tests: `python -B -m unittest discover -s tests -v`. No new runtime dependency was installed. Existing development checks include PGlite 0.6.1 and Playwright-core 1.65.2. Unreal is unnecessary for this browser-native site.

The app is local-only. Payments are disabled; do not expose it publicly without a separate security review and user approval.
- Git backup: private remote `https://github.com/yashraj1232/aftercut`, branch `master`. Handoff docs and source are tracked; `.env`, sessions, recordings and user media are excluded. Initial remote checkpoint: `970c1f9` (7 Dec 2026).
