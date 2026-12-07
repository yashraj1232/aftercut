# Deployment readiness — public launch blocked

Last checked: 7 December 2026.

Aftercut remains a local beta. No public URL, Netlify site, or tunnel has been created. `PUBLIC_BETA=false`; keep it false until the backend and media paths pass a separate production review.

## Architecture fit

The current Windows server serves the website, auth callbacks, `/api/*`, and protected `/media/*` routes from one origin. The browser uses same-origin requests and an HttpOnly session cookie. `static/` contains the existing pages and assets; it is not a replacement for `server.py`.

Netlify can host the static files, but it cannot run this Python/FFmpeg backend. Netlify's external proxy rewrites time out after 26 seconds, while this app permits uploads up to 8 GB and serves video with byte-range requests. Background processing and polling already avoid holding a request open during AI processing, but they do not solve upload/download bandwidth or long media transfers. A static-only Netlify deploy would leave login, projects, uploads, processing, admin actions, and private media unavailable. No `netlify.toml` has been added because there is no safe production backend destination to configure. Any future route map must preserve `/studio`, the named site routes, `/static/*`, `/api/*`, `/auth/*`, and `/media/*`; do not use a blanket `/* -> /index.html` rule.

## Free tunnel review

- Cloudflare Quick Tunnels are temporary development tunnels: hostnames change, there is no uptime guarantee, and there is a 200 in-flight request cap. Cloudflare also restricts serving video bits through its public proxy services. Do not route Aftercut uploads or `/media/*` through a free Cloudflare Tunnel. See [Quick Tunnel limitations](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) and [Cloudflare video delivery policy](https://developers.cloudflare.com/fundamentals/reference/policies-compliances/delivering-videos-with-cloudflare/).
- ngrok Free offers a stable account-assigned development hostname, but limits data transfer out to 1 GB/month and HTTP requests to 20,000/month, and shows an interstitial page. That is suitable only for a very small, controlled preview, not the current upload and clip-download workload. See [ngrok Free limits](https://ngrok.com/docs/pricing-limits).
- Tailscale Funnel requires account and policy setup and applies non-configurable bandwidth limits. Its documented limits do not establish capacity for this workload. See [Funnel requirements and limitations](https://tailscale.com/docs/features/tailscale-funnel).

No tunnel software is installed. No tunnel was started. Do not expose the laptop backend through an unreviewed proxy.

## Supabase and startup

The handoff records the current Supabase Site URL as `http://127.0.0.1:8766` with the exact local `/auth/callback` redirect. These settings were not changed or rechecked remotely during this preflight. Change the Site URL, email redirects, and Google OAuth callback only after a stable HTTPS origin is selected and tested. Google remains disabled according to the last recorded check. Never copy `.env` values into Netlify or the frontend.

`Launch Aftercut.cmd` remains the local launcher. It checks `/api/health`, avoids starting a duplicate local server, and opens the local site. It does not start a tunnel. No public startup script was added.

## Repository and release state

The local checkout is on `master` and tracks `origin/master`. Handoff notes record the GitHub repository as private, but this preflight could not independently verify visibility: `gh` is not installed and outbound GitHub DNS resolution failed. No push was attempted. `.env` remains ignored.

Netlify's current Free plan has monthly credit limits and pauses sites when limits are reached; keep auto-recharge and paid upgrades off. See [Netlify pricing](https://www.netlify.com/pricing/).

The current zero-cost constraints do not provide a tunnel and same-origin media path that meets the app's workload. Keep the product local until a separately reviewed architecture can carry uploads and protected video without breaking sessions or exceeding free-tier terms. See [SECURITY_REPORT.md](SECURITY_REPORT.md) for the remaining release gates.
