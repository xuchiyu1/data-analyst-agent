"""
Streamlit web UI for the Data Analyst Agent.
Reuses all the logic from agent.py — only the CLI loop is replaced by a web interface.

Run with:  python3 -m streamlit run app.py
"""
import streamlit as st
import pandas as pd
from agent import describe_dataframe, answer_with_tools

st.set_page_config(page_title="Data Analyst Agent", page_icon="📊", layout="wide")

# ---------- Styling ----------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    .block-container { padding-top: 2.2rem; max-width: 1080px; }

    /* Hero header */
    .hero {
        background: linear-gradient(120deg, #6366f1 0%, #8b5cf6 55%, #ec4899 100%);
        color: #fff; padding: 1.8rem 2rem; border-radius: 18px;
        box-shadow: 0 12px 32px rgba(124,58,237,.28);
        animation: fadeInUp .6s ease both;
    }
    .hero h1 { color: #fff; font-weight: 800; font-size: 2rem; margin: 0; }
    .hero p  { color: rgba(255,255,255,.92); margin: .5rem 0 0; font-size: 1rem; line-height: 1.5; }

    /* Buttons: rounded + lift on hover */
    .stButton > button {
        border-radius: 10px; font-weight: 600; transition: all .18s ease;
    }
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 18px rgba(124,58,237,.18);
    }

    /* Cards for the result columns */
    div[data-testid="column"] > div {
        background: #fff; border-radius: 14px; padding: 1rem 1.2rem;
        box-shadow: 0 4px 18px rgba(30,36,48,.06);
    }

    @keyframes fadeInUp { from {opacity:0; transform:translateY(12px);} to {opacity:1; transform:none;} }
    .result { animation: fadeInUp .5s ease both; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------- Hero header ----------
st.markdown(
    """
    <div class="hero">
      <h1>📊 Data Analyst Agent</h1>
      <p>Ask any CSV a question in plain English — an AI agent writes &amp; runs the pandas code,
         returns the answer plus a chart, and even fixes its own code when it hits an error.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.write("")

if "question" not in st.session_state:
    st.session_state.question = ""
if "history" not in st.session_state:
    st.session_state.history = None      # conversation memory for this session

# ---------- 1. Load data: upload, or try the built-in sample ----------
file = st.file_uploader("Upload a CSV file", type="csv")
if st.button("✨ Try the sample dataset"):
    st.session_state.use_sample = True

df = None
if file is not None:
    df = pd.read_csv(file)
elif st.session_state.get("use_sample"):
    df = pd.read_csv("sample_data.csv")

if df is None:
    st.info("👆 Upload a CSV, or click **Try the sample dataset** to get started.")
else:
    st.subheader("Data preview")
    st.dataframe(df.head(), use_container_width=True)

    # ---------- 2. Ask a question (examples or your own) ----------
    st.subheader("Ask a question")
    st.caption("Try an example, or type your own below:")
    examples = [
        "total sales by region",
        "which product sells the most",
        "sales trend over time",
        "bar chart of sales by region",
    ]
    cols = st.columns(len(examples))
    for i, ex in enumerate(examples):
        if cols[i].button(ex, key=f"ex{i}"):
            st.session_state.question = ex

    question = st.text_input(
        "Your question:", key="question",
        label_visibility="collapsed", placeholder="e.g. total sales by region",
    )

    mc1, mc2 = st.columns([1, 5])
    with mc1:
        if st.button("🔄 New chat"):
            st.session_state.history = None
            st.rerun()
    with mc2:
        st.caption("💬 Memory is on — ask a follow-up (e.g. *\"now break that down by product\"*) and the agent remembers.")

    # ---------- 3. Run the agent and show the answer ----------
    if st.button("🚀 Analyze", type="primary") and question:
        with st.spinner("The agent is thinking..."):
            df_desc = describe_dataframe(df)
            answer, tools_used, chart_saved, st.session_state.history = answer_with_tools(
                question, df_desc, df, st.session_state.history)

        st.markdown('<div class="result"></div>', unsafe_allow_html=True)
        left, right = st.columns(2)
        with left:
            st.subheader("💡 Answer")
            st.write(answer)
            if tools_used:
                st.caption("🛠️ Tools the agent chose: " + ", ".join(f"`{t}`" for t in tools_used))
        with right:
            if chart_saved:
                st.subheader("📈 Chart")
                st.image("chart.png")
