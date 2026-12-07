# Next tasks, in priority order

1. Have the user try `/login` with the password they entered themselves. Supabase currently reports 1 Auth user and 1 verified user; do not request another email/signup. If login fails, ask for only the displayed error text, never credentials or tokens.
2. Before owner assignment, get explicit guardian confirmation that this verified account is the intended Aftercut owner. Then obtain its Auth UUID and run `supabase/assign_owner.sql` with that UUID replacing the placeholder. Never assign owner based on the Supabase dashboard login alone.
3. Test default-template email confirmation and password recovery end to end. Supabase currently shows its locked default email template; custom SMTP is needed to edit templates or send to non-team addresses. Google login stays disabled until a guardian creates a Google OAuth web client and configures its Client ID/Secret in Supabase Auth > Sign In / Providers.
4. Exercise hosted credit period creation, 15-credit allowance, concurrent last-credit reservation, success consumption, failed/cancelled release and owner unlimited behavior using separate test users/sessions. Keep local PGlite checks as supplemental evidence.
5. Add focused regression tests for YouTube size/duration limits and CAPTCHA forwarding. Process one user-provided/authorized YouTube video end-to-end.
6. Improve manual re-render cancellation/thermal supervision, stuck-job recovery, ETA and log rotation; run measured hardware tests.
7. Before public beta, isolate the processor, harden the reverse proxy, complete security and backup-restore review. Keep payments and public deployment disabled pending separate approvals and provider verification.
8. Billing adapters/webhooks, storage quotas, distributed rate limiting, pagination and durable analytics remain future work.
