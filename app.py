"""
Streamlit web UI for the Data Analysis Agent.
Reuses all the logic from agent.py — only the CLI loop is replaced by a web interface.

Run with:  streamlit run app.py
"""
import streamlit as st
import pandas as pd
from agent import describe_dataframe, generate_pandas_code, run_code

# ---------- Page header ----------
st.title("📊 Data Analyst Agent")
st.caption("Upload a CSV, ask a question in plain English, and get an answer + chart.")

# ---------- 1. Upload a CSV ----------
file = st.file_uploader("Upload a CSV file", type="csv")

if file is not None:
    df = pd.read_csv(file)
    st.subheader("Preview")
    st.dataframe(df.head())

    # ---------- 2. Ask a question ----------
    question = st.text_input("Ask a question about your data:")

    if st.button("Analyze") and question:
        with st.spinner("Thinking..."):
            df_desc = describe_dataframe(df)
            code = generate_pandas_code(question, df_desc)
            result, chart_saved = run_code(code, df)

        # ---------- 3. Show the answer ----------
        st.subheader("Answer")
        st.write(result)

        if chart_saved:
            st.image("chart.png")

        with st.expander("See the generated code"):
            st.code(code, language="python")
