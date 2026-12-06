# Continuation prompt

Continue the Aftercut SaaS conversion in this directory. Read PROJECT_STATUS.md, TODO.md, ERRORS.md and ARCHITECTURE.md first. Preserve the existing Python/FFmpeg/Whisper clipping implementation and browser design.

The user requires Supabase authentication, verified users with 15 monthly video credits using atomic PostgreSQL reservations, a verified owner with unlimited credits, isolated user projects, a protected admin panel, job cancellation/recovery, and disabled subscription billing preparations. Do not enable real payments or deploy publicly. Use no paid APIs. The user chose setup instructions for a new free Supabase project, so external setup is pending.

Maintain these six .ai-handoff files after every major phase. Do not claim external integration tests passed without running them. Never commit secrets, recordings, tokens, runtime DBs or downloaded model/executable binaries. Inspect targeted source files and Git diffs instead of rescanning media folders.

Initial exact next step is implementation of Supabase schema and atomic credit functions. Existing baseline has been backed up under workspace work/aftercut-backup-20261206-225702.
