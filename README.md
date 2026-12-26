# FilingIQ

Compare ten large tech companies using their SEC filings. FilingIQ loads five years of financial
facts from SEC EDGAR, calculates ratios, answers questions about 10-K text with citations, and has an
agent that drafts peer comparison notes. A note is published only after an approver signs it off.

Companies: AAPL, MSFT, GOOGL, AMZN, META, NVDA, INTC, ORCL, CSCO, IBM.

## Run with Docker

You need Docker Desktop and [Ollama](https://ollama.com) on your machine.

```bash
git clone https://github.com/DShreyansh21/ubi-ec27-14-filingiq.git
cd ubi-ec27-14-filingiq
cp .env.example .env        # then edit .env: replace every change_me value and set SEC_USER_AGENT
ollama pull llama3.2:3b
docker compose up --build
```

| What | Address |
|---|---|
| App | http://localhost:8080 |
| API docs (Swagger) | http://localhost:8000/docs |

Sign in as `analyst` or `approver` with the passwords you set in `.env`.

On the first start the `pipeline` service downloads the SEC data and loads the database, then exits.
The app opens before that finishes, so the dashboard is empty for the first few minutes.

No Ollama on your machine? Set `DOCKER_OLLAMA_URL=http://ollama:11434` in `.env` and run
`docker compose --profile llm up --build`. This needs about 3 GB more memory.

## Run without Docker

Use this for development. Only the database runs in Docker.

```powershell
docker compose up -d db
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m backend.seed
python -m pipelines.run_all
python -m uvicorn backend.main:app --reload --no-access-log
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev        # http://localhost:5173
```

## How it fits together

```mermaid
flowchart LR
  SEC[SEC EDGAR] --> P[Pipeline: Bronze, Silver, Gold]
  SEC --> F[10-K text: extract, chunk, embed]
  P --> DB[(Postgres + pgvector)]
  F --> DB
  DB --> API[FastAPI]
  API <--> LLM[Ollama]
  API <--> UI[React app]
  P -. same rules .-> DBX[Databricks Delta tables]
```

| Folder | Content |
|---|---|
| `pipelines/` | SEC download, cleaning, ratios, quality checks, 10-K chunks |
| `backend/` | API, login and roles, RAG assistant, Peer Note Agent |
| `frontend/` | React app |
| `databricks/` | Bronze, Silver and Gold notebooks and the Job definition |
| `ai/eval/` | 15 questions that measure the assistant |
| `docs/adr/` | Why we chose the main designs |

## Roles

| Action | Analyst | Approver |
|---|---|---|
| Dashboard, assistant, read notes | Yes | Yes |
| Create, edit and submit own notes | Yes | Yes |
| Publish or reject | No (403) | Yes |

The server checks every rule. The menu only hides what a role cannot use.
Each create, edit, submit, publish and reject is written to `audit_log`.

## Tests

```bash
python -m pytest -q                  # needs a loaded database
ruff check .
python -m ai.eval.run_eval           # RAG quality, needs Ollama; writes docs/rag_eval_results.md
cd frontend && npm run lint && npm test
```

Tests replace the LLM with a fake, so they do not need Ollama. GitHub Actions runs them on a temporary
database filled with invented data (`tests/fixtures/load_fixture.py`).

## Databricks

1. Import the three notebooks from `databricks/` into a workspace folder.
2. Run `01_bronze` once. It creates the schema and volume, then stops because no files are there yet.
3. Upload `pipelines/raw/companyfacts` and `pipelines/raw/submissions` to the volume
   `workspace.filingiq.raw`.
4. Create a Job with three tasks in order: bronze, silver, gold. `databricks/job.json` shows the setup.

The app reads only Postgres. The notebooks use the same rules on Delta tables.

## Known limits

- Intel's 10-K does not use standard "Item 1A" headings, so the assistant has no Intel text.
- IBM's Item 7 only points to its Annual Report, so IBM has risk factors but no MD&A text.
- "Debt to equity" uses total liabilities, not only borrowings.
- A fiscal year is named after the year it ends in. Oracle's ends in May.
- Automatic RAG scoring checks where a citation points, not whether the sentence is true.

FilingIQ is for information only and is not investment advice.
