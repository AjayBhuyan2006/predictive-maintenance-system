# Frontend (Phase 9)

React + TypeScript + Vite dashboard for the FastAPI backend. All data shown is real API data; there is no mock data.

## Setup

Needs Node.js 22.12+ and the backend running (see the root README).

```bash
cd frontend
npm install
cp .env.example .env      # Windows: copy .env.example .env
npm run dev
```

Open <http://localhost:5173> and log in with the API user you made with `create_user.py`.
`npm run build` type-checks and builds into `dist/`.

## API address

`VITE_API_BASE_URL=/api/v1` is what the browser calls; the dev and preview servers forward it to
`API_PROXY_TARGET`. No CORS setting is needed that way. If you host `dist/` separately, either proxy `/api` in the
web server (and serve `index.html` for unknown paths), or set `VITE_API_BASE_URL` to the API's full address before
building and add the frontend's origin to the backend's `PM_CORS_ORIGINS`. Use HTTPS: login is HTTP Basic.

## Structure

`src/pages` (one per screen), `src/components`, `src/services` (Axios, one module per API area), `src/hooks`,
`src/types`, `src/utils`.

## Behaviour that follows from the current API

- There is no "who am I" endpoint, so buttons are shown to every role; the server refuses what a role may not do.
- There is no login or analytics endpoint: login is checked on a protected route, and statistics are calculated in
  the browser from the newest 2,000 predictions (a notice appears if there are more).
- "Healthy" and "at risk" use each machine's most recently made prediction.
- Explanations are requested after a submission and are not stored.
- See `../docs/AUDIT_REPORT.md` for backend gaps and the session-storage trade-off.
