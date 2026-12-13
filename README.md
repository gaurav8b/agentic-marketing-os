# Agentic Marketing OS

A local, single-operator Streamlit workbench for evidence-based marketing. Live runs can stop with partial results. Review the sources and claims before using any draft.

## Quick start (current pilot)

Use Python 3.11+ and Git. You need access to this private GitHub repository and your own OpenRouter API key.

On macOS, open Terminal:

```sh
git clone --branch fix/category-search-validation https://github.com/gaurav8b/agentic-marketing-os.git
cd agentic-marketing-os
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address ::1 --server.port 8502
```

Keep that terminal running. Open another terminal tab (Command+T) and run:

```sh
open 'http://[::1]:8502'
```

On Linux use the same Python commands; open the bracketed URL manually. On Windows use `.venv\Scripts\python.exe` instead of `.venv/bin/python` after creating the environment with `py -3 -m venv .venv`. If IPv6 is unavailable, use `--server.address 127.0.0.1` and open http://127.0.0.1:8502.

### Update an existing checkout

Stop Streamlit with Control+C (not Control+Z), then run:

```sh
git fetch origin
git switch fix/category-search-validation
git pull --ff-only origin fix/category-search-validation
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address ::1 --server.port 8502
```

If the port is occupied, stop the previous process or use port 8503 in both the command and browser URL. If Git reports conflicts, do not overwrite local changes.

### First affiliate campaign

1. Under Service access enter your OpenRouter key and check connection.
2. Select Affiliate launch. To clear previous campaigns, open Reset project memory in the sidebar, confirm and click Start Fresh. Stop other app instances and monitoring workers first. Old campaigns are archived under the workspace's .archive directory; connections and brand profiles remain.
3. Enter Weight Loss or another category. Leave optional fields blank and click Start.
4. Review the recommended merchant, quoted commission and terms, then the website preview and downloadable content when available.

Bing US observations and market reports are no longer mandatory. Public search and model availability can still cause partial runs. The pilot has reached recommendation and website generation in a live user run; a final error was reported and complete end-to-end success is not yet established. Publishing is optional and not needed for this test. Keep the application private; there is no multi-user login or tenant isolation.

Offline tests: `.venv/bin/python -m unittest -v` (some older expectations may still reflect the previous research workflow).

## Workspaces

- **Campaign studio** creates a validated dependency graph from a goal. Independent specialists run concurrently. Research tasks can use configured MCP tools, then fall back to public search and page reads. Review failures trigger bounded revision. A failed reviewer leaves work incomplete. Scores are model judgments.
- **Connected tools** discovers the operator's allowed tools and chooses calls based on the goal and previous results. The reviewer checks the resulting answer against tool receipts. No write tools are exposed in the UI.
- **Affiliate launch** starts with a product or category. Program discovery and merchant terms are collected before recommendation. The recommendation must cite source passages for commission and terms; market evidence is optional. The model judges official status, relevance, interpretation and conflicts. Quotation matching alone cannot establish these. The default product source is the program site's homepage. Supply the actual product URL under optional sources if these differ.
- **Practice** exercises draft generation with clearly labeled placeholders offline.

Use **Service access** to connect a free OpenRouter model or a trusted local OpenAI-compatible service. You can also set `OPENROUTER_API_KEY` before launch. Authorization happens through credentials for existing accounts. No account creation or browser OAuth flow is included. Never enter keys in an objective or commit them. Public queries go to configured search services, and connected models receive objectives and evidence. Avoid confidential inputs. Use only connections that incur no additional charges. The application cannot verify third-party billing settings.

Research tries an optional `BRAVE_SEARCH_API_KEY`, DDGS and regional Bing. Bing US sampling separately checks region, language and query relevance. Result positions are sampled organic listings. There is no search-volume estimate. Public search can be blocked, irrelevant or incomplete. Retry, or provide up to 200 rows of actual Bing US data in CSV format with query, date, clicks and impressions. Imported data is user supplied. Verify the geography and date range independently. Do not upload confidential query data.

Select a saved objective and **Resume** after providing missing access. Completed tasks are reused. A changed brief, link to a source or imported dataset selects a different project. Reattach a CSV when reopening an imported project. Use refresh before publication to clear stale affiliate research. The local .workbench directory (override with MARKETING_HOME) stores plaintext project results, source passages, tool receipts, review scores and approved release metadata. Keep it private. Old ~/.marketing-workbench drafts are left in place and are not migrated.

## Connect MCP

Create .workbench/servers.json locally. Example configuration using a reserved example domain:

```json
{
  "research": {
    "url": "https://tools.example/mcp",
    "token_env": "RESEARCH_MCP_TOKEN",
    "read_only_tools": ["search", "read_report"]
  }
}
```

Use trusted HTTPS Streamable HTTP endpoints only. List exact free, read-only tool names. The operator is responsible for verifying their behavior. Omit token_env for public servers. For private servers set the named environment variable or enter the bearer token in Service access. Reopen the same goal and resume. A pending uncertain action is never automatically replayed.

## Publication and measurement

