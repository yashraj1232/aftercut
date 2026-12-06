# Architecture

Project root: `outputs/aftercut` in the current workspace. Python stdlib server binds loopback port 8766. No production Python/npm dependency added.

- `server.py`: routes, upload, protected media, job queue/state/recovery.
- `pipeline.py`: local FFmpeg activity/audio analysis, Whisper/Silero captions, crop and render. `youtube.py`: authorized URL normalization and bundled yt-dlp.
- `config.py`: excluded `.env`; `accounts.py`: Supabase Auth/PostgREST, SQLite sessions encrypted by Windows DPAPI.
- `saas.py`: account/dashboard/admin, access control, limits, billing lock and deletion. `resources.py`: process cancellation, thermal/disk checks, Windows/NVIDIA metrics.
- `supabase/migrations/001_saas.sql`, `002_admin_stats.sql`: run in order once on a new project. `supabase/assign_owner.sql`: operator assigns verified owner UUID.
- `static/site.*`: landing/account/admin/legal. `static/index.html`, `studio.js`, `studio.css`: existing editor.
- `demo/` and `static/demo-*.mp4`: original synthetic media. `recordings/` and `runtime/` are private/ignored.
- `tests/`: standard-library security suite, PGlite credit/RLS checks, Playwright browser workflow. `.github/workflows/checks.yml` is prepared but no remote CI has run.
- `docs/`: free-project setup and deployment/security/performance/billing notes. `.ai-handoff/`: progress and continuation.

Installed locally: Python 3.13.17, FFmpeg/FFprobe 9.1, Node.js, small existing Whisper/Silero models. Verification tools: PGlite 0.6.1 and Playwright-core 1.65.2 (pinned in `package-lock.json`; previous environment caches under workspace `work/`). Unreal was found but is unnecessary for the browser-native presentation.
