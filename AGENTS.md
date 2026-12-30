# New Media Automation

This repository is an independent content management platform. It is not the
`wechat-mp` project and must not import from or write into that project.

## Layout

- `backend/app` contains the FastAPI application and SQLite persistence layer.
- `frontend/src` contains the React and Ant Design application.
- `scripts/start.py` starts both development servers from the repository root.

## Development

1. Copy `.env.example` to `.env` and adjust the first-run admin credentials.
2. Install backend dependencies with `python3 -m pip install -r requirements.txt`.
3. Install frontend dependencies with `npm install --prefix frontend`.
4. Run `python3 scripts/start.py` for the combined development workflow.

The backend automatically creates the SQLite database and configured admin user
on startup. Do not commit `.env` or the generated database.