1. Review the recommendation, website preview and channel experiments. Enter an enrolled affiliate URL only after preview. Check the destination yourself. The app checks URL syntax and does not confirm referral ownership or enrollment.
2. Use an existing Cloudflare Pages direct upload project with main as the production branch and an existing no-extra-cost plan. Install Wrangler on PATH, for example with `npm install -g wrangler@4`. Supply CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN through the environment or hosting fields.
3. Optionally add the hosted Plausible script URL from your configured site and select IndexNow. Download the exact release for review. Preview does not load analytics. Explicit approval is tied to the project and file contents. The app verifies live HTML before submitting to IndexNow. A 200 or 202 submission response does not guarantee indexing. If deployment is uncertain, recheck before clearing the attempt.
4. For daily measurement configure PLAUSIBLE_API_KEY with existing [Stats API access](https://plausible.io/docs/stats-api), authorize monitoring on a verified release and run `.venv/bin/python monitor.py` in another terminal from this directory. Keep the process running. It checks hourly for the previous day's missing observation, records reachability and traffic, and compares two seven-day periods initially and every seven days. Use a UTC reporting timezone. Source rankings and test suggestions are advisory. Missing analytics remain missing. There is no automatic deployment, ad purchase, affiliate conversion feed or performance guarantee.

Offline tests use synthetic fixtures and in-memory services. They do not certify live model quality, hosted MCP behavior, publisher credentials, indexing or analytics. See [IndexNow documentation](https://www.indexnow.org/documentation) for submission behavior.

## Research, connections and improvement

The affiliate [operator skill](skills/affiliate/SKILL.md) guides selection and campaign generation. The workflow keeps completed evidence and records transitions and bounded retries for local work. This follows the checkpoint pattern in [LangGraph](https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/interrupts.mdx). SQLite FTS5 retrieves relevant passages from current evidence and same-objective saved snapshots. This is a lexical implementation of [retrieval-augmented generation](https://arxiv.org/abs/2005.11401). Historical records remain untrusted. Previous weekly results and publisher reports inform new drafts, drawing on the feedback approach in [Reflexion](https://arxiv.org/abs/2303.11366). No model weights change.

Use Find and connect research services to search the [MCP registry](https://registry.modelcontextprotocol.io/) by suggested capability. Only inspect providers you trust. Confirm endpoints, permissions and pricing independently. A listing is not an endorsement. Authorize individual free reads for Campaign studio or Connected tools. Affiliate discovery uses its built-in providers.

Open the merchant program page, complete the application with the merchant and record your status. Approval is self-reported. No contract, application or payment is submitted automatically. Paid traffic remains planning-only. A separate publication approval is required.

Following [Impact channel reporting](https://help.impact.com/partner/what-would-you-like-to-learn-about/platform-features/tracking/tracking-links/link-parameters/view-reports-on-sub-ids-and-shared-ids-for-partners) and [Affilimate attribution](https://affilimate.com/pricing/), export aggregated results by channel. Import UTF-8 CSV with date (YYYY-MM-DD), channel, clicks, approved_orders and net_usd. Use one row per day and channel. Uploads replace the project's current snapshot. Avoid customer details. Network totals are publisher-supplied and cannot independently establish causation. Use Optimize from weekly results to generate a separate draft for comparison, even if only a network report is available.

### Automatic sales reporting

Use a trusted HTTPS export with the same aggregate CSV columns as above, dedicated to one campaign. Configure MARKETING_FEED_STORE_URL and optional MARKETING_FEED_STORE_TOKEN (bearer authentication) in the environment of both Streamlit and monitor.py. Replace STORE with a unique uppercase source name. Do not put secrets in URLs. Restart both processes, choose the source in Measure affiliate results and authorize hourly sync. Each successful snapshot replaces the previous import. Disable sync before switching back to manual reports. This requires a compatible publisher export, not a direct merchant account login.

Under Brand guidelines save a named profile, then select it. Use a new name for a revised profile. Voice and audience are model guidance. Affiliate drafts block matching prohibited phrases. When preparing an optimization draft with sales data, the workflow adds a specialist review. Under 100 clicks triggers acquisition review as a heuristic, not a statistical threshold. Otherwise zero approved orders triggers conversion review and recorded orders trigger channel analysis. The previous published page is never automatically updated.

### Weekly decisions and original products

Under Affiliate launch, weekly review is opt-in per campaign. Run monitor.py with OPENROUTER_API_KEY configured separately from the browser. The worker checks hourly, runs three parallel reviews on the first eligible check and then every seven days, and retries interrupted reviews after a day. It checks the selected offer's quoted terms and considers recent analytics or network snapshots. Missing measurements and changed terms block new drafts. The report is advice, not an experiment result. When a test is suggested, new research and drafts go into a separate dated directory. No automatic registration, spending or publication. Disabling future reviews does not cancel work already running.

Digital product creates a private Markdown workbook and HTML sales preview. Enter a topic and intended audience. The system requires a buyer problem and a comparable dollar price on different domains. Price recommendations are hypotheses. Review originality, accuracy, margins and actual purchasing interest before distribution. No checkout, payment collection or fulfillment is connected. Research methods and their sources appear in the workspace.

### Feedback and distribution

In Affiliate launch, enable guided pauses to review each completed wave of independent work. Review decisions and give feedback creates a separate revision. Select Resume to regenerate dependent steps. Instructions are sent to the writing model. Use the separate public query field to explicitly change search wording. A new version does not inherit publication approval. Compare recommendations and download the previous draft or return to the parent. Reattach any original CSV before opening its revisions.

After a verified release, organic campaigns can prepare a [LinkedIn post](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api) or a [Pinterest Pin](https://developers.pinterest.com/docs/work-with-organic-content-and-users/create-boards-and-pins/). Use an authorized account, current API access and licensed imagery. Each post requires explicit approval. Unconfirmed submissions are not replayed automatically. These integrations have offline contract tests only. No paid posting is supported.
