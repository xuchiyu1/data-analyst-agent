# Data Analyst Agent

A conversational data-analysis agent: ask questions about a CSV in plain English, and the agent uses Claude to **decide when to write and run pandas code**, self-correcting if the code errors — returning answers and charts. Runs as a CLI or a Streamlit web app.

## Demo

![Data Analyst Agent demo](demo.gif)

*Upload a CSV → ask in plain English → the agent picks a tool, runs the code, and returns an answer + a chart.*

![Sales analysis dashboard](sales_analysis.png)

*Example: "Give me a sales analysis dashboard" → the agent generates a multi-panel matplotlib dashboard.*

## What it does

- Load any CSV and ask questions in natural language (e.g. *"total sales by region"*, *"sales trend over time"*).
- The agent gives Claude **two tools** — `run_pandas` (writes & runs pandas/matplotlib code) and `column_summary` (a deterministic column-stats function). **Claude decides which tool to call**, and the loop dispatches by tool name — an actual tool-use **agent loop**, not a single-shot prompt.
- **Self-correcting:** if the generated code raises an error, the error is fed back to Claude, which fixes and retries (capped, so it never loops forever).
- Returns a text answer and, when useful, a chart.
- Works on **any tabular data** — including physiological / sensor feature tables (e.g. an ECG/PPG feature set).

## How it works

```
natural-language question
        │
        ▼
Claude (given a run_pandas tool) ──► decides whether to call the tool
        │  tool call: pandas code
        ▼
program runs the code (exec)     ──► result (or error) goes back to Claude
        │        ▲                         │
        │        └──────── self-correct ───┘   (on error, Claude fixes and retries)
        ▼
Claude returns the final answer (+ chart)
```

Key idea: **the LLM decides and writes; the program executes.** Claude never runs anything itself — it only requests pandas code through the tool, which the agent runs in a controlled namespace and feeds the result (or error) back.

## Design decisions

A few questions this project is built to answer (useful for understanding — or interviewing about — the design):

- **Who decides which tool to call — the model or the code?** The **model**. Both tools are handed to Claude via the tool-use API; its response names the tool it wants (a `tool_use` block), and the loop dispatches by `block.name`. The model chooses *what*; the program executes it.
- **Why two tools instead of one?** `run_pandas` is a flexible **code-execution** tool for computed answers; `column_summary` is a **deterministic** function for single-column stats. Not everything should be code-exec — a deterministic tool is safer and more predictable for common structured queries, so the model routes by intent.
- **What happens when generated code fails?** The exception is caught, returned as a tool result with `is_error=True`, and fed back to Claude, which **self-corrects** on the next turn.
- **Retry strategy & no infinite loops?** The agent loop is hard-capped (`max_turns=5`; the single-shot path caps at `max_retries=2`), so it always terminates — it can never loop forever.
- **Token control?** Output is capped at `max_tokens=1500`, and the model sees only the table schema (columns + 3 sample rows), not the full dataset — keeping input small.
- **Why not LangGraph / a framework?** The tool-use loop is hand-written directly against the Anthropic API to keep it small, transparent, and fully owned; a framework would add abstraction this scope doesn't need (it becomes worth it later, e.g. multi-agent orchestration or complex state).

**Known limitations (by design, for a prototype):**
- The executor uses `exec()` on model-generated code — fine for a local prototype, but **production would need sandboxing** (restricted namespace / subprocess isolation).
- Self-correction is simple (feed the error back); it is not yet a structured reflection mechanism.

## Tech stack

- Python 3 · [Anthropic Claude API](https://docs.claude.com/) (tool use / function calling)
- pandas (data) · matplotlib (charts) · Streamlit (web UI)

## Run it

**CLI:**
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key"   # get one at console.anthropic.com
python3 agent.py
```

**Web app:**
```bash
streamlit run app.py
```

A sample dataset (`sample_data.csv`) is included; type `q` to quit the CLI.

## Example questions

- `total sales by region`
- `which product sells the most`
- `total sales in March`
- `bar chart of sales by region`
- `sales trend over time`

## Roadmap

- [x] Tool use / function calling (Claude decides when to run pandas)
- [x] Self-correcting agent loop (feed errors back, retry with a cap)
- [x] Streamlit web UI
- [x] Multiple tools with model-driven routing (`run_pandas` + `column_summary`)
- [ ] Memory across a session
- [ ] Retrieval-augmented querying over documents (RAG)
- [ ] Load / upload any user-provided CSV
