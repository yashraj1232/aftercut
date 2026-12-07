# Security verification — 6 December 2026

Status: local beta foundation, **not approved for public deployment**.

`python -B -m unittest discover -s tests -v`: 10/10 passed on Windows. Covers DPAPI token encryption, secure cookie flags, unverified-session rejection, URL allowlisting, disabled billing, actual subprocess cancellation, mocked-identity tenant isolation for projects/media/render status, protected byte-range downloads, CSRF/origin rejection, regular-user admin denial, unauthenticated media and traversal rejection.

`node tests/credit_database.cjs`: passed both SQL migrations in PGlite (PostgreSQL WASM). Tested verified allocation of 15, reservation and completion idempotency, overlapping admission, failed/cancelled refund, exhaustion, monthly renewal, unlimited owner, RLS, protected roles/RPC, admin settings/credits/suspension/audit. PGlite serializes engine calls; this does not replace a real multi-connection Supabase concurrency test. Auth schema and identities in these tests are fixtures.

Implemented: backend-only role assignment, own-row RLS reads, service-only mutations, atomic credit ledger, HttpOnly same-site opaque sessions, Windows DPAPI token storage, explicit origin/custom-header checks, restrictive CSP/security headers, constrained file/URL routes, bounded requests/uploads/duration/queue, child-process cancellation, disk/temperature checks, sanitized client errors, owner-protected administration, disabled payment endpoints. Supabase's current opaque publishable/secret API keys are supported; secret keys go only in server configuration and only in the `apikey` header. Legacy JWT keys remain supported. Account deletion removes owned media before deleting the auth account; interrupted deletion can require retry. Legacy local media is preserved and visible only to the owner after enabling Supabase.

Remaining release gates:

- Live Google/email/CAPTCHA/SMTP/session-refresh tests, hosted RLS and multi-connection credit races require the user's free project.
- No independent penetration test or hostile-file sandbox audit. FFmpeg/yt-dlp run as child processes under the Windows account, not an OS sandbox. Use a dedicated restricted Windows account before any external beta.
- The standard-library HTTP server is intended for local development. Harden proxy timeouts, request limits, TLS, rate limits and service recovery before public use; no unrestricted laptop exposure.
- Rate limits and traffic counters are in memory and per process. No distributed rate limit, device fingerprinting or guaranteed multi-account-abuse prevention. CAPTCHA, verified email, one active input per user and bounded queue provide proportionate initial controls.
- Retention runs hourly while the app is running and only for Supabase-associated terminal projects. Local legacy recordings are never automatically removed. Manual exports also need scoped cancellation/thermal supervision before public load testing.
- Payment gateways/webhook verification and hosted backup restoration remain unimplemented/untested. All payment routes reject requests.
- Privacy, terms and copyright pages are editable operational drafts; operator identity/contact and public-launch review remain necessary.

No secret values, private recordings, session databases or model binaries should be committed. `.env.example` contains empty placeholders only.
