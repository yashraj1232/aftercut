# Continue the existing Aftercut project

Read this file plus `PROJECT_STATUS.md`, `TODO.md`, `ERRORS.md`, `ARCHITECTURE.md`, `COMPLETED.md` before editing. Continue targeted work; do not rebuild the app, repeat completed UI work, scan private media, delete recordings, or expose secrets.

Project: `C:/Users/yashr/Documents/Codex/2026-12-06/referenced-chatgpt-conversation-this-is-an/outputs/aftercut`. Pre-change source backup: sibling workspace `work/aftercut-backup-20261206-225702`. Git baseline `cb8dd94`; inspect `git log -1` for current safe checkpoint. No remote push/deployment/payment activation.

Product is a local AI clipping website with authorized YouTube import, portrait highlight selection, captions, preview and export. GTA VI-specific detection is untested. Local mode remains usable while Supabase is pending. User chose instructions to create a new free Supabase project; credentials must stay in local `.env`, never chat. Follow `docs/SETUP.md`.

Foundation already implemented: preserved editor, SaaS landing/dashboard/admin, Supabase migration/RLS, email+Google PKCE server auth, 15 verified-user monthly atomic credits, owner assignment script, jobs/cancel/recovery, security boundary, metrics, disabled billing. Do not repeat implementation unless a concrete test uncovers a bug. Real payments and public deployment must remain off.

Modified paths are listed in `MODIFIED_FILES.txt`. Main edited files: `server.py`, `pipeline.py`, `youtube.py`, `static/index.html`, `static/studio.js`; new auth/config/saas/resources modules, site UI, synthetic demo, Supabase migrations, tests, documentation and workflow. `.env`, runtime/session data, recordings, model binaries and `.exe` are ignored. Development-only dependencies: PGlite 0.6.1, Playwright-core 1.65.2. No runtime package install required.

Latest actual results: Python security 10/10; PGlite migrations, credits/refunds/month boundary/owner/RLS/admin checks pass; Edge browser 19 pages, 404, mobile, synthetic analysis/playback/720p H.264 download/cancel/delete/payment lock, no JS errors. 44-sec synthetic analyses took ~59–62 sec. FFmpeg NVENC mismatch falls back to CPU. Live Supabase/authorized YouTube full workflow pending.

Commands in project directory: `python -B server.py --open`; `python -B -m unittest discover -s tests -v`; after `npm ci`, `npm run test:database`; for browser verification run test server `python -B server.py --port 8768 --data ../../work/saas-test-recordings`, then `node tests/browser.cjs` with Microsoft Edge and FFmpeg available. Avoid starting a second worker on the same media folder.

Exact next work: user's free Supabase setup using `docs/SETUP.md`, then live two-user/owner authentication, RLS and atomic concurrency checks. Then focused tests for new YouTube duration/size caps and CAPTCHA handling. See prioritized TODO for remaining release gates. Keep all six handoff files current and checkpoint only after secret and recording scan.
