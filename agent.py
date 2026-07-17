"""
Conversational Data Analysis Agent (MVP)

Flow: natural-language question -> Claude generates pandas code -> execute -> return answer.
If a chart helps, the agent draws it with matplotlib and saves it to chart.png.
"""

import os
import sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # save figures to a file instead of opening a window
import matplotlib.pyplot as plt
from anthropic import Anthropic

# If you get "model not found", replace this with the exact model name from your console.
MODEL = "claude-haiku-4-5"


# ---------- 1. Load data ----------
def load_data(path):
    """Read a CSV file into a DataFrame."""
    return pd.read_csv(path)


# ---------- 2. Describe the table for the LLM ----------
def describe_dataframe(df):
    """Build a short description (columns, types, sample rows) used as context for the LLM."""
    cols = "\n".join(f"  - {c} ({df[c].dtype})" for c in df.columns)
    sample = df.head(3).to_string(index=False)
    return f"Columns:\n{cols}\n\nFirst 3 rows:\n{sample}"


# ---------- 3. Generate pandas code with Claude ----------
def generate_pandas_code(question, df_description):
    """Ask Claude to write pandas code answering the question (answer stored in `result`)."""
    client = Anthropic()  # reads ANTHROPIC_API_KEY from the environment

    prompt = f"""You are a data analysis assistant. Here is a pandas DataFrame (variable name: df):

{df_description}

User question: {question}

Write pandas code to answer it and assign the final answer to a variable named result.
If a chart helps (comparison, trend, distribution), draw it with matplotlib (variable plt)
and still set result to a short text summary. Use English for any chart titles and labels.
Return only the code: no explanation, no markdown code fences (no ```)."""

    msg = client.messages.create(
        model=MODEL,
        max_tokens=1500,   # 调大,避免生成的代码被截断(尤其画图代码较长)
        messages=[{"role": "user", "content": prompt}],
    )
    code = msg.content[0].text.strip()

    # Safety: strip markdown fences if Claude added them.
    if code.startswith("```"):
        code = code.strip("`")
        if code.startswith("python"):
            code = code[len("python"):]
        code = code.strip()
    return code


# ---------- 3b. Fix code that errored (self-correction) ----------
def fix_code(question, df_description, broken_code, error_message):
    """Ask Claude to fix pandas code that raised an error."""
    client = Anthropic()

    prompt = f"""You are a data analysis assistant. The pandas code below (df is a DataFrame)
was meant to answer a question but raised an error. Fix it.

DataFrame:
{df_description}

User question: {question}

Broken code:
{broken_code}

Error message:
{error_message}

Return the corrected code only: no explanation, no markdown code fences (no ```)."""

    msg = client.messages.create(
        model=MODEL,
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}],
    )
    code = msg.content[0].text.strip()

    # Same fence-stripping safety as generate_pandas_code.
    if code.startswith("```"):
        code = code.strip("`")
        if code.startswith("python"):
            code = code[len("python"):]
        code = code.strip()
    return code


# ---------- 4. Run the generated code ----------
def run_code(code, df):
    """Execute the code in a controlled namespace; save chart.png if a figure was drawn."""
    plt.close("all")
    local_vars = {"df": df, "pd": pd, "plt": plt}
    exec(code, {}, local_vars)

    chart_saved = False
    if plt.get_fignums():          # a figure was created
        plt.savefig("chart.png")
        plt.close("all")
        chart_saved = True

    return local_vars.get("result"), chart_saved


# ---------- 4b. Answer with self-correction (the agent loop) ----------
def answer_question(question, df_description, df, max_retries=2):
    """Generate code, run it; if it errors, ask Claude to fix the code and retry."""
    code = generate_pandas_code(question, df_description)
    for attempt in range(max_retries + 1):          # try at most 1 + max_retries times
        try:
            result, chart_saved = run_code(code, df)
            return code, result, chart_saved          # success -> done
        except Exception as e:                        # the generated code crashed
            if attempt == max_retries:                # out of tries -> give up (never loop forever)
                return code, f"Failed after {max_retries} fixes. Last error: {e}", False
            print(f"[Attempt {attempt + 1} failed: {e}] asking Claude to fix...")
            code = fix_code(question, df_description, code, str(e))   # fix, then loop again


# ---------- 5. Stage 2: tool use (the model decides when to run pandas) ----------
# Tool definition — tells Claude it has a run_pandas tool it can choose to call.
PANDAS_TOOL = {
    "name": "run_pandas",
    "description": "Run pandas (and matplotlib) code on the dataframe df to answer the user's "
                   "question. Use this whenever the user asks anything about the data. If the user "
                   "wants a chart / plot / visualization, draw it with matplotlib — the variable "
                   "`plt` is available and the app will display the figure.",
    "input_schema": {
        "type": "object",
        "properties": {
            "code": {
                "type": "string",
                "description": "Python code. `df` is the dataframe and `plt` is matplotlib.pyplot. "
                               "Assign the final text answer to `result`. For a chart, draw it with "
                               "`plt` (no need to call plt.show()).",
            }
        },
        "required": ["code"],
    },
}


