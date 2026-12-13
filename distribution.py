"""Approve exactly one organic post for an already verified site."""

import json, hashlib, re
from urllib.parse import urlencode
import requests
from filelock import FileLock
from landing_workflow import public_link
from autonomous import save
from research import now
from workspace import NeedInput

ENDPOINTS = {
    "LinkedIn": "https://api.linkedin.com/rest/posts",
    "Pinterest": "https://api.pinterest.com/v5/pins",
}


def proposal(channel, site, account, copy, image="", title=""):
    link = (
        public_link(site)
        + "?"
        + urlencode({"utm_source": channel.lower(), "utm_medium": "organic_social"})
    )
    if not copy.strip() or len(copy) > 380 or re.search(r"https?://", copy, re.I):
        raise ValueError("Use up to 380 characters without links.")
    text = "Affiliate disclosure: I may earn a commission on purchases. " + copy.strip()
    if channel == "LinkedIn":
        if not re.fullmatch(r"urn:li:(person|organization):[A-Za-z0-9_-]+", account):
            raise ValueError("Check LinkedIn author identifier.")
        return dict(
            author=account,
            commentary=text + "\n" + link,
            visibility="PUBLIC",
            distribution=dict(
                feedDistribution="MAIN_FEED",
                targetEntities=[],
                thirdPartyDistributionChannels=[],
            ),
            lifecycleState="PUBLISHED",
            isReshareDisabledByAuthor=False,
        )
    if (
        channel != "Pinterest"
        or not account.isdigit()
        or not title.strip()
        or len(title) > 100
    ):
        raise ValueError("A board and title are required.")
    return dict(
        board_id=account,
        title=title,
        description=text,
        link=link,
        media_source=dict(source_type="image_url", url=public_link(image)),
    )


def fingerprint(channel, version, payload):
    return hashlib.sha256(
        json.dumps([channel, version, payload], sort_keys=True).encode()
    ).hexdigest()


def send(
    folder, channel, account, copy, image, title, token, approval, version_header=""
):
    with FileLock(str(folder / "release.json") + ".lock", timeout=0):
        release = json.loads((folder / "release.json").read_text())
        payload = proposal(channel, release["site"], account, copy, image, title)
        version = fingerprint(channel, release["version"], payload)
        if release["status"] != "verified" or approval != version:
            raise PermissionError()
        path = folder / ("post-" + version + ".json")
        if path.exists():
            return json.loads(path.read_text())
        if not token:
            raise NeedInput("Connect your publishing account.")
        headers = {"Authorization": "Bearer " + token}
        if channel == "LinkedIn":
            if not re.fullmatch(r"20\d{2}(0[1-9]|1[0-2])", version_header):
                raise NeedInput("Enter an active LinkedIn API version.")
            headers.update(
                {
                    "LinkedIn-Version": version_header,
                    "X-Restli-Protocol-Version": "2.0.0",
                }
            )
        record = dict(
            channel=channel,
            approved=now(),
            status="Unconfirmed. Check the account before any further posting.",
            content=payload,
        )
        save(path, record)
        response = requests.post(
            ENDPOINTS[channel],
            headers=headers,
            json=payload,
            timeout=25,
            allow_redirects=False,
        )
        if response.status_code in (401, 403):
            path.unlink()
            raise NeedInput("Access denied. Reconnect the account and approve again.")
        if response.status_code == 201:
            identifier = (
                response.headers.get("x-restli-id")
                if channel == "LinkedIn"
                else response.json().get("id")
            )
            if identifier:
                record.update(status="Created", receipt=identifier)
                save(path, record)
        return record
