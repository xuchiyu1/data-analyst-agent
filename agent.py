"""
Conversational Data Analysis Agent (MVP)

Flow: natural-language question -> Claude generates pandas code -> execute -> return answer.
If a chart helps, the agent draws it with matplotlib and saves it to chart.png.
"""

import os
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


# ---------- 5. Main loop ----------
def main():
    df = load_data("sample_data.csv")
    df_desc = describe_dataframe(df)

    print("=== Data loaded ===")
    print(df_desc)
    print("\n=== Ask a question (type 'q' to quit) ===\n")

    while True:
        question = input("Your question: ").strip()
        if question.lower() == "q":
            break
        code, result, chart_saved = answer_question(question, df_desc, df)
        print(f"\n[Code]\n{code}")
        print(f"[Answer]\n{result}\n")
        if chart_saved:
            print("Chart saved to chart.png\n")


if __name__ == "__main__":
    main()
