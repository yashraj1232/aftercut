# Project status — 7 December 2026

Aftercut is an existing local AI clipping SaaS project. Preserve its editor, upload/authorized YouTube flow, local analysis, captions, reframe and export. Do not rebuild it. Payments and public deployment remain disabled.

Supabase is now connected to the local server: the project URL and current publishable/opaque server key are in the ignored `outputs/aftercut/.env`, and `AUTH_MODE=supabase`. Never print or commit `.env`. Supabase Auth settings returned HTTP 200: email auth is enabled, Google is disabled, and email confirmation is required. Migrations `001_saas.sql` and `002_admin_stats.sql` were applied; target tables were verified in the project. A service-key read of the empty profiles table succeeded; the equivalent publishable-key read was denied by RLS as expected.

Local verification on 7 Dec: Python security tests 12/12 passed; `/api/health` returned 200; `/login` and `/signup` returned 200; `/api/config` reports configured Supabase and Google disabled; `/dashboard` redirected 303 to `/login`; service-role REST read returned 200; `git diff --check` passed. Browser confirmed signup shows the 12-character password rule and explains Google is unavailable.

The app is running at `http://127.0.0.1:8766/`. Use `python -B server.py` from the project root. Backup: `work/aftercut-backup-20261206-225702`. Baseline Supabase checkpoint: `d3a0973`; the signup fix is saved in the next local checkpoint (see `git log`).

Processing remains one laptop worker. NVENC API/driver mismatch falls back to CPU. GTA VI-specific detection has not been tested on actual GTA VI footage.

Auth diagnosis and fix (7 Dec): email confirmation is enabled. Supabase Site URL was incorrectly `http://localhost:3000` and the redirect allowlist was empty. With guardian approval, Site URL is now `http://127.0.0.1:8766` and the only redirect URL is `http://127.0.0.1:8766/auth/callback`. The local app has been restarted. Google OAuth remains disabled because no provider client is configured. No Aftercut user exists yet; email signup/verification, reset, refresh/logout, owner assignment and hosted credit checks remain untested. Default Supabase SMTP may limit deliveries to project-team addresses; set up a suitable sender if verification mail is not delivered.
