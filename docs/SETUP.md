# Free Supabase setup

The local studio works without Supabase. Accounts, hosted credits and administration require this setup. No project or external account was created automatically. Do not post keys in chat.

Before creating third-party accounts or enabling external services, check that the provider allows your age and ask a parent or guardian to help where needed. Keep the project free; no card or paid plan is needed for this local setup. Do not activate billing or publish the site as part of setup.

1. Create a new **Free** project at https://supabase.com/dashboard. Save its database password privately. Do not enable a paid plan. Review the current free quotas in the dashboard; video files stay on this PC, not in Supabase Storage.
2. In the SQL editor run `supabase/migrations/001_saas.sql`, then `002_admin_stats.sql`, once each, in order. These are initial migrations for a new project, not scripts to rerun against an existing populated schema. Save successful execution results privately.
3. Copy `.env.example` to `.env` in this directory. Keep `PUBLIC_BETA=false`. Set `SUPABASE_URL` to the project HTTPS URL, `SUPABASE_PUBLISHABLE_KEY` to the project publishable key, and `SUPABASE_SECRET_KEY` to the server-only secret key from Project Settings > API Keys. Never put the secret key in browser code or commit `.env`. Older `SUPABASE_ANON_KEY` and `SUPABASE_SERVICE_ROLE_KEY` names remain supported for legacy projects.
4. In Authentication, keep email confirmation enabled and configure a minimum password length of 12. Set Site URL to `http://127.0.0.1:8766` and add the exact redirect URL `http://127.0.0.1:8766/auth/callback`.
5. The app handles Supabase's default confirmation links and their URL-fragment sessions. No email template edit is required for signup or password reset. If custom SMTP is configured and templates become editable, use these server-side link targets:

   Confirm signup: `{{ .SiteURL }}/auth/callback?token_hash={{ .TokenHash }}&type=email`

   Reset password: `{{ .SiteURL }}/auth/callback?token_hash={{ .TokenHash }}&type=recovery`

   Token hashes are exchanged on the server; default-template access/refresh tokens are submitted to the local server and stored in protected session storage, never browser localStorage. Supabase's built-in email sender currently allows 2 emails per hour across a project and only sends to project-team addresses; use custom SMTP for broader delivery. See [Supabase email templates](https://supabase.com/docs/guides/auth/auth-email-templates) and [SMTP restrictions](https://supabase.com/docs/guides/auth/auth-smtp).
6. For Google sign-in, create an OAuth web client in Google Cloud, configure its consent screen/test users, and use your Supabase project's displayed provider callback URL as the authorized Google redirect URI. Enable Google in Supabase and enter that client ID/secret there. No Google secret belongs in this frontend. Follow [Supabase Google setup](https://supabase.com/docs/guides/auth/social-sign-in/auth-google).
7. Supabase's default SMTP is limited to project-team addresses and is unsuitable for general signup. Test with your own permitted address initially. Configure a suitable SMTP sender before inviting outside email users, checking free limits and sender/domain requirements yourself. No paid sender has been activated. [SMTP restrictions](https://supabase.com/docs/guides/auth/auth-smtp).
8. For bot protection, create a Cloudflare Turnstile widget for your allowed host, set both Turnstile values in `.env`, and enable **Turnstile CAPTCHA in Supabase Auth** with the same secret. Password signup/login/recovery forward the token to Supabase for one verification; Google initiation is verified by this server. Do not disable provider CAPTCHA for a public beta. [Supabase CAPTCHA configuration](https://supabase.com/docs/guides/auth/auth-captcha).
9. Stop the local server with Ctrl+C, set `AUTH_MODE=supabase`, then run `python -B server.py --open`. Keep the same Windows user account, which protects stored sessions with DPAPI.
10. Sign up and verify the owner email. In Supabase Authentication > Users copy that user's UUID. Replace only the zero UUID in `supabase/assign_owner.sql` and run the script in the SQL editor. Never identify the owner using browser metadata or an editable email field. The verified owner now has unlimited credits, subject to queue/hardware limits.

## Acceptance checks after configuration

Use two separate verified ordinary accounts and the owner. Check signup, Google login (after provider setup), confirmation, recovery, reset, logout and session persistence. A new verified ordinary account must show 15 available, zero reserved and consumed. Start one sample: reserved becomes one; success consumes exactly one regardless of clip count. Cancel or fail another input: reserved returns to zero without consumption. Test cross-account project/media URLs, admin denial, owner unlimited, credit exhaustion, and a server restart during processing. Inspect the SQL ledger. Payments must return 403. The Supabase project is configured, but these hosted checks have **not** been run; no test user exists yet.

Periods are UTC calendar months: first day at 00:00 UTC to next first day, with no rollover. The dashboard shows the precise reset timestamp in the browser's local time. Changing the default limit applies to future periods; an explicit admin credit adjustment changes the current allowance safely.

Keep public deployment disabled until these checks, production hardening and explicit owner approval are complete. See `DEPLOYMENT.md` and `SECURITY_REPORT.md`.
