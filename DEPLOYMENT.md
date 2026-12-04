# LexForge staging deployment

This deployment uses Vercel for the React/Vite frontend and Render for FastAPI, managed PostgreSQL, and a private persistent disk. Production secrets are entered in provider dashboards, not committed to this repository. Reference-only placeholders are in [.env.production.example](./.env.production.example) and [backend/.env.production.example](./backend/.env.production.example).

## 1. Deploy the backend on Render

1. Connect the repository to Render and create a Blueprint from `render.yaml`.
2. Python is pinned by the repository-root `.python-version` (`3.12`) and by Render's higher-precedence `PYTHON_VERSION=3.12.16` Blueprint variable. If the Render Dashboard has an older manual `PYTHON_VERSION` override, change it to `3.12.16`; clear the build cache and redeploy.
3. The Blueprint creates a private managed PostgreSQL database and paid Render web service. The database is configured for PostgreSQL 17 with the `0.5c-1g` plan; the API uses `0.5c-512mb`. Select the same region for the service and database in Render.
4. Configure all `sync: false` values when prompted:
   - `JWT_SECRET_KEY`: `python -c "import secrets; print(secrets.token_urlsafe(64))"`
   - `OTP_HMAC_SECRET_KEY`: generate a second, independent value with the same command.
   - `ADMIN_EMAIL`: mailbox for the initial administrator.
   - `FRONTEND_ORIGIN`: exact HTTPS frontend origin, for example `https://app.your-domain.example` (no path or trailing slash).
   - `RESEND_API_KEY` and `EMAIL_FROM`: use a verified sender identity.
   - `GEMINI_API_KEY`: backend-only Gemini key.
5. The Render pre-deploy command applies all Alembic migrations with `python -m alembic upgrade head`. Migration `0003` enables pgvector (`CREATE EXTENSION IF NOT EXISTS vector`).
6. The health check is `GET /api/health`; it returns success only when PostgreSQL accepts a readiness query.
7. After the first successful deploy, open the Render Shell and run `python -m app.cli create-admin` once. Use the same mailbox configured as `ADMIN_EMAIL`; the CLI interactively creates the initial primary Admin and writes its audit record.

The Render disk is mounted at `/var/data/lexforge-documents`; uploads are stored there with private filesystem permissions. The disk is not available during build or pre-deploy commands and is attached to one service instance. Do not enable horizontal scaling for this disk-backed deployment. If multi-instance scaling or zero-downtime deployments are needed, migrate source files to a private object-storage service and keep only opaque object keys in PostgreSQL.

## 2. Deploy the frontend on Vercel

1. Import the repository in Vercel. Use the repository root as the project root.
2. Set the build command to `npm run build` and output directory to `dist` (the defaults also work).
3. Configure custom domains under the same registrable domain, such as `app.your-domain.example` on Vercel and `api.your-domain.example` on Render. This keeps cookie authentication same-site while retaining separate frontend/backend origins.
4. Add `VITE_API_BASE_URL` to the Vercel Production environment using the API custom-domain origin, such as `https://api.your-domain.example`. Do not add a trailing slash, localhost URL, or any secret.
5. Deploy the production build. `vercel.json` supplies client-side route rewrites and frontend security headers; Vercel provides TLS for the deployed domain.
6. Copy the exact Vercel frontend origin into Render's `FRONTEND_ORIGIN`, then redeploy the backend if it changed.

The frontend reads `VITE_API_BASE_URL` at build time. Changing it requires a new Vercel build. Never place Gemini, database, SMTP, Resend, or JWT secrets in Vercel frontend variables. Provider-generated Vercel and Render domains have different sites; do not rely on third-party-cookie behavior for production authentication.

## 3. Local verification and operator commands

Run from the repository root:

```powershell
npm ci
npm test
npm run build
```

Run from `backend` after configuring a secure staging `.env`:

```powershell
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m pytest -q
```

Validate the Render Blueprint with Render CLI 2.7 or later:

```powershell
render blueprints validate render.yaml
```

In the Render Dashboard, create a Blueprint from the connected repository's `render.yaml`, supply the prompted `sync: false` variables, and deploy. The configured pre-deploy command applies database migrations automatically.

For Vercel CLI deployment:

```powershell
npx vercel link
npx vercel env add VITE_API_BASE_URL production
npx vercel --prod
```

Enter the API custom-domain HTTPS URL when prompted for the Vercel environment variable. Render deploys from the connected branch and applies migrations before starting the service.

## 4. Staging acceptance checks

- Check `https://<render-service>/api/health` returns `status=ok` and `database=ok`.
- Check `https://<render-service>/api/docs` is not served in production; the OpenAPI docs routes are intentionally disabled.
- Verify signup, email OTP delivery/verification, pending approval, Admin approval, login, refresh, and protected routes using a dedicated test account.
- Confirm browser requests use the production API origin, secure cookies, credentialed CORS, and the configured CSRF header.
- Upload a non-sensitive test document, verify it through the Legal Reviewer workflow, restart/redeploy the backend, and confirm the private original remains downloadable.
- Confirm the document is not retrievable before verification and is eligible for retrieval only after approval.
- Test Gemini with a reviewed legal document, inspect citations and the server-side logs, and remove synthetic test data according to the corpus-retention policy.

## 5. Readiness boundaries

The configuration enables the deployment path, but production/legal readiness is not established by a successful build or health check. A real verified legal corpus, successful live Gemini generation and embeddings, verified sender domain, actual production secrets, account/role tests against the deployed services, and an upload-survives-restart test must all be completed before using the assistant for real legal analysis. The Render disk is persistent but single-instance; evaluate storage residency, backups, retention, and regional requirements before loading official or sensitive corpus files.
