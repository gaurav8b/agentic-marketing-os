"""Campaign workspace. Provider configuration is separate from campaign work."""
import os
import json
import logging
import hashlib
from pathlib import Path
import streamlit as st
from engine import run
from gateway import make_gateway

st.set_page_config(page_title="Marketing Workbench", layout="wide")
st.title("Marketing Workbench")
mock = st.sidebar.radio("Workspace", ["Practice", "Campaign"]) == "Practice"
base = "https://openrouter.ai/api/v1"
provider = "openrouter/free"
key = os.getenv("OPENROUTER_API_KEY", "")
with st.sidebar.expander("Service access"):
    key = st.text_input("Access credential", type="password", value=key)
    if not mock and st.button("Check access"):
        try:
            if not make_gateway(base, provider, key)("Connection", "Reply OK", "OK").strip():
                raise ValueError()
            st.success("Service available")
        except Exception:
            st.error("Service unavailable. Check your access credential.")
workflow = st.radio("Workspace tools", ["Affiliate execution", "Plan a campaign"])
if workflow == "Affiliate execution":
    from affiliate_execution import discover, prepare
    from execution_tools import deploy_cloudflare, fetch
    import streamlit.components.v1 as components
    import io, zipfile
    goal = st.text_area("Marketing objective", "Find a promising affiliate product, create a landing page optimized for Bing and identify organic traffic opportunities.")
    product = st.text_input("Product website (optional)",key="product_url")
    affiliate = st.text_input("Your affiliate link (if available)")
    project = st.text_input("Hosting project (optional)")
    if st.button("Research affiliate opportunities",disabled=not bool(key)):
        try:
            with st.spinner("Researching real affiliate offers"):
                st.session_state["offers"] = discover(goal,make_gateway(base,provider,key,False))
        except Exception:
            logging.exception("Discovery failed")
            st.warning("Research could not be completed. Check market research access or supply a product website.")
    if "offers" in st.session_state:
        selected = st.session_state["offers"].get("product_url")
        if not product and selected:
            product = selected
            st.info("Selected offer: " + selected)
        st.markdown(st.session_state["offers"]["recommendation"])
        with st.expander("Research sources"):
            for source in st.session_state["offers"]["sources"]:
                st.write(source["url"])
    if not affiliate:
        st.info("You can preview the page now. A referral link is required before publication.")
    if st.button("Prepare website and marketing materials",disabled=not bool(product and key)):
        st.session_state.pop("execution_asset",None)
        try:
            with st.spinner("Reading product information and preparing marketing materials"):
                st.session_state["execution_asset"]=prepare(goal,product,affiliate,make_gateway(base,provider,key,False), "https://"+project+".pages.dev" if project else "")
                st.session_state["asset_inputs"]=(goal,product,affiliate,project)
        except Exception:
            logging.exception("Preparation failed")
            st.warning("Preparation stopped. Check the product website and service access.")
    if "execution_asset" in st.session_state and st.session_state.get("asset_inputs")== (goal,product,affiliate,project):
        asset=st.session_state["execution_asset"]
        components.html(asset["html"],height=650,scrolling=True)
        for label,k in [("Search visibility","seo"),("Marketing collateral","collateral"),("Traffic opportunities","traffic"),("Claims review","review")]:
            with st.expander(label):
                st.write(asset[k])
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,"w") as z:
            for name,content in asset["files"].items():
                z.writestr(name,content)
        st.download_button("Download website",buffer.getvalue(),"website.zip")
        approved=st.checkbox("I reviewed the claims and approve publication to this hosting project")
        if st.button("Publish website",disabled=not (approved and project and affiliate and not asset.get("preview_only"))):
            try:
                receipt=deploy_cloudflare(asset["files"],project,approved)
                url="https://"+project+".pages.dev/"
                live=fetch(url)
                if asset["html"].strip()!=live.strip():
                    st.warning("Publication submitted, but the live page could not be matched to this version.")
                else:
                    st.success("Published website verified: "+url)
            except Exception:
                logging.exception("Publication failed")
                st.warning("Publication could not be verified. Check hosting access and project settings.")
        st.caption("Bing indexing submission is not connected. No paid advertising is enabled.")
    st.stop()
