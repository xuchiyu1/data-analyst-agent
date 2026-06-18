# Data Analyst Agent

A conversational data-analysis agent: ask questions about a CSV in plain English, and the agent uses Claude to write and run the pandas code for you — returning answers and charts.

## Demo

![Sales analysis dashboard](sales_analysis.png)

*Example: "Give me a sales analysis dashboard" → the agent generates a 4-panel matplotlib dashboard.*

## What it does

- Load a CSV and ask questions in natural language (e.g. *"total sales by region"*, *"sales trend over time"*).
- The agent sends the table schema + your question to Claude, which writes pandas/matplotlib code.
- The code runs locally; you get a text answer and, when useful, a chart saved to `chart.png`.

## How it works

```
natural-language question
        │
        ▼
describe the DataFrame (columns, types, sample)   ── context for the LLM
        │
        ▼
Claude generates pandas code                       ── the "intelligence"
        │
        ▼
run the code locally (exec)                        ── produces the answer / chart
        │
        ▼
return answer (+ chart.png if a figure was drawn)
```

Key idea: **the LLM writes the code, the program runs it.** Claude never executes anything itself — it only generates pandas code, which the agent runs in a controlled namespace.

## Tech stack

- Python 3
- [Anthropic Claude API](https://docs.claude.com/) (tool: code generation)
- pandas (data manipulation)
- matplotlib (charts)

## Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key"   # get one at console.anthropic.com
python3 agent.py
```

Then type questions at the prompt (type `q` to quit). A sample dataset (`sample_data.csv`) is included.

## Example questions

- `total sales by region`
- `which product sells the most`
- `total sales in March`
- `bar chart of sales by region`
- `sales trend over time`

## Roadmap

- [ ] Tool use / function calling instead of single-shot code generation
- [ ] Multi-step agent loop (let the agent see intermediate results and continue)
- [ ] Retrieval-augmented querying over documents (RAG)
- [ ] Load any user-provided CSV from the command line
