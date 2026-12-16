# Loku Caters: Production Deployment Guide

Last updated: 2026-12-15

## Current State: Parked (Database Preserved)

The Loku Caters web app is currently parked to minimize Railway spend ($0.00/mo) while keeping all Supabase Postgres data alive for future use.

| Service (Railway `loku-caters-v2` / `production`) | Status | Schedule / Sleep | Notes |
|---|---|---|---|
| `loku-caters-frontend` | **Stopped (`active=0`)** | `sleepApplication=true` | Service shell and env vars remain intact for 1-click revival. |
| `loku-caters-backend` | **Stopped (`active=0`)** | `sleepApplication=true` | Service shell and env vars remain intact. Do **not** delete this service while `supabase-keepalive` references `${{loku-caters-backend.DATABASE_URL}}`. |
| `supabase-keepalive` | **Active cron** | `23 4 * * 1,4` (Mon & Thu 04:23 UTC) | Runs a 2-second read-only `psql` query twice a week (max 4-day gap, safely inside Supabase Free Tier's 7-day auto-pause window). |

---

## 1. Bringing the Site Back Online Later

`.github/workflows/deploy.yml` is set to manual `workflow_dispatch` so routine pushes to `main` do not wake the parked app services.

### Option A: GitHub Actions (recommended)
1. Go to **Actions -> Deploy -> Run workflow** on `main` with `deploy_backend=true` and `deploy_frontend=true`.
2. If you want automatic deploys on push to `main` again, restore the `on: push: branches: [main]` trigger in `.github/workflows/deploy.yml`.

### Option B: Railway CLI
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

## 2. Standard PR Rules (When Developing Again)

`main` is branch-protected on GitHub (`sankaL/loku-caters`), so all changes go through a PR:
1. If you edited `config/event-config.json`, run `make sync-config` first or CI will fail.
2. Run `make test-backend` before opening the PR.
3. Merge into `main`, then deploy via Option A or Option B above.

---

## 3. Verifying the Keepalive Cron

```bash
railway cron list --project 3c78fd3c-22a0-4aa0-ae7b-48403400c658 \
  --environment production --service supabase-keepalive --limit 5
```

Expected: twice-weekly runs (`23 4 * * 1,4`) with status `EXITED` (~2s duration).

---

## 4. Cost & App Sleeping Guardrails (When Live)

- **Keep `NullPool` in `backend/database.py` for PostgreSQL:** Supabase's transaction pooler (Supavisor on port `6543`) handles connection pooling server-side. Using SQLAlchemy's default `QueuePool` holds 5 idle TCP sockets open and triggers constant keepalive traffic (~12 KB every 10 min), which permanently blocks Railway App Sleeping.
- **Keep `sleepApplication=true`** on both `loku-caters-frontend` and `loku-caters-backend`.
- **Admin tab caveat:** The admin layout (`frontend/src/app/admin/layout.tsx`) polls notifications every 60 seconds while an admin browser tab is open; close idle admin tabs when finished.
