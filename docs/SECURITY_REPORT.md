# Security verification — 7 December 2026

Status: local beta foundation. The user requested a live launch on 7 December, but public release is **blocked by the release gates below**; no public URL or tunnel has been created.

Latest local checks on 7 December: `python -B -m unittest discover -s tests -v`: 15/15 passed on Windows; `node --check static/site.js` and `git diff --check` passed. This is unit/security regression coverage, not a penetration test or release certification. It covers DPAPI token encryption, secure cookie flags, unverified-session rejection, URL allowlisting, disabled billing, actual subprocess cancellation, mocked-identity tenant isolation for projects/media/render status, protected byte-range downloads, CSRF/origin rejection, regular-user admin denial, unauthenticated media and traversal rejection.

Deployment preflight: `PUBLIC_BETA=false`; `APP_ORIGIN=http://127.0.0.1:8766`; Turnstile site and secret keys are absent; `cloudflared` is not installed. Python binds only to `127.0.0.1`. No public host, connected domain, tunnel, or production origin is configured.

`node tests/credit_database.cjs`: passed both SQL migrations in PGlite (PostgreSQL WASM). Tested verified allocation of 15, reservation and completion idempotency, overlapping admission, failed/cancelled refund, exhaustion, monthly renewal, unlimited owner, RLS, protected roles/RPC, admin settings/credits/suspension/audit. PGlite serializes engine calls; this does not replace a real multi-connection Supabase concurrency test. Auth schema and identities in these tests are fixtures.

Implemented: backend-only role assignment, own-row RLS reads, service-only mutations, atomic credit ledger, HttpOnly same-site opaque sessions, Windows DPAPI token storage, explicit origin/custom-header checks, restrictive CSP/security headers, constrained file/URL routes, bounded requests/uploads/duration/queue, child-process cancellation, disk/temperature checks, sanitized client errors, owner-protected administration, disabled payment endpoints. Supabase's current opaque publishable/secret API keys are supported; secret keys go only in server configuration and only in the `apikey` header. Legacy JWT keys remain supported. Account deletion removes owned media before deleting the auth account; interrupted deletion can require retry. Legacy local media is preserved and visible only to the owner after enabling Supabase.

Remaining release gates:

- Guardian-managed HTTPS domain/origin, Turnstile configuration, matching Supabase redirect allowlist and SMTP delivery test are not complete. `PUBLIC_BETA` must stay false until these are configured and verified.
- Live Google/email/CAPTCHA/SMTP/session-refresh tests, hosted RLS and multi-connection credit races require the user's free project.
- No independent penetration test or hostile-file sandbox audit. FFmpeg/yt-dlp run as child processes under the Windows account, not an OS sandbox. Use a dedicated restricted Windows account before any external beta.
- The standard-library HTTP server is intended for local development. Harden proxy timeouts, request limits, TLS, rate limits and service recovery before public use; no unrestricted laptop exposure.
- Rate limits and traffic counters are in memory and per process. No distributed rate limit, device fingerprinting or guaranteed multi-account-abuse prevention. CAPTCHA, verified email, one active input per user and bounded queue provide proportionate initial controls.
- Retention runs hourly while the app is running and only for Supabase-associated terminal projects. Local legacy recordings are never automatically removed. Manual exports also need scoped cancellation/thermal supervision before public load testing.
- Payment gateways/webhook verification and hosted backup restoration remain unimplemented/untested. All payment routes reject requests.
- Privacy, terms and copyright pages are editable operational drafts; operator identity/contact and public-launch review remain necessary.

No secret values, private recordings, session databases or model binaries should be committed. `.env.example` contains empty placeholders only.

## Deployment preflight — 7 December 2026

Re-ran `python -B -m unittest discover -s tests -v`: 15/15 passed after fixing a repeatable Windows child-process cancellation delay. Cancellation now attempts a bounded process-tree kill and falls back to terminating the direct child. Both `node --check static/site.js` and `node --check static/studio.js` passed. `npm run test:database` passed using the pinned PGlite 0.6.1 dependency installed in a separate temporary workspace; the project tree was not given a `node_modules` directory. `git diff --check` passed with a line-ending warning for `resources.py`.

A filename-only credential-pattern scan found no matches in tracked files or available Git history. `.env` was not printed or added to the scan output. The local HTTP site did not answer during preflight, so homepage, auth, responsive layout, and live API behavior were not verified in a browser. GitHub visibility and Netlify account settings were not independently verified; GitHub CLI/Netlify CLI are absent, and outbound GitHub DNS resolution failed.

Public deployment remains blocked. The current static frontend depends on same-origin Python routes and protected video transfers; Netlify's external proxy timeout and free tunnel bandwidth/terms do not meet the app's 8 GB upload and media-delivery requirements. No Netlify configuration, Supabase redirect change, tunnel, or public exposure was made. See `DEPLOYMENT.md` for the current tunnel review.
