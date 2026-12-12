"""Thin UI; planning and execution live in engine.py."""
import os
import streamlit as st
from engine import run
from gateway import make_gateway

st.set_page_config(page_title="Agentic Marketing OS", layout="wide")
st.title("Agentic Marketing OS")
mock = st.sidebar.radio("Execution", ["Simulated", "Live"]) == "Simulated"
base = st.sidebar.text_input("API base URL", "https://openrouter.ai/api/v1")
model = st.sidebar.text_input("Model ID", "google/gemini-2.5-flash")
key = st.sidebar.text_input("API key", type="password") or os.getenv("OPENROUTER_API_KEY", "")
objective = st.text_area("Marketing objective", "Plan an affiliate campaign for a productivity app for freelancers.")
if st.button("Execute objective"):
    st.session_state.pop("outputs", None)
    st.session_state.pop("reviewed", None)
    if not objective.strip() or (not mock and "openrouter.ai" in base and not key):
        st.error("Enter an objective and any required API key.")
    else:
        outputs = []
        try:
            with st.spinner("Planning and executing specialists"):
                for role, result in run(objective, make_gateway(base, model, key, mock), mock):
                    outputs.append((role, result))
                    st.session_state["outputs"] = outputs
            st.success("Draft workflow completed; human review required.")
        except Exception as exc:
            st.error(f"Workflow stopped: {type(exc).__name__}. Partial drafts may be available.")
if "outputs" in st.session_state:
    for role, result in st.session_state["outputs"]:
        with st.expander(role, expanded=True):
            st.text(result)
    st.checkbox("Human review completed (no external action)", key="reviewed")
    st.download_button("Export drafts", "\n\n".join(role+"\n"+result for role,result in st.session_state["outputs"]), "campaign.md")
