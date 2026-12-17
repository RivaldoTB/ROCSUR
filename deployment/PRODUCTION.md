# ROCSUR production

**Current deployment (16 Nov 2026, Lima): Cloudflare Pages → AWS EC2.**
Flask/Waitress, MySQL, Directus and n8n run on the existing instance
`i-0eeaf42cee4f76ec8`, at `54.196.163.209`. The authenticated HTTPS origin is
`https://rocsur.54-196-163-209.sslip.io`.
See [the completed migration and operating guide](ec2/MIGRATION-COMPLETE.md).
Railway details below describe the retained previous deployment, not the active
database. Do not flip back after new AWS orders without reconciling data.

Public store: https://rocsur.pages.dev

- Cloudflare Pages project: rocsur, production branch main.
- Railway project: rocsur-backend (b076fa81-3dc1-4f07-b432-0dcf50cafc55).
- Backend service: rocsur-api (f548448f-d9cd-441f-a31a-cbe452216e1e).
- Backend HTTPS origin: https://rocsur-api-production.up.railway.app . Only /healthz is available without the private gateway key.
- MySQL service: 5c722a8c-34b2-49d8-a7e4-3281bb2ba5e5. Persistent volume, private networking, no public TCP proxy. Application database/account: rocsur / rocsur_app.
- Hosting is on the existing Railway trial. No paid plan was activated. Availability depends on remaining trial duration and credits.
- Production credentials are local private files under runtime, not part of releases. Administrator access is recorded in runtime/rocsur-admin-access.txt. Never upload runtime or local .env files.

## Updating

1. Run application and deployment tests. Preserve existing production secrets and existing MySQL data.
2. Run `python deployment/prepare_backend.py` and deploy runtime/railway-release with `railway up runtime/railway-release --path-as-root --project b076fa81-3dc1-4f07-b432-0dcf50cafc55 --environment production --service rocsur-api --detach`.
3. Wait for https://rocsur-api-production.up.railway.app/healthz to return 200. The temporary MYSQL_BOOTSTRAP_PASSWORD was removed after initial provisioning; do not recreate it for ordinary updates.
4. Run `python deployment/prepare_pages.py` and, from deployment/pages, run `wrangler pages deploy ../../runtime/cloudflare-pages --project-name rocsur --branch main`.
5. Verify the public store and admin access. Static assets are on Pages; the backend image includes only the logo manifest and public catalog/template data.

The client IP is forwarded by the authenticated Pages gateway, so application request limits work per visitor. Direct requests cannot forge forwarding headers without the private origin key. Production sessions are Secure/HTTP-only and CSRF protection remains enabled.