# A SECOND tool — deterministic (no code execution). Claude chooses THIS for column questions.
COLUMN_SUMMARY_TOOL = {
    "name": "column_summary",
    "description": "Get a quick statistical summary of ONE column (type, count, unique count, "
                   "min/max/mean for numbers or top values for text). Use this when the user "
                   "asks about a specific column instead of needing a computed answer.",
    "input_schema": {
        "type": "object",
        "properties": {
            "column": {"type": "string", "description": "The exact column name to summarize."}
        },
        "required": ["column"],
    },
}


def summarize_column(df, column):
    """Handler for the column_summary tool — a deterministic function, no code execution."""
    if column not in df.columns:
        return f"Column '{column}' not found. Available: {list(df.columns)}"
    s = df[column]
    info = {"dtype": str(s.dtype), "count": int(s.count()), "unique": int(s.nunique())}
    if pd.api.types.is_numeric_dtype(s):
        info["min"], info["max"], info["mean"] = float(s.min()), float(s.max()), round(float(s.mean()), 2)
    else:
        info["top_values"] = s.value_counts().head(3).to_dict()
    return info


# ---------- 5c. Evaluation: the agent grades its own output before returning ----------
def evaluate(question, answer, chart_saved):
    """Check the agent's final answer for completeness. Returns (ok, issues)."""
    issues = []
    q = question.lower()
    a = str(answer).lower()
    if not str(answer).strip() or "error" in a or "failed" in a:
        issues.append("answer is empty or contains an error")
    chart_words = ["chart", "plot", "graph", "visuali", "图"]
    if any(w in q for w in chart_words) and not chart_saved:
        issues.append("a chart was requested but no chart was produced")
    return len(issues) == 0, issues


def answer_with_tools(question, df_description, df, history=None, max_turns=5):
    """Multi-tool agent loop WITH MEMORY: Claude chooses between run_pandas and column_summary.
    Pass the running `history` (list of messages) to keep context across questions in a session;
    the function returns the updated history so the caller can persist it (e.g. in session state).
    Returns (final_text, tools_used, chart_saved, history)."""
    client = Anthropic()
    if history is None:                      # first question: seed with the data description
        messages = [{"role": "user",
                     "content": f"Here is the data:\n{df_description}\n\nQuestion: {question}"}]
    else:                                    # follow-up: continue the SAME conversation (memory)
        messages = history
        messages.append({"role": "user", "content": question})
    tools_used = []          # which tools Claude chose (for display in the UI)
    chart_saved = False
    for _ in range(max_turns):                      # cap to avoid an infinite loop
        response = client.messages.create(
            model=MODEL,
            max_tokens=1500,
            tools=[PANDAS_TOOL, COLUMN_SUMMARY_TOOL],   # hand Claude BOTH tools
            messages=messages,
        )
        if response.stop_reason == "end_turn":      # Claude thinks it's done
            text = "".join(b.text for b in response.content if b.type == "text")
            messages.append({"role": "assistant", "content": response.content})  # remember the answer
            # --- Evaluation: grade the answer before returning; retry if incomplete ---
            ok, issues = evaluate(question, text, chart_saved)
            if not ok:
                messages.append({"role": "user",
                                 "content": f"Your answer looks incomplete: {issues}. "
                                            f"Please fix it and give a complete answer."})
                continue                                    # loop again instead of returning
            return text, tools_used, chart_saved, messages

        # Otherwise Claude wants to use a tool:
        messages.append({"role": "assistant", "content": response.content})
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                tools_used.append(block.name)
                print(f"[Claude is calling {block.name}]  {block.input}")
                try:
                    # DISPATCH by tool name -> different handlers (this is the multi-tool core)
                    if block.name == "run_pandas":
                        result, made_chart = run_code(block.input["code"], df)
                        chart_saved = chart_saved or made_chart
                    elif block.name == "column_summary":
                        result = summarize_column(df, block.input["column"])
                    else:
                        result = f"Unknown tool: {block.name}"
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(result),
                    })
                except Exception as e:              # feed the error back -> Claude self-corrects
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": f"Error: {e}",
                        "is_error": True,
                    })
        messages.append({"role": "user", "content": tool_results})   # results go back to Claude

    return "Reached max turns without a final answer.", tools_used, chart_saved, messages


# ---------- 6. Main loop ----------
def main():
    # Load the CSV path given on the command line, or fall back to the sample.
    path = sys.argv[1] if len(sys.argv) > 1 else "sample_data.csv"
    df = load_data(path)
    df_desc = describe_dataframe(df)

    print(f"=== Loaded {path} ===")
    print(df_desc)
    print("\n=== Ask a question (type 'q' to quit) ===\n")

    history = None                                   # session memory across questions
    while True:
        question = input("Your question: ").strip()
        if question.lower() == "q":
            break
        answer, tools_used, _, history = answer_with_tools(question, df_desc, df, history)  # multi-tool + memory
        print(f"[Tools used: {tools_used}]")
        print(f"[Answer]\n{answer}\n")


if __name__ == "__main__":
    main()
