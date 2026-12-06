# Project status — 6 December 2026

Aftercut local SaaS foundation recovered and advanced. Original clipping editor, files, local models and source assets remain. No Supabase project is configured; user selected a new free project and setup is documented in `docs/SETUP.md`. Payments and public deployment stay disabled. No external service, payment or remote push was activated.

Latest checks: 10/10 Python security tests passed. PGlite PostgreSQL migration/credit/RLS/admin assertions passed. Edge browser workflow passed 19 routes, custom 404, mobile layouts, real synthetic clip generation/playback/720p export, cancellation, deletion and checkout lock with zero JS errors. The website is served at `http://127.0.0.1:8766/`. Test instance on 8768 also verified. Live Supabase login/RLS/multi-connection race is untested without project setup.

Backup before SaaS conversion: `work/aftercut-backup-20261206-225702`. Git baseline was `cb8dd94`; inspect `git log -1` for the saved SaaS milestone. `.env`, runtime sessions, model binaries, downloader executable and private recordings are excluded. Exact tracked changes are in `MODIFIED_FILES.txt`.

Analysis/render runs on one laptop worker. Recent 44-second synthetic analyses took about 59–62 seconds. NVENC driver/API mismatch triggers working CPU fallback. No GTA VI event detector claim; only general gameplay activity heuristics have been exercised on synthetic footage.
