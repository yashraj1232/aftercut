# Next tasks, in priority order

1. Follow `docs/SETUP.md` to create a new free Supabase project, run migrations 001/002, configure `.env`, email templates/SMTP, Google OAuth and Supabase CAPTCHA. Do not share credentials in chat.
2. Verify live email/Google signup, email verification, recovery, refresh/logout, RLS and two-user isolation. Test two ordinary users racing for last credit using independent database sessions; verify failed/cancel refunds and owner unlimited.
3. Add targeted tests for recent YouTube size/duration caps and single-use CAPTCHA forwarding. Complete one authorized user-provided YouTube video from import through export.
4. Apply cancellation/thermal supervision to manual re-render jobs; test stuck settlement and partial account deletion recovery. Add measured ETA and log rotation.
5. Before external beta, isolate processing under a restricted Windows account, harden reverse proxy/request limits, run sustained hardware and multi-user tests, conduct security review and test backup restore.
6. Billing still needs actual adapters, signed webhook verification, checkout/refunds/renewals/invoices and paid entitlements. Keep disabled until eligible merchant setup, tests and explicit approval.
7. Optional scaling: admin pagination, durable traffic analytics, storage quotas and distributed rate limits. Public deployment and remote repository push require separate review/authorization.
