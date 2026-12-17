# Cloudflare Pages + Python/MySQL

Target: https://rocsur.pages.dev . The Python application is preserved. No static-only replacement is deployed.

1. Provision a backend host supporting this Dockerfile and persistent MySQL. The container initializes the public seed catalog idempotently. It does not copy local orders, customer information, private settings or development credentials.
2. Set the private backend variables from production.env.example. Generate fresh secrets in the hosting provider; use TLS for an external managed MySQL database. MySQL must not be exposed publicly without authentication. Keep PUBLIC_URL and APP_URL set to https://rocsur.pages.dev.
3. The backend uses `python -m deployment.serve`, listens on PORT (8080 by default), and provides `/healthz`. Other origin requests require the shared ROCSUR_ORIGIN_KEY.
4. Run `.venv/Scripts/python.exe deployment/prepare_pages.py` from the project root. It copies only public assets into runtime/cloudflare-pages.
5. Create/reuse the Cloudflare Pages project `rocsur`, with production branch `main`. The current Wrangler version may require the Pages compatibility `--force` flag to opt out of delegation to Workers.
6. Set encrypted production and preview Pages variables ROCSUR_ORIGIN_URL (the HTTPS backend root URL) and ROCSUR_ORIGIN_KEY (same fresh shared key as the backend). Never put that key into a public file, browser JavaScript or committed configuration.
7. Deploy the prepared directory only after the backend `/healthz` responds successfully. Verify login, CSRF-protected order creation, assets, catalog filtering and administration through the public Pages hostname.

The Pages worker streams requests to the backend. Static assets are served by Pages. The origin middleware trusts the public hostname only after a constant-time check of the shared key. Cookies remain Secure and host-only, and server-side sessions/CSRF remain active.

Do not publish the full source ZIP, `.env`, `.venv` or `runtime`. Do not use a temporary tunnel to the development PC as permanent hosting.
