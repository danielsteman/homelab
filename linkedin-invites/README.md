# LinkedIn invites

Sends LinkedIn connection requests without a note to the people on the Attio list
**LinkedIn invite queue** (`linkedin_invite_queue`), from the homelab's residential IP.

- Runs on weekdays, starting at a random time between 09:00 and 11:00 Europe/Amsterdam.
- Sends 8–15 invites per run, 2–10 minutes apart, with an occasional extra 10–30 minute break.
- It invites a person on the list who has a `LinkedIn` URL and an empty `LinkedIn connection request` date.
- **Sent:** the date is set, so the person leaves the queue.
- **`follow_only`, `connect_unavailable` and similar:** the person stays on the list with an empty
  date, which means "connect by hand". `~/.linkedin-invites-skip` stops the script from retrying them.
- **Profile pages fail to load (`unavailable`), the outcome is unknown, or the tool errors**
  (expired login, browser trouble): the run stops and the rest waits until the next run.

Adding someone to the list is the approval to invite them. One person per company.

The LinkedIn server ([stickerdaniel/linkedin-mcp-server](https://github.com/stickerdaniel/linkedin-mcp-server))
runs in Docker over stdio, started by the script itself, so nothing listens on the network.

## Setup

Requires `uv` at `~/.local/bin/uv`, Docker usable by your user, and this repo at `~/homelab`.
If it lives elsewhere, change the paths in the service file.

```bash
cd ~/homelab/linkedin-invites
cp env.example .env && chmod 600 .env   # Attio access token with read/write on records and lists

# Sign in to LinkedIn once. Open http://<homelab>:6080/... (the URL it prints) and let the command exit on its own.
mkdir -p ~/.linkedin-mcp
docker run -it --rm -v ~/.linkedin-mcp:/home/pwuser/.linkedin-mcp -p 6080:6080 \
  stickerdaniel/linkedin-mcp-server:latest --login --login-viewer

# Check the queue without sending anything
set -a; . ./.env; set +a; DRY_RUN=1 ~/.local/bin/uv run --script linkedin-invites.py

loginctl enable-linger "$USER"
systemctl --user link ~/homelab/linkedin-invites/linkedin-invites.{service,timer}
systemctl --user enable --now linkedin-invites.timer
```

Logs: `journalctl --user -u linkedin-invites`. Run now: `systemctl --user start linkedin-invites`.

When runs stop on a tool error about the session, sign in again with the login command above.
