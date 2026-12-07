# Continue Aftercut without restarting

Work in the existing project at `C:/Users/yashr/Documents/Codex/2026-12-06/referenced-chatgpt-conversation-this-is-an/outputs/aftercut`. Read this file and all other `.ai-handoff/*.md` files first. Inspect only relevant paths and current Git status. Preserve the existing product and AI clipping pipeline; do not rebuild, scan private recordings, or repeat completed UI work.

The free Supabase project is already connected. `outputs/aftercut/.env` is Git-ignored, contains the project's URL/current publishable key/opaque server key, and has `AUTH_MODE=supabase`. Never print, display, copy into chat, or commit it. The guardian approved local use of the server key. Migrations `001_saas.sql` and `002_admin_stats.sql` are already applied. Do not rerun them. Email auth is enabled and requires verification; Google auth is disabled. Payments and public deployment remain off.

Current evidence (7 Dec 2026): Python security tests 11/11 pass; local health `/api/health` 200; `/login` 200; `/dashboard` unauthenticated redirects 303 to `/login`; Supabase public Auth settings 200; service-key read of profiles 200 with zero rows; publishable-key read denied by RLS; `git diff --check` passes. The app server is running at `http://127.0.0.1:8766/` (`python -B server.py` to start when stopped).

Next exact task: have the user create and verify the intended Aftercut owner account from `/signup`, then obtain that account's Auth UUID and run `supabase/assign_owner.sql` with the placeholder replaced. Confirm the identity with the user before owner assignment. Then test verified email login, reset/refresh/logout, tenant RLS and credit behavior. Google login needs a Supabase-configured Google OAuth client; do not ask for secrets in chat.

Relevant paths: `config.py`, `accounts.py`, `server.py`, `supabase/migrations/001_saas.sql`, `supabase/migrations/002_admin_stats.sql`, `supabase/assign_owner.sql`, `docs/SETUP.md`, and `tests/test_security.py`. Current safe checkpoint is `aab89a8` (`Connect Aftercut to Supabase`). Check `git status` before the next checkpoint. `.env` is ignored. Keep the payments lock and deployment approval gate intact. Don't download copyrighted game footage/assets; only process authorized footage.

Commands: `python -B -m unittest discover -s tests -v`; `python -B server.py`. Update handoff files after each major step and commit a safe checkpoint without credentials or user media.
