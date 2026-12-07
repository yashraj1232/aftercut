# Next tasks, in priority order

1. On the open local `/signup` page, have the owner enter their authorized email and a 12–128 character password, then complete email verification. If mail is not delivered, have the guardian configure a suitable SMTP sender in Supabase. Do not share keys or passwords in chat.
2. After that account is verified, get its Auth user UUID and run `supabase/assign_owner.sql` with that UUID replacing the placeholder. Never assign owner based on the Supabase dashboard login unless it is confirmed to be the intended Aftercut owner.
3. Test email signup/login, confirmation, forgot/reset password, refresh/logout, protected routes, account deletion and two-user RLS isolation. Google login stays unavailable until a guardian configures a Google OAuth web client in Supabase Auth > Sign In / Providers.
4. Exercise hosted credit period creation, 15-credit allowance, concurrent last-credit reservation, success consumption, failed/cancelled release and owner unlimited behavior using separate test users/sessions. Keep local PGlite checks as supplemental evidence.
5. Add focused regression tests for YouTube size/duration limits and CAPTCHA forwarding. Process one user-provided/authorized YouTube video end-to-end.
6. Improve manual re-render cancellation/thermal supervision, stuck-job recovery, ETA and log rotation; run measured hardware tests.
7. Before public beta, isolate the processor, harden the reverse proxy, complete security and backup-restore review. Keep payments and public deployment disabled pending separate approvals and provider verification.
8. Billing adapters/webhooks, storage quotas, distributed rate limiting, pagination and durable analytics remain future work.
