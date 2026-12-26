# CM Opportunity Radar

**v0.1.0 · MIT**
Local-first discovery for AI credits, GPU access, developer tools, grants, hackathons and open-source projects. Search and track opportunities on one computer with Python, SQLite and a browser.

![Light dashboard with the bundled directory](docs/images/overview.png)

[Dark dashboard](docs/images/dark.png) · [Mobile view](docs/images/mobile.png) · [Deployment](DEPLOYMENT-GUIDE.md) · [Test evidence](TEST-REPORT.md)

Screenshots were captured from a fresh local database before any remote scan. Counts change with scan results, verification age and deadlines. No personal database is distributed.

## Quick start

Use Python 3.11 or newer with SQLite. From the project root run the following.

```sh
python -m unittest -v
python -m radar
```

Open [the dashboard](http://127.0.0.1:8787). On systems where Python 3 is named python3, use that executable. Stop with Ctrl+C. No pip install, account, key or hosted infrastructure is needed.

The default process loads eight editorial records, runs the free collectors on startup and repeats six hours after each completed scan. For a local-only first start set `$env:RADAR_INTERVAL_MINUTES='0'` in PowerShell or use `RADAR_INTERVAL_MINUTES=0 python -m radar` on Linux. Scan now still uses the network. A one-shot `python -m radar --sync` prints source health. Use a single process for each database.

## Review an opportunity

1. Filter by category, status or deadline. Search includes provider, description, audience, geography and registration. The top metrics describe the entire local database.
2. Open a row for source evidence, geographic mentions, eligibility hints and score details. Check the original before acting. Dollar values are advertised amounts or ceilings. The largest value metric takes the maximum across source-verified, unexpired entries with an amount. Offers are never summed.
3. Bookmark the listing. Set eligibility and registration separately. An earlier upcoming personal reminder takes precedence until it passes or is cleared. Asterisks indicate active reminders.
4. Check Sources for latest attempts and Providers for Exa usage and pause controls. Light and dark themes persist in the browser.

## Evidence and priority

**Source verified** requires an editorial check against a listed program or event, or a GitHub API match for an active repository with reported MIT license, within 30 UTC calendar days. The [directory](radar/catalog.json) was reviewed December 26, 2026. A rescan does not renew its review date. Check every entry before updating the date in sources.py.

**Unverified** covers stale evidence, search results, community claims and RSS articles. Multiple mentions do not prove an offer. A canonical URL can match independently verified evidence. Even a verified source cannot guarantee available funding, acceptance, geographic eligibility, code security or redemption.

Category base scores are 60 for AI credits, 58 for GPU offers, 55 for developer resources, 53 for hackathons, 50 for business and 45 for open source. Verification adds 25, a deadline within 30 days adds 10 and eligible status adds 5. Stale evidence loses 15 and applied or registered status loses 20. Closed, expired or ineligible entries score zero. Dates are calendar days in UTC. Missing dates mean unknown.

## How it works

- [Collectors](radar/sources.py) load a reviewed directory, GitHub repository search, two RSS feeds and seven Hacker News queries through Algolia. These are eleven collection jobs across fewer independent publishers. Each result has provenance. No general web crawler runs.
- [Extraction](radar/extract.py) uses deterministic phrase rules for English, French, Spanish, Arabic and Chinese with limited Portuguese and German patterns. Deadlines include ISO, unambiguous day-first slash dates, month phrases and Chinese dates. Language coverage varies. Geographic mentions may describe exclusions. No translation model or agent executes remote instructions.
- [Storage](radar/store.py) normalizes URLs and preserves per-source evidence and local annotations. Campaign tags and GitHub case differences are normalized. Reused URLs and alternate domains can still confuse deduplication. Failed scans retain earlier records.
- [Exa](radar/exa.py) optionally searches six topics using fixed queries, five results, bounded retry, SQLite usage reservations and a 24-hour cache. Live use requires separate authorization. Free sources operate independently.
- [HTTP service](radar/__main__.py) serves the [browser interface](radar/web/) and JSON API. State and searches stay local unless optional notifications are configured. External listing links open outside the app.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| RADAR_DB | data/opportunities.sqlite | Private SQLite file |
| RADAR_INTERVAL_MINUTES | 360 | Automatic scan delay, zero for manual scans |
| RADAR_BIND / PORT | 127.0.0.1 / 8787 | Keep native binding private |
| EXA_ENABLED / EXA_API_KEY | 0 / blank | Explicit opt-in and private server key |
| EXA_DAILY_REQUESTS / EXA_MONTHLY_CENTS | 0 / 0 | Daily attempts and monthly local reservation limit |
| TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID | blank | Optional outbound reminders and discovery digests |
| RADAR_AUTOMATION_TOKEN | blank | Optional restricted integration credential |

Native runs use environment variables. Compose can read a private .env based on [.env.example](.env.example). Never commit it. Review [billing, security, backups and networking](DEPLOYMENT-GUIDE.md) before enabling providers. Docker Compose starts with `docker compose up -d --build --wait`. See the [Docker recovery results](TEST-REPORT.md) and use Docker Engine 28 or newer for loopback port publishing.

## Local API

| Route | Function |
| --- | --- |
| GET /healthz and /readyz | Process version and database schema availability |
| GET /api/state | Opportunities, source attempts, usage, alert status and busy flag |
| POST /api/sync | Start a scan or return started=false when busy |
| POST /api/edit | JSON id, field and value for saved, fit, registration or personal |
| POST /api/exa/pause and /api/exa/resume | Persist pause preference without granting credentials or limits |

Use the X-Radar header with value 1 for local writes. No public login is provided. See the [optional n8n workflow](integrations/n8n.json) and [security policy](SECURITY.md).

## Development and distribution

Run `python -m unittest -v` offline. For the optional Chromium suite, install Node.js, playwright-core and Chromium. Set CHROME_PATH to an installed browser executable or install the matching Playwright browser. Run `python -m tests.smoke`. CAPTURE=1 refreshes the three screenshots in docs/images using a disposable database. Run `python release.py` for a public-source ZIP and checksum from an explicit manifest. This does not publish anything.

See [contributing](CONTRIBUTING.md), [roadmap](ROADMAP.md), [changelog](CHANGELOG.md) and [MIT license](LICENSE). External listings, trademarks and provider data remain subject to their own terms. No sponsorship is claimed.
