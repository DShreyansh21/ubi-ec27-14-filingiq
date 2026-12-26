# ADR 3: Local LLM inside a fixed LangGraph workflow

**Status:** accepted

## Context
The Peer Note Agent must read ratios, rank companies, search filings and draft a note. We use
`llama3.2:3b` through Ollama: it is free, needs no account, and fits on an 8 GB laptop. A model this
small is not reliable at choosing tools or copying numbers.

## Decision
- The graph fixes the order: `get_ratios`, `compute_rank`, `search_filings`, `write_note`, `save_note_draft`.
- Code writes the ratio table, ranking and ratio summary from the database.
- The LLM only summarises 10-K passages, in one call per company. It sees only that company's passages,
  and code adds the citations to exactly those passages.
- Figures in a summary that are not in its passages are listed in the note for the approver.
- Limits: 6 steps and 300 seconds. Every step is saved in `agent_runs`, also when a run fails.
- The agent has no tool to submit or publish. A person must do both.

## What we tried first
One prompt with all ratios and sources. The model left out every citation and drew conclusions about
"vulnerabilities" that the ratios did not support. We then moved to one call per company.

## Alternatives
- **Free tool calling:** more flexible, but the small model skips steps or invents inputs.
- **A hosted LLM:** better writing, but it needs an API key, costs money, and sends data out.

## Consequences
- Runs are repeatable and easy to test with a fake LLM.
- The agent cannot handle tasks outside this workflow. A new kind of note needs a new graph.
- Summary quality is limited by the small model, which is one more reason for human approval.
