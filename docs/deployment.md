# Loku Caters: Production Deployment Guide

Last updated: 2026-12-15

## Production Topology

All production services live in the Railway project `loku-caters-v2` (`production` environment), backed by Supabase Postgres.

| Service | Runtime | Public Domain | Sleep Mode | Notes |
|---|---|---|---|---|
| `loku-caters-frontend` | Next.js 15 standalone (`frontend/Dockerfile`) | `https://lokucaters.com`, `https://www.lokucaters.com` | `sleepApplication=true` | Wakes on demand (~0.4s cold start). |
| `loku-caters-backend` | FastAPI + Uvicorn + pg8000 (`backend/Dockerfile`) | `https://api.lokucaters.com`, `https://loku-caters-backend-production.up.railway.app` | `sleepApplication=true` | Runs `alembic upgrade head` on boot unless `SKIP_MIGRATIONS=true`. Uses `NullPool` for Postgres. |
| `supabase-keepalive` | `postgres:17-alpine` cron (`23 */6 * * *` UTC) | None | Cron (exits after query) | Runs read-only `SELECT` every 6 hours so Supabase Free Tier does not pause. |

---

## 1. Standard Deployment Flow (Pull Request to `main`)

`main` is branch-protected on GitHub (`sankaL/loku-caters`), so all changes go through a PR.

1. If you edited `config/event-config.json`, sync it first or CI will fail:
   ```bash
   make sync-config
   ```
2. Run backend tests locally before opening the PR:
   ```bash
   make test-backend
   ```
3. Push your branch, open a PR into `main`, and merge it once CI passes.
4. Merging into `main` triggers `.github/workflows/deploy.yml`, which deploys only the changed service(s):
   - Changes in `backend/**` or `config/**` deploy `loku-caters-backend`.
   - Changes in `frontend/**` or `config/**` deploy `loku-caters-frontend`.

---

## 2. Manual Deployment Fallback (Railway CLI)

If GitHub Actions credentials are unavailable or you need to trigger a deploy manually from `main`:

```bash
# Deploy latest commit from GitHub for backend
railway api 'mutation($e:String!,$s:String!){serviceInstanceDeploy(environmentId:$e,serviceId:$s,latestCommit:true)}' \
  --variables '{"e":"55a75bac-6b05-4b50-a853-d49e4d9e34c6","s":"d9c8e4f0-d550-4254-aaac-ac1b52de8197"}'

# Deploy latest commit from GitHub for frontend
railway api 'mutation($e:String!,$s:String!){serviceInstanceDeploy(environmentId:$e,serviceId:$s,latestCommit:true)}' \
  --variables '{"e":"55a75bac-6b05-4b50-a853-d49e4d9e34c6","s":"40c95119-8e52-40b5-b124-f64e1ebc3448"}'
```

Note: Do not use `serviceInstanceRedeploy` when shipping new code; `Redeploy` rebuilds the previously deployed commit rather than `main` HEAD. Use `serviceInstanceDeploy(..., latestCommit: true)` or `railway up`.

---

## 3. Post-Deploy Verification (Cold Start + DB Reconnection)

```bash
# Frontend homepage
curl -fsS -o /dev/null -w "lokucaters.com HTTP %{http_code} (%{time_total}s)\n" https://www.lokucaters.com/

# Backend health (first request after 10 min idle may take ~3-5s to wake)
curl -fsS -w "\nHTTP %{http_code} (%{time_total}s)\n" https://loku-caters-backend-production.up.railway.app/api/health

# Database-backed read & quote check (returns 200 with active event, or 404 no_active_event when no pop-up is open)
curl -sS -w "\nHTTP %{http_code} (%{time_total}s)\n" https://loku-caters-backend-production.up.railway.app/api/config
curl -sS -X POST -H "Content-Type: application/json" -d '{"items":[]}' \
  -w "\nHTTP %{http_code} (%{time_total}s)\n" https://loku-caters-backend-production.up.railway.app/api/orders/quote
```

---

## 4. Cost & App Sleeping Guardrails

- **Keep `NullPool` in `backend/database.py` for PostgreSQL:** Supabase's transaction pooler (Supavisor on port `6543`) handles connection pooling server-side. Using SQLAlchemy's default `QueuePool` holds 5 idle TCP sockets open and triggers constant keepalive traffic (~12 KB every 10 min), which permanently blocks Railway App Sleeping. `NullPool` closes every DB socket at the end of each request so `loku-caters-backend` sleeps cleanly and never hits stale connections on cold wake.
- **Keep `sleepApplication=true`** on both `loku-caters-frontend` and `loku-caters-backend`.
- **Admin tab caveat:** The admin layout (`frontend/src/app/admin/layout.tsx`) polls notifications every 60 seconds while an admin browser tab is open, which keeps both services awake for the duration of an active admin session. Close idle admin tabs when finished.
