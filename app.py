"""Local single-operator marketing workspace."""

from urllib.parse import urlsplit
import asyncio, csv, hashlib, io, json, os, zipfile
from pathlib import Path
from contextlib import ExitStack
from uuid import uuid4
from filelock import FileLock, Timeout
import streamlit as st
import streamlit.components.v1 as components
from affiliate_execution import campaign
from autonomous import run as act, save
from engine import run
from gateway import make_gateway
from mcp_gateway import ResearchGateway, MCPGateway
from connections import needs, registry
from intelligence import channel_report, network_history
from learning import MODES, recall
from feedback import sync, route
from monitor import ROOT, tick
from publishing import package, host, digest, publish
from research import lookup
from execution_tools import read_page
from workspace import NeedInput

st.set_page_config(page_title="Marketing Workbench", layout="wide")
ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)


def load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def identity(*args):
    return hashlib.sha256(json.dumps(args, sort_keys=True).encode()).hexdigest()


def archive(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(name, content)
    return data.getvalue()


def observe(folder, version):
    flag = folder / "enabled"
    st.subheader("Performance")
    st.caption(
        "Daily visits and weekly test suggestions require the local monitoring worker and an existing Plausible connection."
    )
    if flag.exists() and flag.read_text() == version:
        st.info(
            "Monitoring authorized. Check the latest collection time below to confirm activity."
        )
        if st.button("Stop monitoring"):
            flag.unlink()
            st.rerun()
    elif st.button("Authorize daily checks and weekly review"):
        flag.write_text(version)
    if (
        flag.exists()
        and flag.read_text() == version
        and st.button("Collect measurements now")
    ):
        try:
            tick(folder, os.getenv("PLAUSIBLE_API_KEY"))
        except Exception:
            st.warning("Check the analytics connection and available reporting dates.")
    data = load(folder / "observations.json")
    if data:
        st.json(data)


def distribute(folder, release, asset):
    from distribution import proposal, fingerprint, send

    if asset.get("strategy", {}).get("traffic") == "Paid only":
        return
    with st.expander("Publish an organic post"):
        channel = st.selectbox("Channel", ["LinkedIn", "Pinterest"])
        label = folder.name + channel
        if st.button("Draft for " + channel, disabled=not ask):
            try:
                draft = ask(
                    "Channel editor",
                    "Write only a single organic "
                    + channel
                    + " post under 380 characters. Use verified product facts, no URLs, no health claims or promises. Disclosure and link added separately.",
                    json.dumps(
                        [
                            asset["source"],
                            asset["traffic"],
                            asset.get("strategy", {}).get("brand", {}),
                        ]
                    ),
                )
                st.session_state[label] = draft.strip()
            except Exception:
                st.warning("Draft unavailable. Check your writing connection.")
        copy = st.text_area("Review post", key=label)
        account = st.text_input(
            "LinkedIn author URN" if channel == "LinkedIn" else "Pinterest board ID",
            key=label + "account",
        )
        title = image = api = ""
        if channel == "LinkedIn":
            api = st.text_input("LinkedIn API version (YYYYMM)")
        else:
            title = st.text_input("Pin title")
            image = st.text_input("Public HTTPS URL of your licensed image")
        if not account or not copy:
            return
        try:
            from feedback import enforce

            enforce(asset.get("strategy", {}).get("brand", {}), copy + " " + title)
            payload = proposal(channel, release["site"], account, copy, image, title)
        except (ValueError, NeedInput) as exc:
            st.warning(str(exc))
            return
        version = fingerprint(channel, release["version"], payload)
        st.write("Public destination", account)
        st.text(
            payload.get("commentary")
            or title
            + "\n"
            + payload["description"]
            + "\n"
            + payload["link"]
            + "\n"
            + image
        )
        existing = load(folder / ("post-" + version + ".json"))
        if existing:
            st.write(existing["status"], existing.get("receipt", ""))
            return
        token = st.text_input(
            channel + " publishing access token", type="password", key=label + "token"
        )
        approved = st.checkbox(
            "I verified rights, terms and copy. Approve this exact public organic post with no spend.",
            key="post" + version,
        )
        if st.button("Publish on " + channel, disabled=not (approved and token)):
            try:
                send(folder, channel, account, copy, image, title, token, version, api)
                st.rerun()
            except NeedInput as exc:
                st.warning(str(exc))
            except Exception:
                st.warning(
                    "Could not verify the post. Check your account before retrying."
                )


def show_site(asset, folder, program):
    st.subheader("Review your website")
    components.html(asset["html"], height=580, scrolling=True)
    for label, k in [
        ("Search visibility", "seo"),
        ("Email and social drafts", "collateral"),
        ("Traffic priorities and conversion tests", "traffic"),
        ("Claims review", "review"),
    ]:
        with st.expander(label):
            st.write(asset[k])
    st.download_button("Download preview", archive(asset["files"]), "preview.zip")
    release = load(folder / "release.json")
    if release:
        st.write("Last publication check", release)
        if release["status"] == "unverified":
            if st.checkbox(
                "I checked hosting and confirmed that this deployment failed"
            ):
                if st.button("Clear failed attempt and require fresh approval"):
                    with FileLock(str(folder / "release.json") + ".lock", timeout=0):
                        if load(folder / "release.json") == release:
                            save(
                                folder / ("failed-" + release["version"] + ".json"),
                                release,
                            )
                            (folder / "release.json").unlink()
                    st.rerun()
        if release["status"] == "verified":
            observe(folder, release["version"])
            distribute(folder, release, asset)
    st.subheader("Connect your referral link")
    st.caption(
        "The preview uses the product website. Enter your own referral link to prepare a release."
    )
    if (
        load(folder / "enrollment.json").get("program") != program
        or load(folder / "enrollment.json").get("status") != "Approved by merchant"
    ):
        st.info("Confirm your program approval above before attaching your link.")
        return
    link = st.text_input("Affiliate link", key="link" + folder.name)
    if not link:
        return
    project = st.text_input(
        "Existing Cloudflare Pages project", key="project" + folder.name
    )
    if not project:
        return
    index = st.checkbox(
        "Include an ownership file and submit this page to IndexNow after verification"
    )
    script = st.text_input("Optional Plausible script URL")
    try:
        site = host(project)
        files = package(asset, link, site, script, index)
    except ValueError as e:
        st.warning(str(e))
        return
    version = digest(files, project)
    st.download_button("Download release", archive(files), "site.zip")
    st.write("Destination", site)
    with st.expander("Hosting access"):
        credentials = {
            k: st.text_input(label, type="password")
            for k, label in [
                ("CLOUDFLARE_ACCOUNT_ID", "Account ID"),
                ("CLOUDFLARE_API_TOKEN", "Hosting credential"),
            ]
        }
    approved = st.checkbox(
        "I reviewed the claims, link and integrations. Publish this version to "
        + site
        + " on my existing plan with no additional spending.",
        key=version,
    )
    existing = release.get("version") == version
    if st.button(
        "Recheck live version" if existing else "Publish website",
        disabled=not (approved or existing),
    ):
        try:
            publish(folder, files, project, version if approved else None, credentials)
            st.rerun()
        except NeedInput as e:
            st.warning(str(e))
        except Exception:
            st.warning(
                "Publication or submission could not be verified. Check hosting and recheck this version before retrying."
            )


with st.sidebar:
    st.title("Marketing OS")
    mode = st.radio(
        "Workspace",
        [
            "Affiliate launch",
            "Digital product",
            "Campaign studio",
            "Connected tools",
            "Practice",
        ],
    )
    with st.expander("Service access"):
        local = st.checkbox("Use a local model")
        if local:
            base = st.text_input("Local service", "http://localhost:11434/v1")
            model = st.text_input("Installed model")
            key = st.text_input("Local access if required", type="password")
            if (
                urlsplit(base).hostname not in ("localhost", "127.0.0.1")
                or urlsplit(base).scheme != "http"
            ):
                st.error("Use a local HTTP address.")
                st.stop()
        else:
            base = "https://openrouter.ai/api/v1"
            model = st.text_input("Free model", "openrouter/free")
            key = st.text_input("OpenRouter key", type="password") or os.getenv(
                "OPENROUTER_API_KEY"
            )
            if model != "openrouter/free" and not model.endswith(":free"):
                st.stop()
        brave = st.text_input(
            "Optional Brave key for an authorized free plan", type="password"
        ) or os.getenv("BRAVE_SEARCH_API_KEY")
        servers = load(ROOT / "servers.json")
        credentials = {
            name: st.text_input(name + " access", type="password")
            for name, config in servers.items()
            if config.get("token_env")
        }
        mock = mode == "Practice"
        ask = (
            make_gateway(base, model, key, mock)
            if mock or (model and (local or key))
            else None
        )
        if st.button("Check connection", disabled=not ask or mock):
            try:
                if not ask("Connection", "Reply OK", "OK").strip():
                    raise ValueError()
                st.success("Connected")
            except Exception:
                st.error("Check access and model availability.")
    with st.expander("Reset project memory"):
        st.caption("Archive all saved campaigns and checkpoints. Connections and brand profiles stay. Stop other app instances and monitoring workers first.")
        confirmed = st.checkbox("I want to start with no saved projects")
        if st.button("Start Fresh", disabled=not confirmed):
            projects = [p for p in ROOT.iterdir() if p.is_dir() and not p.is_symlink()
                        and len(p.name) == 64 and all(c in "0123456789abcdef" for c in p.name)]
            try:
                with ExitStack() as locks:
                    for project in projects:
                        locks.enter_context(FileLock(str(project / "state.json") + ".lock", timeout=0))
                    backup = ROOT / ".archive" / uuid4().hex
                    backup.mkdir(parents=True, mode=0o700)
                    for project in projects:
                        project.rename(backup / project.name)
            except (Timeout, OSError):
                st.error("Reset could not finish. Stop other instances and check the archive before retrying.")
            else:
                for name in list(st.session_state):
                    if name.startswith(("goal", "revision_goal", "changes")):
                        del st.session_state[name]
                st.rerun()
    st.caption("No ad purchases. Use existing free or non-metered services only.")
    if not ask:
        st.info(
            "Connect a writing service under Service access to continue beyond research."
        )
    if not mock:
        recent = [
            load(p)
            for p in sorted(
                ROOT.glob("*/brief.json"), key=lambda p: p.stat().st_mtime, reverse=True
            )
        ]
        for item in [i for i in recent if i["mode"] == mode][:10]:
            label = item["goal"]
            if item["options"].get("channels"):
                label += " · " + item["options"]["channels"]
            if item["options"].get("angle"):
                label += " · " + item["options"]["angle"][:30]
            if item["options"].get("target"):
                label += " · $" + str(item["options"]["target"])
            if item["options"].get("changes"):
                label += (
                    " · revision "
                    + str(len(item["options"]["changes"]))
                    + " · "
                    + item["options"]["changes"][-1]["note"][:24]
                )
            if st.button(label, key=identity(item)):
                st.session_state["goal" + mode] = item["goal"]
                if mode == "Affiliate launch":
                    st.session_state.update(channels=MODES[0], angle="", target=0)
                    st.session_state["revision_goal"] = item["goal"]
                    st.session_state["changes"] = item["options"].get("changes", [])
                st.session_state["brand_choice"] = (
                    item["options"].get("brand", {}).get("name", "None")
                )
                for k, v in item["options"].items():
                    st.session_state[k] = v

st.title(mode)
affiliate = mode == "Affiliate launch"
goal = st.text_input(
    "Product or category" if affiliate else "What should we accomplish?",
    key="goal" + mode,
    max_chars=250 if affiliate else 2000,
).strip()
options = {}
records = None
if mode in ("Affiliate launch", "Campaign studio", "Digital product"):
    profiles = load(ROOT / "brands.json")
    with st.expander("Brand guidelines"):
        selected = st.selectbox(
            "Saved profile", ["None", *profiles], key="brand_choice"
        )
        if selected != "None":
            options["brand"] = profiles[selected]
            st.write(profiles[selected])
        with st.form("brand_editor"):
            name = st.text_input("New profile name")
            voice = st.text_area("Voice, audience and messaging rules")
            avoid = st.text_input("Prohibited phrases separated by commas")
            if st.form_submit_button("Save reusable profile"):
                with FileLock(str(ROOT / "brands.lock")):
                    profiles = load(ROOT / "brands.json")
                    if (
                        name.strip()
                        and name.strip() not in ("None", *profiles)
                        and voice.strip()
                    ):
                        profiles[name.strip()] = dict(
                            name=name.strip(),
                            voice=voice,
                            avoid=[x.strip() for x in avoid.split(",") if x.strip()],
                        )
                        save(ROOT / "brands.json", profiles)
                        st.rerun()
                    else:
                        st.warning(
                            "Choose a unique profile name and supply guidelines."
                        )
if affiliate:
    channels = st.selectbox("Traffic sources", MODES, key="channels")
    if channels != MODES[0]:
        options["channels"] = channels
        st.info(
            "Paid channels are for planning only. No ads will run or incur charges."
        )
    with st.expander("Audience insight and revenue goal"):
        angle = st.text_area("Your angle or idea to test", key="angle", max_chars=1200)
        target = st.number_input(
            "Monthly affiliate commission goal in USD (zero skips)",
            min_value=0,
            key="target",
        )
        if angle.strip():
            options["angle"] = angle
        if target:
            options["target"] = target
    if goal and recall(ROOT, goal):
        st.caption(
            "Previous weekly performance is available for this objective. New drafts will use it."
        )
    with st.expander("Optional sources and recovery"):
        options["seed"] = st.text_input("Official program URL", key="seed")
        options["product"] = st.text_input("Product website", key="product")
        upload = st.file_uploader(
            "Bing US export with query, clicks, impressions and date columns",
            type="csv",
        )
        if upload:
            try:
                records = list(
                    csv.DictReader(io.StringIO(upload.getvalue().decode("utf-8-sig")))
                )
                if (
                    not records
                    or len(records) > 200
                    or not all(
                        r["query"]
                        and r["date"]
                        and 0 <= int(r["clicks"]) <= int(r["impressions"])
                        for r in records
                    )
                ):
                    raise ValueError()
                records = [
                    {k: r[k] for k in ("query", "date", "clicks", "impressions")}
                    for r in records
                ]
            except Exception:
                st.error("Check columns and counts. Supply up to 200 rows.")
                st.stop()
elif mode == "Campaign studio":
    options["brief"] = st.text_area(
        "Optional product facts and constraints", key="brief"
    )
elif mock:
    st.warning("Practice only. All drafts are simulated.")
elif mode == "Connected tools" and not servers:
    st.info(
        "No services connected. Configure trusted read-only tools in the workspace settings file."
    )
if not goal:
    st.stop()
if not mock:
    with st.expander("Find and connect research services"):
        categories = needs(goal + (" affiliate Bing" if affiliate else ""))
        st.caption(
            "Suggested capabilities · "
            + ", ".join(categories)
            + ". Only generic capability names go to the public registry. Check provider ownership before connecting."
        )
        if st.button("Find compatible services"):
            matches = {}
            for category in categories:
                try:
                    matches.update(registry(category))
                except Exception:
                    st.warning("Registry unavailable for " + category)
            st.session_state["matches"] = matches
        matches = st.session_state.get("matches", {})
        if matches:
            url = st.selectbox("Provider endpoint", list(matches))
            st.text(matches[url])
            if st.checkbox("I trust this provider and authorize listing its tools"):
                token = st.text_input(
                    "Optional bearer credential for this provider",
                    type="password",
                    key=identity(url),
                )
                config = {"url": url}
                if token:
                    config["token_env"] = "MARKETING_MCP_" + identity(url)[:16]
                if st.button("Inspect available tools"):
                    catalog = asyncio.run(
                        MCPGateway({url: config}, {url: token}).discover()
                    )[url]
                    if catalog["status"] == "ok":
                        st.session_state["catalog" + url] = catalog["tools"]
                    else:
                        st.warning("Unable to connect. Check access with the provider.")
                catalog = st.session_state.get("catalog" + url, [])
                if catalog:
                    allowed = st.multiselect(
                        "Authorize only free, read-only tools",
                        [t["name"] for t in catalog],
                    )
                    if st.button("Save connection", disabled=not allowed):
                        with FileLock(str(ROOT / "servers.lock")):
                            configs = load(ROOT / "servers.json")
                            configs[url] = dict(config, read_only_tools=allowed)
                            save(ROOT / "servers.json", configs)
                        st.success(
                            "Saved. Approved read-only tools are available to Affiliate launch and Connected tools. Re-enter private credentials under Service access."
                        )
guided = False
if affiliate:
    guided = st.checkbox("Pause after each group of independent steps for my review")
    if st.session_state.get("revision_goal") == goal and st.session_state.get(
        "changes"
    ):
        options["changes"] = st.session_state["changes"]
        st.caption(
            "Revision "
            + str(len(options["changes"]))
            + " · "
            + options["changes"][-1]["note"]
        )
folder = ROOT / identity(mode, goal, options, records)
folder.mkdir(mode=0o700, exist_ok=True)
path = folder / "state.json"
state = load(path)
from playbooks import GUIDES

with st.expander("Research methods"):
    for label, (title, link, method) in GUIDES.items():
        st.markdown(f"**{label}** · [{title}]({link})")
        st.write(method)
if mode == "Digital product":
    from digital import studio

    st.caption(
        "Research a buyer problem and comparable price, then draft an original workbook and a private sales page. No checkout or publishing."
    )
    if st.button(
        "Resume product" if state else "Research and create", disabled=not ask
    ):
        save(folder / "brief.json", dict(mode=mode, goal=goal, options=options))
        try:
            state = studio(path, goal, ask, options.get("brand"), brave)
        except Timeout:
            st.info("This project is already running.")
    for reason in state.get("errors", {}).values():
        st.warning(reason)
    output = state.get("results", {})
    if "Opportunity" in output:
        st.json(output["Opportunity"]["report"])
    if "Product" in output:
        components.html(output["Product"]["index.html"], height=540, scrolling=True)
        st.download_button(
            "Download private product bundle",
            archive(output["Product"]),
            "workbook.zip",
        )
    st.stop()
if st.button(
    "Resume" if state else "Start", type="primary", disabled=not affiliate and not ask
):
    save(folder / "brief.json", dict(mode=mode, goal=goal, options=options))
    progress = st.empty()
    try:
        if affiliate:
            state = campaign(
                path,
                goal,
                ask,
                brave,
                records,
                progress=lambda name: progress.info("Working on " + name.lower()),
                guided=guided,
                gateway=ResearchGateway(servers, credentials) if servers else None,
                **options,
            )
        else:
            with FileLock(str(path) + ".lock", timeout=0):
                if mode == "Connected tools":
                    gateway = ResearchGateway(servers, credentials)
                    state = asyncio.run(
                        act(goal, ask, gateway, path, graded=True, limit=10)
                    )
                else:

                    def research(agent, objective, task, practice):
                        if practice or agent not in {"research", "seo", "traffic"}:
                            return {"status": "not_run"}
                        if servers:
                            try:
                                receipt = asyncio.run(
                                    act(
                                        goal + " " + task,
                                        ask,
                                        ResearchGateway(servers, credentials),
                                        folder / (identity(task) + ".json"),
                                        limit=5,
                                        graded=True,
                                    )
                                )
                                if receipt["status"] == "complete":
                                    return dict(
                                        status="ok",
                                        sources=[
                                            dict(
                                                summary=receipt["summary"],
                                                receipts=receipt["history"],
                                            )
                                        ],
                                    )
                            except Exception:
                                pass
                        evidence = lookup(goal + " " + task, brave)
                        pages = []
                        for hit in evidence["sources"][:4]:
                            try:
                                page = read_page(hit["url"])
                                if len(page["text"]) >= 100:
                                    pages.append(
                                        dict(url=hit["url"], text=page["text"][:5000])
                                    )
                            except Exception:
                                continue
                            if len(pages) == 2:
                                break
                        return dict(
                            evidence,
                            sources=pages,
                            status="ok" if pages else "unavailable",
                        )

                    for role, value in run(
                        goal
                        + "\n"
                        + options.get("brief", "")
                        + (
                            "\nApply these brand guidelines: "
                            + json.dumps(options["brand"])
                            if "brand" in options
                            else ""
                        ),
                        ask,
                        mock,
                        load(path),
                        lambda x: save(path, x),
                        research,
                    ):
                        if role == "Progress":
                            progress.info("Preparing campaign materials")
                        if role == "Supervisor":
                            save(folder / "summary.json", dict(summary=value))
                        if role == "Run status":
                            save(folder / "status.json", json.loads(value))
                    state = load(path)
        progress.empty()
    except Timeout:
        st.info("This project is already running.")
    except Exception:
        state = load(path)
        st.warning(
            "Work paused. Check your service connections and resume. Saved results are preserved."
        )
results = state.get("results", {})
if affiliate:
    if state.get("status") == "review":
        st.info(
            "Review the completed steps below. Resume to continue or create a revision."
        )
    if results or state.get("errors"):
        from revisions import fork, summary, STEPS

        with st.expander("Review decisions and give feedback"):
            for change in options.get("changes", []):
                st.write(change["step"], change["note"])
            step = st.selectbox(
                "Step to review",
                [k for k in STEPS if k in results or k in state.get("errors", {})],
                key="step" + folder.name,
            )
            if step in results:
                st.write(summary(step, results[step]))
            else:
                st.write(state["errors"][step])
            note = st.text_area(
                "What should change?", key=folder.name + step, max_chars=1200
            )
            query = ""
            if step in ("Programs", "Market", "Bing US") and not records:
                query = st.text_input(
                    "Optional replacement public search topic",
                    key="query" + folder.name + step,
                )
            st.caption(
                "The original stays available. Only the selected step and dependent work are reset. Notes go to the writing service. Only explicit search terms go to public search."
            )
            if st.button("Save as a new revision", disabled=not note.strip()):
                revision = fork(state, step, note, query.strip())
                revised_options = dict(options, changes=revision["changes"])
                target_folder = ROOT / identity(mode, goal, revised_options, records)
                target_folder.mkdir(exist_ok=True, mode=0o700)
                with FileLock(str(target_folder / "state.json") + ".lock", timeout=0):
                    if not (target_folder / "state.json").exists():
                        save(target_folder / "state.json", revision)
                        save(
                            target_folder / "brief.json",
                            dict(mode=mode, goal=goal, options=revised_options),
                        )
                st.session_state.update(revision_goal=goal, changes=revision["changes"])
                st.rerun()
            if options.get("changes"):
                previous = dict(options)
                previous["changes"] = previous["changes"][:-1]
                if not previous["changes"]:
                    previous.pop("changes")
                prior = load(
                    ROOT / identity(mode, goal, previous, records) / "state.json"
                ).get("results", {})
                if "Recommendation" in prior and "Recommendation" in results:
                    st.write(
                        "Previous recommendation",
                        summary("Recommendation", prior["Recommendation"]),
                    )
                    st.write(
                        "Revised recommendation",
                        summary("Recommendation", results["Recommendation"]),
                    )
                if "Website" in prior and "Website" in results:
                    st.download_button(
                        "Download previous page",
                        archive(prior["Website"]["files"]),
                        "previous.zip",
                    )
                if st.button("Return to previous version"):
                    st.session_state["changes"] = previous.get("changes", [])
                    st.rerun()
    if state.get("events"):
        with st.expander("Project activity"):
            st.dataframe(state["events"][-25:])
    for name, reason in state.get("errors", {}).items():
        st.warning(name + " • " + reason)
    for name in ("Programs", "Merchant terms", "Market", "Bing US"):
        if name in results and (name != "Merchant terms" or results[name]["pages"]):
            with st.expander(name + " · research collected"):
                group = results[name]
                if name == "Programs":
                    st.caption(
                        "Discovery sources may include directories. Commission terms still require merchant verification."
                    )
                if group.get("scope"):
                    st.info(group["scope"])
                for page in group.get("pages", []):
                    st.write(page["url"])
                    st.caption("Read " + page.get("observed", "date unavailable")[:10])
                for sample in group.get("samples", []):
                    provider = sample.get("provider", "Bing US")
                    if sample.get("source"):
                        label = "Open Bing query" if provider == "Bing US" else "Open first result"
                        st.link_button(label, sample["source"])
                    st.caption(
                        provider
                        + " · observed "
                        + sample["observed"][:10]
                        + " · provider-specific result positions; not search volume"
                    )
                    for hit in sample["sources"]:
                        st.write(f"Position {hit['position']} · {hit['title']}")
                        st.write(hit["url"])
                if group.get("imported"):
                    st.dataframe(group["imported"])
                st.download_button(
                    "Download source details",
                    json.dumps(group, indent=2),
                    name + ".json",
                    key="sources-" + name,
                )
    if "Recommendation" in results:
        choice = results["Recommendation"]
        st.subheader(choice["selected"]["name"])
        program = choice["selected"]["commission"]["url"]
        enrollment = folder / "enrollment.json"
        with st.expander("Join the affiliate program"):
            st.link_button("Open merchant application and terms", program)
            st.write(
                "Prepare your audience, publishing channels, original content and disclosure approach. Complete account setup and accept terms directly with the merchant."
            )
            stages = [
                "Not applied",
                "Awaiting decision",
                "Approved by merchant",
                "Declined",
            ]
            previous = load(enrollment)
            status = st.selectbox(
                "Your reported enrollment status",
                stages,
                index=(
                    stages.index(previous["status"])
                    if previous.get("program") == program
                    else 0
                ),
                key=identity(folder.name, program),
            )
            if st.button("Save enrollment status"):
                save(enrollment, dict(program=program, status=status))
                st.rerun()
        with st.expander("Measure affiliate results by channel"):
            st.caption(
                "Upload one row per date and channel with columns date, channel, clicks, approved_orders, net_usd. Each upload replaces the previous snapshot for this campaign."
            )
            uploaded = st.file_uploader("Network report", type="csv", key=folder.name)
            if uploaded and st.button("Import performance"):
                try:
                    report = channel_report(uploaded.getvalue())
                    save(
                        folder / "network.json",
                        dict(report, goal=goal, program=program),
                    )
                except Exception:
                    st.warning("Check dates, column names, numbers and duplicate rows.")
            feed = folder / "feed.json"
            if feed.exists():
                st.write("Authorized hourly export", load(feed)["host"])
                st.write(
                    load(folder / "feed-status.json") or "Awaiting first collection"
                )
                if st.button("Stop sales sync"):
                    with FileLock(str(folder / "feed.lock")):
                        feed.unlink(missing_ok=True)
                    st.rerun()
                if st.button("Sync sales now"):
                    try:
                        sync(folder)
                    except Exception:
                        st.warning(
                            "Check report access and format. Previous data preserved."
                        )
                    else:
                        st.rerun()
            else:
                names = [
                    k[15:-4]
                    for k in os.environ
                    if k.startswith("MARKETING_FEED_") and k.endswith("_URL")
                ]
                if names:
                    name = st.selectbox("Publisher export", names)
                    host_name = urlsplit(
                        os.environ["MARKETING_FEED_" + name + "_URL"]
                    ).hostname
                    st.write("Source", host_name)
                    if st.button("Authorize hourly sales sync for this program"):
                        save(
                            feed,
                            dict(name=name, host=host_name, goal=goal, program=program),
                        )
                        st.rerun()
                else:
                    st.caption(
                        "For automatic collection, configure a publisher CSV feed and run the monitoring worker. See README."
                    )
            network = load(folder / "network.json")
            if network:
                st.caption(
                    network["origin"]
                    + " · "
                    + network["start"]
                    + " to "
                    + network["end"]
                )
                st.dataframe(network["channels"])
                st.info(route(network)[1])

        report = choice["report"]
        st.write(report["reason"])
        with st.expander("Compare affiliate terms"):
            for offer in report["offers"]:
                st.subheader(offer["name"])
                st.text(offer["commission"]["quote"])
                st.text(offer["terms"]["quote"])
                st.write(offer["commission"]["url"])
        if any(topic in report for topic in ("demand", "growth", "competition")):
            with st.expander("Demand, growth and competition"):
                for topic in ("demand", "growth", "competition"):
                    if isinstance(report.get(topic), dict):
                        st.subheader(topic.capitalize())
                        st.write(report[topic].get("analysis", ""))
                        st.write(report[topic].get("url", ""))
        if report.get("bing_analysis"):
            with st.expander("Optional search observations"):
                st.write(report["bing_analysis"])
        st.info(report["limitations"])
        with st.expander("Recommendation review"):
            st.caption(
                "Automated assessment from 0 to 2 per criterion. Verify the sources before publishing."
            )
            st.table(
                [
                    {"Criterion": k.replace("_", " ").capitalize(), "Score": v}
                    for k, v in choice["review"]["scores"].items()
                ]
            )
            st.download_button(
                "Download recommendation and citations",
                json.dumps(choice, indent=2),
                "recommendation.json",
            )
    if "Website" in results:
        with st.expander("Weekly offer, page and traffic review"):
            flag = folder / "weekly-enabled"
            st.caption(
                "Requires the monitoring worker and its free OpenRouter connection. Sends campaign evidence and performance summaries to the model. Can prepare private revisions only."
            )
            if flag.exists():
                if st.button("Disable future reviews"):
                    flag.unlink(missing_ok=True)
                    st.rerun()
            elif st.button("Authorize weekly reviews and private drafts"):
                flag.touch()
                st.rerun()
            last = load(folder / "weekly.json")
            if last:
                st.write(last["date"], last["reason"])
                for topic, decision in last.get("reviews", {}).items():
                    st.write(topic, decision)
                if last.get("draft"):
                    revised = load(
                        folder / ("review-week-" + last["date"]) / "state.json"
                    )["results"]
                    st.write(revised["Recommendation"]["report"]["reason"])
                    st.download_button(
                        "Download weekly draft",
                        archive(revised["Website"]["files"]),
                        "weekly.zip",
                    )
            else:
                st.caption("No completed review recorded yet.")
        history = recall(ROOT, goal) + network_history(ROOT, goal)
        if history:
            with st.expander("Optimize from weekly results"):
                st.write(
                    history[0]
                    .get("weekly", {})
                    .get(
                        "suggested_test",
                        "Review click and commission differences before changing traffic allocation.",
                    )
                )
                st.caption(
                    "Creates a separate draft using your saved research. Your current website stays unchanged."
                )
                if st.button("Prepare a new version", disabled=not ask):
                    variant = folder / ("review-" + identity(history)[:16])
                    variant.mkdir(exist_ok=True)
                    version_path = variant / "state.json"
                    if not version_path.exists():
                        save(
                            version_path,
                            dict(
                                goal=goal,
                                results={
                                    k: v
                                    for k, v in results.items()
                                    if k not in ("Performance review", "Website")
                                },
                            ),
                        )
                    with st.spinner(
                        "Reviewing measured performance and drafting improvements"
                    ):
                        campaign(version_path, goal, ask, brave, records, **options)
                revised = load(
                    folder / ("review-" + identity(history)[:16]) / "state.json"
                )
                for message in revised.get("errors", {}).values():
                    st.warning(message)
                replacement = revised.get("results", {}).get("Website")
                if replacement:
                    components.html(replacement["html"], height=500, scrolling=True)
                    st.write(replacement["traffic"])
                    st.download_button(
                        "Download revised preview",
                        archive(replacement["files"]),
                        "revision.zip",
                    )
        show_site(results["Website"], folder, program)
    if state and st.button(
        "Refresh research and rebuild", disabled=(folder / "release.json").exists()
    ):
        with FileLock(str(path) + ".lock", timeout=0):
            path.unlink(missing_ok=True)
        st.rerun()
elif mode == "Connected tools":
    if state:
        st.write(state["status"].replace("_", " ").capitalize())
        if state.get("summary"):
            st.write(state["summary"])
        with st.expander("Tool receipts and review"):
            st.json(state)
else:
    status = load(folder / "status.json")
    if status.get("status") == "incomplete":
        st.warning("Incomplete. Check research and service access, then resume.")
    summary = load(folder / "summary.json").get("summary", "")
    if summary:
        st.write(summary)
    for task in state.get("plan", []):
        if task["id"] in results:
            with st.expander(task["task"]):
                st.write(results[task["id"]])
    if state:
        with st.expander("Research and quality scores"):
            st.json({k: state.get(k) for k in ("evidence", "assessments")})
        st.download_button(
            "Download drafts", "\n\n".join([summary, *results.values()]), "campaign.md"
        )
