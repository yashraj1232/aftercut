# Next tasks, in priority order

1. Have the user try `/login` with the password they entered themselves. Supabase currently reports 1 Auth user and 1 verified user; do not request another email/signup. If login fails, ask for only the displayed error text, never credentials or tokens.
2. Before owner assignment, get explicit guardian confirmation that this verified account is the intended Aftercut owner. Then obtain its Auth UUID and run `supabase/assign_owner.sql` with that UUID replacing the placeholder. Never assign owner based on the Supabase dashboard login alone.
3. User reports SMTP settings were entered, but Aftercut displayed a generic signup email error. Do not retry signup; verify Supabase Auth logs and use one password-recovery email for the existing verified account only after confirming Brevo SMTP is saved. Do not ask for keys/tokens. Google login stays disabled until a guardian creates a Google OAuth web client and configures its Client ID/Secret in Supabase Auth > Sign In / Providers.
4. Exercise hosted credit period creation, 15-credit allowance, concurrent last-credit reservation, success consumption, failed/cancelled release and owner unlimited behavior using separate test users/sessions. Keep local PGlite checks as supplemental evidence.
5. Add focused regression tests for YouTube size/duration limits and CAPTCHA forwarding. Process one user-provided/authorized YouTube video end-to-end.
6. Improve manual re-render cancellation/thermal supervision, stuck-job recovery, ETA and log rotation; run measured hardware tests.
7. Public launch remains blocked under the zero-cost requirement. Netlify cannot run the Python worker, its external proxy times out after 26 seconds, Cloudflare public video-delivery rules conflict with media, and ngrok Free is capped at 1 GB/month outbound. Do not configure a public tunnel or Supabase redirects until a same-origin API/media architecture with adequate capacity is selected. Keep `PUBLIC_BETA=false` and payments disabled.
8. Billing adapters/webhooks, storage quotas, distributed rate limiting, pagination and durable analytics remain future work.

GitHub backup is complete at `https://github.com/yashraj1232/aftercut` (`master`, currently tracking `origin/master`). No source edits are pending from the backup step. Continue with the numbered next tasks above.
