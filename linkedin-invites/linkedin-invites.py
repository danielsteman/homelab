#!/usr/bin/env -S uv run --script
# /// script
# dependencies = ["fastmcp>=2.10", "httpx"]
# ///
"""Send note-less LinkedIn invites to the people on an Attio list, at a human pace.

Queue: people on ATTIO_LIST with a LinkedIn URL and no `linkedin_connection_request` date.
Sent: the date is set, so they leave the queue. Any other outcome goes to SKIP_FILE and the
person stays on the list with an empty date, i.e. "connect by hand".
"""
import asyncio
import datetime
import os
import random
import sys

import httpx
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

LIST = os.environ.get("ATTIO_LIST", "linkedin_invite_queue")
PROFILE_DIR = os.path.expanduser("~/.linkedin-mcp")
SKIP_FILE = os.path.expanduser("~/.linkedin-invites-skip")
DRY_RUN = os.environ.get("DRY_RUN") == "1"
# Five weekdays of at most 15 stay under LinkedIn's ~100 invites a week.
PER_RUN = random.randint(8, 15)
SENT = {"connected", "pending", "already_connected", "accepted"}
# "unavailable" (profile page won't load) is how LinkedIn throttling showed up on 2026-12-03;
# "outcome_unknown" may already have sent, so a retry could invite twice.
STOP = {"unavailable", "outcome_unknown"}

attio = httpx.Client(
    base_url="https://api.attio.com/v2",
    headers={"Authorization": f"Bearer {os.environ['ATTIO_API_KEY']}"},
    timeout=30,
)


def queue():
    skip = set(open(SKIP_FILE).read().split()) if os.path.exists(SKIP_FILE) else set()
    entries = attio.post(f"/lists/{LIST}/entries/query", json={"limit": 500}).raise_for_status().json()["data"]
    for entry in entries:
        rid = entry["parent_record_id"]
        if rid in skip:
            continue
        values = attio.get(f"/objects/people/records/{rid}").raise_for_status().json()["data"]["values"]
        if values["linkedin"] and not values["linkedin_connection_request"]:
            yield rid, values["linkedin"][0]["value"]


async def main():
    todo = list(queue())[:PER_RUN]
    if DRY_RUN:
        print(*todo, sep="\n")
        return
    server = StdioTransport(
        "docker",
        ["run", "--rm", "-i", "--pull", "always",
         "-v", f"{PROFILE_DIR}:/home/pwuser/.linkedin-mcp",
         "stickerdaniel/linkedin-mcp-server:latest"],
    )
    async with Client(server) as linkedin:
        for i, (rid, url) in enumerate(todo):
            if i:
                pause = random.uniform(120, 600)
                if random.random() < 0.15:
                    pause += random.uniform(600, 1800)
                await asyncio.sleep(pause)
            result = await linkedin.call_tool("connect_with_person", {"linkedin_username": url}, raise_on_error=False)
            # A tool error (expired login, browser trouble) is not about this person: stop, keep them queued.
            if result.is_error:
                sys.exit(f"stopping for today: {url}: {result.content[0].text if result.content else 'tool error'}")
            status = (result.structured_content or {}).get("status")
            print(rid, url, status, flush=True)
            if status in SENT:
                attio.patch(
                    f"/objects/people/records/{rid}",
                    json={"data": {"values": {"linkedin_connection_request": datetime.date.today().isoformat()}}},
                ).raise_for_status()
                continue
            with open(SKIP_FILE, "a") as f:
                f.write(rid + "\n")
            if status in STOP:
                sys.exit(f"stopping for today: {status}")


asyncio.run(main())
