# Acme Software HR Assistant

A grounded HR chatbot for **Acme Software** built with FastAPI, SQLite, the `google-genai` SDK (Gemini), and React + TypeScript (Vite).

## Architecture Overview

- **Backend (`/backend`)**: FastAPI service with SQLite (`employees`, `leave_types`, `leave_balances`, `leave_requests`), markdown leave policy ([leave_policy.md](file:///mnt/Utkarsh/Work/HRAssist/backend/app/data/leave_policy.md)), mock JWT authentication (`/auth/*`), and a tool-grounded Gemini orchestration loop (`POST /chat`).
- **Frontend (`/frontend`)**: Strict-TypeScript React + Vite app with Zod runtime validation, ErrorBoundary-wrapped widgets (`LeaveBalanceWidget`, `EmployeeProfileWidget`, `LeaveHistoryWidget`), quick-action chips, and plain-text rendering.
- **Evaluation (`/backend/eval`)**: Live Section-6 evaluation script ([run_eval.py](file:///mnt/Utkarsh/Work/HRAssist/backend/eval/run_eval.py)).

## Environment Variables

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

| Variable | Description | Default |
| --- | --- | --- |
| `GEMINI_API_KEY` | Google Gemini API key | *(required for live LLM)* |
| `GEMINI_MODEL` | Gemini model name (e.g. `gemini-2.5-flash`) | `gemini-2.5-flash` |
| `JWT_SECRET` | Secret key used to sign HS256 session JWTs | *(required)* |
| `RATE_LIMIT_PER_MIN` | Per-employee sliding-window `/chat` limit per minute | `10` |
| `DB_PATH` | Optional path to SQLite DB file | `backend/hrassist.db` (Docker: `/data/hrassist.db`) |

## Running the App

### Option 1: Docker Compose (Recommended)

```bash
make up
# or: docker compose up --build
```

- Frontend: `http://localhost:3000` (Nginx proxies `/auth/` and `/chat` to the backend)
- Backend API: `http://localhost:8000`
- The SQLite database auto-initializes and seeds 10 employees on first startup.

### Option 2: Local Development

**Backend:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
set -a; source ../.env; set +a
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

To manually seed the local SQLite database from the repo root:
```bash
make seed
```

## Running Tests & Evaluation

### Unit & Mocked Integration Tests (Default)

Runs 65 backend tests (excluding `@pytest.mark.live` per `pytest.ini`) and 4 frontend Vitest tests:

```bash
make test
```

Or individually:
```bash
backend/.venv/bin/pytest -v
cd frontend && npm test
```

### Live Gemini Tests

Requires `RUN_LIVE=1`, `GEMINI_API_KEY`, and `GEMINI_MODEL` (optional):

```bash
RUN_LIVE=1 GEMINI_API_KEY=your_key GEMINI_MODEL=gemini-2.5-flash \
  backend/.venv/bin/pytest -v -m live
```

### Live Section-6 Evaluation Script

With the backend running on `http://localhost:8000`:

```bash
PYTHONPATH=backend backend/.venv/bin/python backend/eval/run_eval.py --base-url http://localhost:8000 --employee-id 2
```
