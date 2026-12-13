"""Bind approval to exact file contents and deployment destination."""

import hashlib, html, json, os, re, shutil
from urllib.parse import urlencode
from filelock import FileLock
import requests
from autonomous import save
from execution_tools import deploy_cloudflare, fetch
from landing_workflow import public_link
from research import now
from workspace import NeedInput


def host(project):
    if not re.fullmatch("[a-z0-9][a-z0-9-]{0,57}[a-z0-9]", project):
        raise ValueError("Check your Pages project name.")
    return "https://" + project + ".pages.dev/"


def package(asset, link, site, script="", index=False):
    site = public_link(site).rstrip("/") + "/"
    old = 'class="cta" href="' + html.escape(asset["product"]) + '"'
    if old not in asset["html"]:
        raise ValueError("No preview link")
    page = asset["html"].replace(
        old, 'class="cta" href="' + html.escape(public_link(link)) + '"', 1
    )
    metadata = '<link rel="canonical" href="' + html.escape(site) + '">'
    if script:
        if not re.fullmatch(r"https://plausible\.io/js/[a-zA-Z0-9._-]+\.js", script):
            raise ValueError("Use the script URL from Plausible.")
        metadata += f'<script async src="{script}"></script><script>window.plausible=window.plausible||function(){{(plausible.q=plausible.q||[]).push(arguments)}};plausible.init=plausible.init||function(i){{plausible.o=i||{{}}}};plausible.init()</script>'
    files = {
        "index.html": page.replace("</head>", metadata + "</head>"),
        "robots.txt": "User-agent: *\nAllow: /\nSitemap: " + site + "sitemap.xml\n",
        "sitemap.xml": '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>'
        + html.escape(site)
        + "</loc></url></urlset>",
    }
    if index:
        key = hashlib.sha256(page.encode()).hexdigest()[:32]
        files[key + ".txt"] = key
    return files


def digest(files, project):
    return hashlib.sha256(
        json.dumps([project, files], sort_keys=True).encode()
    ).hexdigest()


def publish(folder, files, project, approval, credentials=None):
    site = host(project)
    version = digest(files, project)
    path = folder / "release.json"
    with FileLock(str(path) + ".lock", timeout=0):
        record = json.loads(path.read_text()) if path.exists() else {}
        if record.get("version") != version:
            if record.get("status") == "unverified":
                raise NeedInput(
                    "Check the previous deployment before publishing another version."
                )
            if approval != version:
                raise PermissionError("Review and approve this exact version.")
            credentials = credentials or {}
            if not all(
                credentials.get(k) or os.getenv(k)
                for k in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID")
            ):
                raise NeedInput("Connect the hosting account to continue.")
            if not shutil.which("wrangler"):
                raise NeedInput("Install Wrangler and restart the workspace.")
            record = dict(
                site=site, version=version, status="unverified", approved_at=now()
            )
            save(path, record)
            deploy_cloudflare(files, project, True, credentials)
            record["submitted_at"] = now()
            save(path, record)
        if fetch(site).strip() != files["index.html"].strip():
            raise NeedInput("Live content differs. Recheck after deployment finishes.")
        record.update(status="verified", verified_at=now())
        save(path, record)
        for name, key in files.items():
            if name == key + ".txt" and "indexnow" not in record:
                if fetch(site + name).strip() != key:
                    raise NeedInput("Check the live ownership file before submission.")
                result = requests.get(
                    "https://api.indexnow.org/indexnow",
                    params={"url": site, "key": key},
                    timeout=15,
                    allow_redirects=False,
                )
                record["indexnow"] = result.status_code
                save(path, record)
        return record
