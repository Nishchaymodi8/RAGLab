# RAGLab

RAGLab is a platform for evaluating, benchmarking, and diagnosing Retrieval-Augmented Generation (RAG) pipelines.

## Current stack

- Backend: Python 3.12, Django, Django REST Framework
- Frontend: React and Vite
- Database: PostgreSQL with the `pgvector` extension
- Embeddings: `all-MiniLM-L6-v2` via `sentence-transformers`
- Local answer generation: Ollama with `qwen3.5:4b`

## Set up on Windows

### Prerequisites

- Python 3.12 (`py -3.12 --version`)
- Node.js and npm (`node --version`, `npm.cmd --version`)
- PostgreSQL with `pgvector` installed
- Ollama for answer generation (optional for frontend/backend development)

The repository pins Python in `.python-version`. Create a separate virtual environment on each developer's machine; do not share or commit `.venv`.

### 1. Create the PostgreSQL database

The current migrations create a vector column and an HNSW vector index. Install PostgreSQL and the `pgvector` extension, then connect as a PostgreSQL administrator:

```powershell
psql -U postgres -d postgres
```

In the `psql` prompt, create a local role and database, connect to that database, and enable the extension:

```sql
CREATE USER raglab_user WITH LOGIN PASSWORD 'choose-a-local-password';
CREATE DATABASE raglab OWNER raglab_user;
\connect raglab
CREATE EXTENSION vector;
```

Use your chosen password in the next step. If using pgAdmin instead of `psql`, create the role and database there, then run `CREATE EXTENSION vector;` while connected to the `raglab` database. The extension must be available and enabled before running migrations.

### 2. Configure and install the backend

Run these commands from the directory containing this README:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set `DB_PASSWORD` to the password for `raglab_user`. The file is ignored by Git; do not commit it.

Create the Python 3.12 virtual environment and install the dependencies:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

PowerShell activation is not required. Installing `requirements.txt` includes the current RAG dependencies; `sentence-transformers` may install large CPU/ML packages.

Run Django checks, migrations, and the development server:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe manage.py check
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py createsuperuser
..\.venv\Scripts\python.exe manage.py runserver
```

The backend runs at `http://127.0.0.1:8000/`; the Django admin is at `http://127.0.0.1:8000/admin/`.

### 3. Install and run the frontend

Open a second PowerShell terminal in the project root:

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open the Vite URL printed in the terminal (normally `http://localhost:5173`). `npm.cmd ci` installs the exact versions recorded in `frontend/package-lock.json`.

To run the frontend checks:

```powershell
npm.cmd run lint
npm.cmd run build
```

### Optional: Google sign-in

Set `GOOGLE_CLIENT_ID` in the root `.env` and create `frontend/.env.local` containing:

```text
VITE_GOOGLE_CLIENT_ID=your-google-oauth-client-id
```

Use the same OAuth client ID in both places and authorize `http://localhost:5173` in the Google OAuth client configuration.

### Optional: answer generation

Ensure Ollama is running and download the model used by the backend:

```powershell
ollama pull qwen3.5:4b
```

The first embedding request downloads `all-MiniLM-L6-v2` and requires internet access.

## Collaboration

- Keep `main` stable; use focused feature branches and pull requests.
- Agree on acceptance criteria and API/data contracts before parallel implementation.
- Rotate feature leads and reviewers so both developers learn the full stack.
- Never commit `.env` secrets, virtual environments, or model files.
- From `backend`, run backend tests with `..\.venv\Scripts\python.exe manage.py test`; run the frontend lint/build checks before requesting review.
- For non-trivial work, hand off the branch/PR, changed files, commands and test results, decisions, remaining work, and the next step.
