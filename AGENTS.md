# New Media Automation

This repository is an independent content management platform. It is not the
`wechat-mp` project and must not import from or write into that project.

## Layout

- `backend/app` contains the FastAPI application, router aggregation, SQLite persistence layer, and static SPA hosting fallback.
- `frontend/src` contains the React and Ant Design application (`pages/`, `api/`, `types.ts`, `App.tsx`).
- `scripts/start.py` and `start.sh` start the unified development stack on `APP_PORT` with hot reload and optional `ngrok` public tunneling.

## Development

1. Install backend dependencies with `python3 -m pip install -r requirements.txt`.
2. Install frontend dependencies with `npm install --prefix frontend`.
3. Run `./start.sh` (or `python3 scripts/start.py`) from the repository root.

The startup script automatically loads `.env` (creating it from `.env.example` if missing), enables hot reload for both frontend and backend, serves both frontend and `/api` through `APP_PORT`, prints local access URLs, and exposes `APP_PORT` via `ngrok` (printing the public URL). The backend automatically creates the SQLite database and configured admin user on startup. Do not commit `.env` or the generated database.
