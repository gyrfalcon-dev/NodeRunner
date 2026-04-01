# NodeRunner

NodeRunner is a guided planning app for solo builders. You describe a real goal in plain language, NodeRunner turns it into a friendly task board with milestones, and you move work from To Do to In Progress to Done while keeping the path ahead visible.

## Workspace layout

- `apps/web`: Next.js frontend for the task board, milestone timeline, and optional dependency map
- `apps/api`: FastAPI backend for project planning, board management, and progress endpoints

## Local development

### One command

From the repo root:

```powershell
npm run dev
```

This bootstraps the backend virtual environment, installs missing frontend dependencies, copies the example env files, and launches both servers in separate PowerShell windows.

### Frontend

1. Install dependencies in `apps/web`
2. Run `npm run dev:web` from the repo root

### Backend

1. Create a Python 3.11 virtual environment
2. Install `apps/api` as an editable package
3. Run `uvicorn app.main:app --reload` from `apps/api`

## Environment

### Frontend

Copy `apps/web/.env.example` to `.env.local`.

### Backend

Copy `apps/api/.env.example` to `.env`.

The backend defaults to SQLite for local development if `DATABASE_URL` is omitted. In production, set a PostgreSQL URL and configure Supabase JWT verification.
