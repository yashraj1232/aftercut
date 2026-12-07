# Known issues and unresolved work

- Supabase bootstrap is complete, but app email signup/verification and password recovery have not been exercised with an authorized mailbox. Email confirmation is required; Google OAuth is not configured.
- No Aftercut Auth user has been confirmed as the owner and `assign_owner.sql` has not been run. Owner access remains pending a verified user UUID.
- Hosted two-user RLS, monthly-credit boundary, concurrent reservation and credit-refund behavior remain untested. Local Python suite passed 11/11; previous PGlite/browser checks are documented in `PROJECT_STATUS.md`.
- Supabase SQL editor initially appended a second migration to the previous script. The combined rerun failed safely at `profiles already exists`; migration 001 had already succeeded. The editor was cleared, migration 002 then succeeded standalone, and target tables were verified. No unresolved schema error remains.
- NVENC is unavailable with the current driver/API mismatch; CPU encoding works. YouTube duration/size and CAPTCHA handling need focused tests. No OS sandbox, distributed limiter, calibrated ETA or hard memory ceiling yet.
- Real payment adapters/webhooks are not implemented. Payment endpoints stay disabled; public deployment is off. Legal pages still need operator details and review before launch.
