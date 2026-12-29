# FilingIQ

Compare ten large tech companies using their own SEC filings. Pick the companies, pick a question, and get
an answer that you can trace back to the filing.

## The problem

Equity research associates and credit analysts copy figures from filings into spreadsheets and read long
risk sections to compare companies. This is slow, it causes errors, and every analyst may define a ratio
differently.

FilingIQ loads five years of facts from SEC EDGAR, calculates the same three ratios for everyone, answers
questions about 10-K text with citations, and has an agent that drafts a peer comparison note. A note is
published only after an approver signs it off.

| Must-have feature | What the analyst gains | How we measure it |
|---|---|---|
| Pipeline and ratio table (FR-M01 to M03) | No manual copying, one definition per ratio | Ratios match hand calculations; balance sheet check at 90% or more |
| Peer dashboard (FR-M04) | A comparison in a few clicks | Charts show in under 3 seconds |
| Assistant with citations (FR-M05) | Finds the passage without reading the whole 10-K | 80% or more of 17 test questions answered with correct citations |
| Peer Note Agent (FR-M06) | A first draft to edit, not an empty page | Every run stores its steps |
| Approval (FR-M07) | Nothing goes out unchecked | 403 without the approver role; every status change in the audit log |

Results are in [docs/rag_eval_results.md](docs/rag_eval_results.md) and in the runbook.

**Companies:** AAPL, MSFT, GOOGL, AMZN, META, NVDA, INTC, ORCL, CSCO, IBM.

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

On the first start the `pipeline` service downloads the SEC data and loads the database, then exits. The app
opens before that finishes, so there are no results to compare for the first minutes. In our clean-clone test on
27 December 2026 the stack and the data were ready after 11.5 minutes, with the base images already downloaded.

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
  API <--> AI[RAG assistant and agent]
  AI <--> LLM[Ollama]
  API <--> UI[React app]
  P -. same rules .-> DBX[Databricks Delta tables]
```

| Folder | Content |
|---|---|
| `frontend/` | React app |
| `backend/` | API, sign-in and roles, notes, ratios |
| `ai/` | RAG assistant, Peer Note Agent, 17 evaluation questions |
| `pipelines/` | SEC download, cleaning, ratios, quality checks, 10-K chunks |
| `databricks/` | Bronze, Silver and Gold notebooks and the Job definition |
| `infra/` | Database schema |
| `tests/` | Backend, agent and pipeline tests |
| `docs/` | Architecture decisions, evaluation results, runbook |

## Pipeline

One command runs everything. Running it again never creates duplicates.

```bash
python -m pipelines.run_all
python -m pipelines.run_all --companies AAPL,MSFT --years 3 --to-year 2024
python -m pipelines.sec_client     # check the SEC request log: speed and User-Agent
```

The run decides which years and filings exist for its companies: older or newer ones from an earlier run are
removed. Companies outside the run stay as they are.

The last steps copy the Silver and Gold tables to local Delta tables in `pipelines/lake/` and run seven quality
checks. If a check fails, the run ends with an error and the app shows which check it was.

## Roles

| Action | Analyst | Approver |
|---|---|---|
| Compare, ask, read notes | Yes | Yes |
| Create, edit and submit own notes | Yes | Yes |
| Submit or edit a note of somebody else | No (403) | No (403) |
| Publish or reject a note of somebody else | No (403) | Yes |
| Publish an own note | No (403) | No (403) |

The server checks every rule. The menu only hides what a role cannot use. Each create, edit, submit, publish
and reject is written to `audit_log`. A note without the "not investment advice" sentence gets it on saving,
and cannot be published without it.

## Tests

```bash
python -m pytest -q                  # needs a loaded database
ruff check .
python -m ai.eval.run_eval           # RAG quality, needs Ollama; writes docs/rag_eval_results.md
cd frontend && npm run lint && npm test
```

Tests replace the LLM with a fake, so they do not need Ollama. GitHub Actions runs them on a temporary
database filled with invented data (`tests/fixtures/load_fixture.py`, fixed random seed).

## Databricks

1. Import the three notebooks from `databricks/` into a workspace folder.
2. Run `01_bronze` once. It creates the schema and the volume, then stops because no files are there yet.
3. Upload the folders `companyfacts`, `submissions` and `filings` from `pipelines/raw/` to the volume
   `workspace.filingiq.raw`. SEC cannot be reached from Databricks Free Edition, so the download runs locally.
4. Create a Job with three tasks in order: bronze, silver, gold. `databricks/job.json` shows the setup.

The app reads only Postgres. The notebooks apply the same rules to Delta tables.

## Data source

| | |
|---|---|
| Source | U.S. Securities and Exchange Commission, EDGAR |
| Addresses | `data.sec.gov/api/xbrl/companyfacts`, `data.sec.gov/submissions`, `www.sec.gov/Archives/edgar` |
| About the APIs | https://www.sec.gov/search-filings/edgar-application-programming-interfaces |
| Downloaded | 27 December 2026 (clean-clone run); exact times are in `pipelines/raw/sec_requests.jsonl` |
| Terms | Public information. SEC fair access: at most 10 requests per second and a User-Agent with contact details. We send at most 5. |

The raw files are too large for Git. `pipelines/sample/` has a small part of Apple's file, made with
`python -m pipelines.make_sample`.

## Assumptions and scope

- A fiscal year is named after the year it ends in. Oracle's ends in May, Apple's in September.
- When a company reports a value twice, the latest filing wins.
- "Debt to equity" uses total liabilities, not only borrowings.
- Intel's 10-K has no item numbers, so its sections are found by chapter heading. IBM's MD&A comes from the
  annual report that is Exhibit 13 of the same filing.
- Out of scope: quarterly data, share prices, forecasts, buy or sell advice, and companies outside the ten.

## Known limits

- The model runs on the CPU: an answer takes about a minute, a note takes a few minutes.
- An answer has two parts: up to two lines quoted word for word from the filing, chosen by matching words, and a
  summary by the local model. The quotes are exact. The summary can still be incomplete or wrong.
- Automatic RAG scoring checks the filing, the figures and expected facts. It cannot prove that a sentence is
  true, so the results also have a column for a human check.
- The expected facts of questions 1, 2 and 9 were corrected after reading the filings again: they named a detail
  that the question does not ask for, or a detail of an older filing. The search was improved on these questions too,
  so the score is not a test on unseen questions.
- Liabilities / equity is empty for a year with negative equity.

## Credits

Data: SEC EDGAR. Embeddings: [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2).
Language model: Llama 3.2 3B through Ollama. Main libraries: FastAPI, LangGraph, pgvector, React, Recharts.
An AI coding assistant (Claude) was used to write code and documents, as the assignment allows.

FilingIQ is for information only and is not investment advice.
