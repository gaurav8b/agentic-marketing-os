"""Thin UI; planning and execution live in engine.py."""
import os
import logging
import re
import time
import streamlit as st
from engine import run
from gateway import make_gateway

st.set_page_config(page_title="Agentic Marketing OS", layout="wide")
st.title("Agentic Marketing OS")
mock = st.sidebar.radio("Execution", ["Simulated", "Live"]) == "Simulated"
base = st.sidebar.text_input("API base URL", "https://openrouter.ai/api/v1")
model = st.sidebar.text_input("Model ID", "openrouter/free")
key = st.sidebar.text_input("API key", type="password") or os.getenv("OPENROUTER_API_KEY", "")
def safe_error(exc):
    message = str(exc)
    if key:
        message = message.replace(key, "[REDACTED]")
    return re.sub(r"sk-[A-Za-z0-9_-]+", "[REDACTED]", message)[:1000]

if not mock:
    if st.sidebar.button("Test connection"):
        try:
            reply = make_gateway(base, model, key)("Connection test", "Reply OK only", "OK")
            if not reply.strip():
                raise ValueError("Model returned an empty response")
            st.sidebar.success("Connection successful")
        except Exception as exc:
            st.sidebar.error(f"{type(exc).__name__}: {safe_error(exc)}")

objective = st.text_area("Marketing objective", "Plan an affiliate campaign for a productivity app for freelancers.")
brief = st.text_area("Product details, website, affiliate terms and target market")
allow_draft = st.checkbox("Proceed with a hypothetical draft if information or research access is missing")
if not mock and not os.getenv("BRAVE_SEARCH_API_KEY"):
    st.warning("Web research is unavailable. Configure a search key or choose a hypothetical draft.")
ready = mock or allow_draft or (bool(brief.strip()) and bool(os.getenv("BRAVE_SEARCH_API_KEY")))
if not ready:
    st.info("Add product details and research access, or explicitly choose a hypothetical draft.")
button_slot = st.empty()
if button_slot.button("Execute objective", disabled=not ready):
    st.session_state.pop("outputs", None)
    st.session_state.pop("reviewed", None)
    if not objective.strip() or (not mock and "openrouter.ai" in base and not key):
        st.error("Enter an objective and any required API key.")
    else:
        outputs = []
        button_slot.empty()
        button_slot.button("Campaign in progress", disabled=True, key="running_button")
        progress = st.empty()
        started = time.monotonic()
        try:
            with st.spinner("Preparing your campaign; model responses may take a minute"):
                for role, result in run(objective + "\\nProduct brief: " + brief + ("\\nHypothetical draft permitted; label assumptions." if allow_draft else ""), make_gateway(base, model, key, mock), mock):
                    outputs.append((role, result))
                    st.session_state["outputs"] = outputs
                    progress.info(f"Campaign work updates received: {len(outputs)}. Elapsed: {int(time.monotonic()-started)} seconds. Preparing the next result.")
            st.success("Draft workflow completed; human review required.")
        except Exception as exc:
            stage = outputs[-1][0] if outputs else "Planning / connection"
            detail = safe_error(exc)
            logging.error("Workflow stopped after %s: %s: %s", stage, type(exc).__name__, detail)
            st.error(f"Workflow stopped after {stage}: {type(exc).__name__}: {detail}. Partial drafts may be available.")
        finally:
            button_slot.empty()
            st.button("Ready for another campaign", key="reset_run")
if "outputs" in st.session_state:
    for role, result in st.session_state["outputs"]:
        with st.expander(role, expanded=True):
            st.text(result)
    st.checkbox("Human review completed (no external action)", key="reviewed")
    st.download_button("Export drafts", "\n\n".join(role+"\n"+result for role,result in st.session_state["outputs"]), "campaign.md")
