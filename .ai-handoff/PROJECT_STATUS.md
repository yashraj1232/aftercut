# Project status — 7 December 2026

Aftercut is an existing local AI clipping SaaS project. Preserve its editor, upload/authorized YouTube flow, local analysis, captions, reframe and export. Do not rebuild it. Payments and public deployment remain disabled.

Supabase is now connected to the local server: the project URL and current publishable/opaque server key are in the ignored `outputs/aftercut/.env`, and `AUTH_MODE=supabase`. Never print or commit `.env`. Supabase Auth settings returned HTTP 200: email auth is enabled, Google is disabled, and email confirmation is required. Migrations `001_saas.sql` and `002_admin_stats.sql` were applied; target tables were verified in the project. A service-key read of the empty profiles table succeeded; the equivalent publishable-key read was denied by RLS as expected.

Local verification on 7 Dec: Python security tests 11/11 passed; `/api/health` returned 200; `/login` returned 200; `/dashboard` redirected 303 to `/login`; Supabase email settings returned 200; service-role REST read returned 200; `git diff --check` passed (only Git LF/CRLF notices). Live signup/email verification, refresh/logout, Google OAuth, owner assignment, multi-user isolation and hosted concurrency are still untested.

The app is running at `http://127.0.0.1:8766/`. Use `python -B server.py` from the project root. Backup: `work/aftercut-backup-20261206-225702`. Current safe Git checkpoint: `aab89a8` (`Connect Aftercut to Supabase`). Previous baseline: `cbb0714`.

Processing remains one laptop worker. NVENC API/driver mismatch falls back to CPU. GTA VI-specific detection has not been tested on actual GTA VI footage.
