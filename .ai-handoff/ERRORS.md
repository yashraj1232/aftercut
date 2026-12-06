# Known issues and gaps

- No Supabase project exists yet; live authentication, CAPTCHA/email providers, hosted RLS and independent-connection race testing remain pending.
- PGlite checks exercise PostgreSQL migrations with fixture identities, but its single engine is not a substitute for hosted multi-connection concurrency tests.
- NVENC unavailable with current driver: FFmpeg needs NVENC API 13.1; driver exposes 13.0. CPU libx264 fallback works. No automatic driver change.
- Recent YouTube configured max-size/duration arguments and password CAPTCHA forwarding need focused regression tests; browser/security/SQL suites passed before/after broader integration, but no provider tests.
- No OS sandbox, distributed rate limiter, calibrated ETA or hard process memory ceiling. Manual export cancellation/thermal coverage is incomplete. Admin list is capped at 100.
- Real payment adapters/webhooks are not implemented; endpoints return 403. Public deployment remains disabled pending security review and owner approval.
- Privacy/terms/contact pages need operator identity and legal review before launch.

Previously fixed: keep-alive JSON POST body consumption (old browser test 501), SQLite connection close, cancellation propagation, race-tolerant media scan, 404 response status, and history tenant filtering.
