-- For Vector Search 
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. All Companies
CREATE TABLE companies (
  cik        BIGINT PRIMARY KEY,
  ticker     TEXT NOT NULL,
  name       TEXT NOT NULL
);

-- 2. FINANCIAL_FACTS: Silver layer, long format (revenue, net income...)
CREATE TABLE financial_facts (
  id          SERIAL PRIMARY KEY,
  cik         BIGINT NOT NULL REFERENCES companies(cik),
  concept     TEXT NOT NULL,
  unit        TEXT NOT NULL CHECK (unit = 'USD'),
  fy          INTEGER NOT NULL,
  fp          TEXT NOT NULL,
  value       NUMERIC NOT NULL,
  form        TEXT,
  filed       DATE,
  accession_number TEXT,
  source_tag  TEXT,  -- SEC XBRL tag (or 'derived: ...') this value came from
  UNIQUE (cik, concept, fy, fp)
);
CREATE INDEX idx_facts_cik_fy ON financial_facts (cik, fy);

-- 3. RATIOS: Gold layer,Ratios for each year
CREATE TABLE ratios (
  id              SERIAL PRIMARY KEY,
  cik             BIGINT NOT NULL REFERENCES companies(cik),
  fy              INTEGER NOT NULL,
  net_margin      NUMERIC,
  debt_to_equity  NUMERIC,
  revenue_growth  NUMERIC,
  UNIQUE (cik, fy)
);
CREATE INDEX idx_ratios_fy ON ratios (fy);

-- 4. FILING_SECTIONS: item 1-A and seven of 10-K
CREATE TABLE filing_sections (
  id               SERIAL PRIMARY KEY,
  cik              BIGINT NOT NULL REFERENCES companies(cik),
  accession_number TEXT NOT NULL,
  fiscal_year      INTEGER NOT NULL,
  section          TEXT NOT NULL CHECK (section IN ('1A', '7')),
  chunk_index      INTEGER NOT NULL,
  content          TEXT NOT NULL,
  embedding        vector(384),
  UNIQUE (accession_number, section, chunk_index)
);
CREATE INDEX idx_sections_cik ON filing_sections (cik, section);

-- 5. USERS: 2 people for login
CREATE TABLE users (
  id             SERIAL PRIMARY KEY,
  username       TEXT UNIQUE NOT NULL,
  password_hash  TEXT NOT NULL,
  role           TEXT NOT NULL CHECK (role IN ('analyst', 'approver'))
);

-- 6. NOTES: peer comparison notes
CREATE TABLE notes (
  id           SERIAL PRIMARY KEY,
  title        TEXT NOT NULL,
  body         TEXT NOT NULL,
  status       TEXT NOT NULL DEFAULT 'draft'
               CHECK (status IN ('draft', 'pending_approval', 'published', 'rejected')),
  created_by   INTEGER NOT NULL REFERENCES users(id),
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 7. AUDIT_LOG: record for every approval/rekection
CREATE TABLE audit_log (
  id          SERIAL PRIMARY KEY,
  note_id     INTEGER NOT NULL REFERENCES notes(id),
  user_id     INTEGER NOT NULL REFERENCES users(id),
  action      TEXT NOT NULL,
  old_status  TEXT,
  new_status  TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Extra 1: result of data quality checks
CREATE TABLE data_quality_checks (
  id          SERIAL PRIMARY KEY,
  run_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  check_name  TEXT NOT NULL,
  passed      BOOLEAN NOT NULL,
  details     TEXT
);

-- Extra 2: tools run by agent
CREATE TABLE agent_runs (
  id          SERIAL PRIMARY KEY,
  note_id     INTEGER REFERENCES notes(id),
  trace       JSONB NOT NULL,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_agent_runs_note ON agent_runs (note_id);
CREATE INDEX idx_audit_note ON audit_log (note_id);

-- Views read by the API. The Gold step also runs CREATE OR REPLACE on them;
-- they exist here so the API returns empty lists (not errors) before the first pipeline run.
CREATE VIEW annual_ratios AS
SELECT c.ticker, c.name, r.cik, r.fy,
       r.net_margin, r.debt_to_equity, r.revenue_growth
FROM ratios r JOIN companies c USING (cik);

CREATE VIEW peer_comparison AS
WITH latest AS (
    SELECT DISTINCT ON (cik) * FROM ratios ORDER BY cik, fy DESC
)
SELECT c.ticker, c.name, l.cik, l.fy,
       l.net_margin, l.debt_to_equity, l.revenue_growth,
       RANK() OVER (ORDER BY l.net_margin DESC NULLS LAST)     AS net_margin_rank,
       RANK() OVER (ORDER BY l.revenue_growth DESC NULLS LAST) AS growth_rank,
       RANK() OVER (ORDER BY l.debt_to_equity ASC NULLS LAST)  AS leverage_rank
FROM latest l JOIN companies c USING (cik);
