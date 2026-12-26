# Deployment guide · 0.1.0

## Operating boundary

Use one process and one local disk database per trusted user. The Python HTTP server has no general sign-in or TLS. Keep port 8787 on loopback. Do not forward it from a router or expose it to a shared network. A Host check is not client authentication. Processes on the same machine, or containers on the same bridge, can spoof Host. Keep untrusted workloads separate.

Use an up-to-date Python 3.11+ with SQLite and CA certificates. Native Python reads environment variables directly. Compose can interpolate a private .env. Do not paste secrets into commands recorded in history. Inject them through a secret manager or restricted environment file. Docker administrators can inspect container variables.

## Windows

Open PowerShell in the extracted project folder. Run these commands for a manual-only first start.

```powershell
$env:RADAR_INTERVAL_MINUTES = '0'
python -m unittest -v
python -m radar
```

Open [localhost](http://127.0.0.1:8787). Use Scan now for public collection. For scheduled collection remove that override and restart. To start on login, create a user-level Task Scheduler entry with the actual Python executable, arguments `-m radar` and the project directory as Start in. Choose restart on failure and prevent parallel instances. Use a private local directory outside cloud sync for RADAR_DB.

## Linux and CM Home Server

Assume a Linux home server with systemd or Docker Compose. Hardware and installed services have not been inspected. For native systemd deployment install the application read-only in /opt/cm-radar and copy [the unit](deploy/cm-radar.service) into /etc/systemd/system. Verify /usr/bin/python3 meets the version requirement. Optional /etc/cm-radar.env must be root-owned with mode 0600. The unit uses a dynamic user, a persistent state directory, loopback binding and failure restarts.

```sh
sudo systemctl daemon-reload
sudo systemctl enable --now cm-radar
systemctl status cm-radar
curl -fsS http://127.0.0.1:8787/readyz
```

From a trusted workstation use `ssh -N -L 8787:127.0.0.1:8787 user@home-server` and open localhost. Use your actual account and server address. Keep firewall ingress blocked for the app port. Outbound HTTPS is needed only for selected connectors. Avoid mounting network filesystems for SQLite WAL.

## Docker Compose

Stop the native server first. Run `docker compose config --quiet`, then `docker compose up -d --build --wait`. Check `docker compose ps` and /readyz. The image runs as UID 10001, drops capabilities under Compose and writes to the radar-data volume. Restart policy is unless-stopped. The internal container bind is wildcard for port mapping. Only the host loopback port is published. Keep the Compose network dedicated. Avoid attaching unrelated containers or publishing with bare -p 8787:8787.

Stop with `docker compose down`. Never use -v unless you intend to delete the volume. Use Engine 28 or newer for this port mapping. Earlier versions have a [localhost publishing caveat](https://docs.docker.com/engine/network/port-publishing/). Run `python -m tests.container` with port 8787 free. It uses a randomly named Compose project, saves a bookmark, restarts, copies a SQLite backup and checks a fresh volume restore. It removes only that test project and its volumes.

## Optional providers

Exa is off by default. Before enabling any requests, obtain approval and independently verify that the provider account cannot bill overages. Set EXA_API_KEY privately, EXA_ENABLED to 1, EXA_DAILY_REQUESTS to a positive integer and EXA_MONTHLY_CENTS to an approved integer budget of at least 2. Leave all limits at zero until authorized. Restart with automatic scheduling disabled first. Providers shows usage and a persistent pause switch. Pause affects future reservations. An in-flight request can finish.

Each attempt reserves USD 0.02 in SQLite, including a possible retry after two seconds for transient failures. Five auto results with highlights are requested. The local reservation is deliberately conservative against [published pricing](https://exa.ai/docs/reference/pricing). Reported higher cost increases the ledger. Failed or unpriced attempts keep their reservation. Requests reset by UTC day, reservations by UTC month. Fixed queries cache parsed matches for 24 hours. Do not share a key across installs, reset the database to recover budget or rely on this ledger to enforce provider billing. The app cannot see account credit balances. Restoring an old backup can roll usage back.

For Telegram enable TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID privately only after destination approval. The next scan can send a digest. Up to five source-verified positive-score listings are included per scan when scoring at least 80 or saved and due within seven days. Registration suppresses alerts. Delivery receipts prevent ordinary repeats. A lost acknowledgement may cause a duplicate.

## Optional n8n

Import [the inactive workflow](integrations/n8n.json) into a trusted native n8n instance on the same machine. Review all nodes before manual execution. It calls POST /api/sync with X-Radar, waits five seconds and polls GET /api/state up to twelve times. The last node summarizes active verified records, top entries and source errors locally. A busy scan is joined. A timeout stops the workflow without cancelling the server scan. It does not send messages. Avoid storing execution data containing personal tracking fields.

Container localhost points to that container. Prefer a local private tunnel or co-located trusted host. For a dedicated shared private Docker network only, change both node URLs to the radar service host and set an independent random RADAR_AUTOMATION_TOKEN of at least 32 characters. Configure both HTTP nodes with n8n Header Auth credentials using Authorization with a Bearer token. Never embed it in workflow JSON. This grants access for a non-loopback Host to state and scan only. It does not secure the local dashboard. Do not use this arrangement across untrusted links.

## Backup and rollback

Stop the service. Copy the complete data directory including WAL and SHM files, or snapshot the stopped volume with ownership preserved. Restrict access and test restores on a separate path. Retain the previous release and its matching snapshot. On upgrade verify /healthz, /readyz, bookmark counts, source status and alerts. To roll back stop the service, restore the earlier code and matching database together, disable optional providers, then check receipts and usage before enabling any external calls. Health checks validate process and schema availability, not feed freshness.
