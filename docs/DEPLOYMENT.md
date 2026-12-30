# Deployment guide

**Nothing has been deployed to a host.** The Docker setup was tested locally (see the test report).

## Docker operations

| Task | Command |
|---|---|
| Start / update | `docker compose up -d --build --wait` |
| Status and health | `docker compose ps` |
| Logs | `docker compose logs -f backend` |
| Stop, keeping data | `docker compose down` |
| Migrate by hand | `docker compose run --rm backend alembic upgrade head` |
| Reset a password | `docker compose exec backend python create_user.py --email you@example.com --reset-password` |
| Refresh base images | `docker compose build --pull` |

Data lives in the volume `predictive-maintenance_pgdata`. `down -v` deletes it permanently. Changing
`POSTGRES_PASSWORD` does not change the password in an existing database.

Backup, and restore into an empty database:

```bash
docker compose exec database pg_dump -U pm_app -d predictive_maintenance -Fc -f /tmp/pm.dump
docker compose cp database:/tmp/pm.dump ./pm.dump
docker compose cp ./pm.dump database:/tmp/pm.dump
docker compose exec database pg_restore -U pm_app -d predictive_maintenance --clean --if-exists /tmp/pm.dump
```

`--clean` replaces existing objects. Practise restoring before relying on backups. Keep backups out of Git.

## Hosting options

Plans, limits and prices change; check them before choosing.

| Part | Options |
|---|---|
| Everything (simplest) | one virtual machine running this Compose file behind a TLS reverse proxy (e.g. Caddy) |
| Frontend | the nginx image, or static hosting (Cloudflare Pages, Netlify, Vercel) |
| Backend | a container service (Render, Fly.io, Railway, Google Cloud Run) |
| PostgreSQL | managed (Neon, Supabase, Render, Amazon RDS, Cloud SQL) |
| Model | baked into the backend image (current). Change the model by building a new image |

## Separate hosting

- Backend: build from the root `Dockerfile`. Set `PM_ENV=production` and
  `PM_DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DB?sslmode=require` as secrets. The platform's `PORT`
  variable is honoured. Health check path: `/api/v1/health`.
- Set `PM_CORS_ORIGINS=https://your-frontend.example` (exact origin, never `*`).
- Set `PM_FORWARDED_ALLOW_IPS` to your proxy's address so the login limit sees real client addresses. Use `*` only
  if the backend cannot be reached except through the proxy.
- Frontend: build with `VITE_API_BASE_URL=https://your-api.example/api/v1`, publish `dist/`, and serve
  `index.html` for unknown paths. The bundled nginx config proxies to a host named `backend`, and its
  Content-Security-Policy allows same-origin calls only: add `connect-src 'self' https://your-api.example` if the
  API is elsewhere.
- Run one backend instance: the login limit is per process.

## Before exposing it

- [ ] HTTPS everywhere (login is HTTP Basic)
- [ ] Strong database and user passwords, stored in the platform's secret store
- [ ] `PM_CORS_ORIGINS` restricted; database not publicly reachable
- [ ] Backups scheduled and a restore tested
- [ ] `/docs` not exposed publicly (the Compose setup publishes it on localhost only; the proxy forwards only `/api/`)
- [ ] Logs and health checks monitored
- [ ] Base images pinned by digest and rebuilt regularly
- [ ] Model limitations accepted by whoever uses the alerts
