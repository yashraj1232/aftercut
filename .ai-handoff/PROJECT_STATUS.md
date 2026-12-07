# Project status — 7 December 2026

Aftercut is an existing local AI clipping SaaS project. Preserve its editor, upload/authorized YouTube flow, local analysis, captions, reframe and export. Do not rebuild it. Payments and public deployment remain disabled.

Supabase is now connected to the local server: the project URL and current publishable/opaque server key are in the ignored `outputs/aftercut/.env`, and `AUTH_MODE=supabase`. Never print or commit `.env`. Supabase Auth settings returned HTTP 200: email auth is enabled, Google is disabled, and email confirmation is required. Migrations `001_saas.sql` and `002_admin_stats.sql` were applied; target tables were verified in the project. A service-key read of the empty profiles table succeeded; the equivalent publishable-key read was denied by RLS as expected.

Local verification on 7 Dec: Python security tests 15/15 passed; targeted Windows CSRF/range test passed on isolated rerun; `node --check static/site.js` and `git diff --check` passed. `/login` returned 200; `/api/config` reports `auth_mode=supabase` and Google disabled; the served `/static/site.js` contains the disabled Google button and setup note. Added secure server handling for the URL-fragment session from Supabase's default confirmation/recovery email; unit test verifies Supabase validates the bearer token before an HttpOnly app session is stored.

Google login remains unconfigured. The auth page now shows a disabled Google button and tells users to use their Aftercut email/password until the guardian adds a Google OAuth web client to Supabase.

Signup email: user reports entering Brevo SMTP settings directly in Supabase, but Aftercut returned a generic signup email error; successful delivery is unverified. Inspect Supabase Auth logs before any retry. The app already has one verified account. Never place SMTP credentials in chat, repo or app `.env`.

Public hosting preflight (7 Dec): user requests a live launch. Latest Python security suite passes 15/15; `node --check static/site.js` and `git diff --check` pass. Runtime reports `PUBLIC_BETA=false`, `APP_ORIGIN=http://127.0.0.1:8766`, no Turnstile keys, and `cloudflared` unavailable. No public tunnel/domain has been made. Keep local while required HTTPS origin, guardian-managed domain, CAPTCHA, hosted checks and deployment hardening remain incomplete. See `docs/DEPLOYMENT.md` and `docs/SECURITY_REPORT.md`.

The app previously ran at `http://127.0.0.1:8766/`. Use `python -B server.py` from the project root. The 7 Dec 2026 preflight could not reach the local server. Existing backup: `work/aftercut-backup-20261206-225702`. Fresh source backup: `work/aftercut-backup-predeploy-20261207-220345`.

Processing remains one laptop worker. NVENC API/driver mismatch falls back to CPU. GTA VI-specific detection has not been tested on actual GTA VI footage.

Auth diagnosis and fix (7 Dec): email confirmation is enabled. Supabase Site URL was incorrectly `http://localhost:3000` and the redirect allowlist was empty. With guardian approval, Site URL is now `http://127.0.0.1:8766` and the only redirect URL is `http://127.0.0.1:8766/auth/callback`. The project uses the locked default `{{ .ConfirmationURL }}` email template, which returns tokens in the URL fragment; the old callback ignored that fragment. The callback now accepts and validates default implicit-flow tokens as well as custom `token_hash` links and the existing Google OAuth `code` flow. Screenshots showed the project's email-send rate limit. The built-in sender currently permits 2 emails/hour for the whole project and only delivers to team addresses; wait for reset and avoid repeated attempts. An invalid callback may still leave the email verified, so try login before signing up again. Google OAuth remains disabled because no provider client is configured. Live auth, owner assignment and hosted credit checks remain untested.

After the screenshots, a read-only Supabase count query returned 1 Auth user and 1 verified user. No email or user UUID was queried. The local server was restarted with the callback fix. User still needs to try login themselves; owner assignment awaits identity and guardian confirmation.

## GitHub backup — 7 Dec 2026
Created the private repository `https://github.com/yashraj1232/aftercut` and pushed local checkpoint `970c1f9` on branch `master`. GitHub was reloaded and showed the repository as Private with the project tree and `.ai-handoff` files. `.env` remains Git-ignored and was not pushed. A targeted scan of tracked files and history found no matches for Supabase secret-key, Brevo, Stripe live/test, JWT, or private-key token patterns. The local tree was clean and tracking `origin/master` after push.