objective = st.text_area("Marketing objective", "Find a promising affiliate product using verified public information. Evaluate its commission terms, audience demand and competition. Prepare a landing page, search visibility plan for Bing, and alternative traffic acquisition plan. Identify any missing access or approvals before publication or spending. Do not invent facts or claim actions were completed when they were not.")
brief = st.text_area("Product details, website, affiliate terms and target market")
allow = st.checkbox("Prepare an illustrative campaign if research or product facts are missing")
if not mock and not os.getenv("BRAVE_SEARCH_API_KEY"):
    st.info("Independent market research is unavailable. You can still prepare an illustrative campaign.")
ready = bool(objective.strip()) and (mock or (bool(key) and (allow or (bool(brief.strip()) and bool(os.getenv("BRAVE_SEARCH_API_KEY"))))))
labels = {"research":"Market research","strategy":"Campaign strategy","seo":"Search visibility","content":"Campaign content","traffic":"Acquisition strategy","analytics":"Measurement plan","conversion":"Conversion improvements","compliance":"Claims and disclosure review","Supervisor":"Campaign summary"}
folder = Path.home()/".marketing-workbench"
fingerprint = hashlib.sha256(json.dumps([objective,brief,allow,mock,base,provider]).encode()).hexdigest()
checkpoint = folder/(fingerprint+".json")
statefile = checkpoint.with_suffix(".state.json")
state = {}
if statefile.exists():
    try:
        state = json.loads(statefile.read_text())
    except (OSError, ValueError):
        st.warning("Saved progress could not be opened.")
def persist(state):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = statefile.with_suffix(".tmp")
    fd = os.open(temp, os.O_WRONLY|os.O_CREAT|os.O_TRUNC, 0o600)
    with os.fdopen(fd,"w") as f:
        json.dump(state,f)
    temp.replace(statefile)
outputs = []
if checkpoint.exists():
    try:
        outputs = json.loads(checkpoint.read_text())
    except (OSError, ValueError):
        st.warning("Previous work could not be opened.")
def save(items):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = checkpoint.with_suffix(".tmp")
    fd = os.open(temp, os.O_WRONLY|os.O_CREAT|os.O_TRUNC, 0o600)
    with os.fdopen(fd,"w") as f:
        json.dump(items,f)
    temp.replace(checkpoint)
if outputs:
    st.info("Previously saved campaign work is available below.")
slot = st.empty()
st.caption("Preparation spending limit: $0.00. Only the free service is enabled; no advertising purchases are made.")
if slot.button("Resume campaign" if state.get("results") else "Prepare campaign", disabled=not ready):
    slot.empty()
    slot.button("Campaign underway", disabled=True, key="running")
    progress = st.empty()
    fresh = []
    try:
        for role, result in run(objective+"\nProduct brief: "+brief+("\nIllustrative draft permitted; label assumptions." if allow else ""), make_gateway(base,provider,key,mock),mock,checkpoint=state,persist=persist):
            if role == "Progress":
                progress.info("Preparing the next campaign deliverables.")
            elif role in labels:
                fresh.append((role,result))
                save(fresh)
                progress.info(labels[role]+" prepared.")
            elif role == "Run status":
                status = json.loads(result)["status"]
                if status == "draft_complete":
                    progress.success("Campaign draft prepared. Review before use.")
                else:
                    progress.warning("Some campaign work remains unfinished. Available drafts are saved.")
        outputs = fresh or outputs
    except Exception:
        logging.exception("Campaign execution failed")
        progress.warning("Campaign preparation stopped. Available drafts are saved.")
        outputs = fresh or outputs
    finally:
        slot.empty()
        slot.button("Prepare another campaign", key="again")
for i,(role,result) in enumerate(outputs):
    with st.expander(labels.get(role,"Campaign work"), expanded=False):
        st.markdown(result)
if outputs:
    st.download_button("Download campaign drafts", "\n\n".join(labels.get(r,"Campaign work")+"\n"+v for r,v in outputs),"campaign.md")
