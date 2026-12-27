# ADR 3: The model chooses the tools, code sets the limits

**Status:** accepted. Replaces our first version, a fixed tool order.

## Context
The Peer Note Agent reads ratios, ranks companies, searches filings and drafts a note. We use
`llama3.2:3b` through Ollama: it is free, needs no account, and fits on an 8 GB laptop. A model this small
can make simple choices, but it is not reliable at long plans, exact numbers or citations.

## Decision
The agent is a LangGraph loop: `choose_tool -> run_tool -> choose_tool -> ...` until the note is saved.

**The model decides** which tool to call next, with which argument, and why: which ratios to rank, what to
search for, whether to search again, and when to save.

**Code decides** what is safe:
- Ollama can only answer in a JSON schema that lists the tools that make sense now. A note cannot be saved
  before the ratios are loaded and the filings are searched.
- At most 8 tool calls and 420 seconds. Near the limit, only the steps that are still required are offered.
- An answer that cannot be used is replaced by a safe default step. The trace marks it `fallback`.
- A failed tool is reported back to the model. The run stops when the same tool fails twice.
- Numbers in the note come from the database. The model only summarises 10-K passages, in one call per
  company, and code adds the citations to exactly those passages.
- No tool can submit or publish a note.

Every step is stored in `agent_runs` with the tool, its input and output, the model's reason and the time.

## Alternatives
- **Fixed order (our first version):** fast and easy to test, but every request ran the same five steps, so
  it was a pipeline and not an agent.
- **Free tool calling without limits:** more flexible, but a small model can skip steps, repeat calls or
  invent arguments.
- **A hosted LLM:** better choices and text, but it needs a key, may cost money, and sends data out.

## Consequences
- Different requests give different tool paths, which the trace shows.
- Each choice costs one short model call, so a run takes longer than the fixed order.
- Tests replace the model with a scripted plan, so every path can be tested without Ollama.
