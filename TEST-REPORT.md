# Release validation · v0.1.0

## Docker restart and fresh-volume recovery — passed

The corrected validation ran December 26, 2026 from 05:51:11 to 05:52:52 UTC on Debian 13 with Docker Engine 26.1.5+dfsg1 and Compose 2.26.1-4. All 33 offline tests passed on Debian and Windows before the Docker run.

1. Built the pinned Python image and confirmed readiness and health. The test checked that Exa, automatic scans and Telegram were disabled.
2. Saved a bookmark through the HTTP API, restarted the container and verified persistence.
3. Exported SQLite through a temporary binary stream, removed the original volume and created a fresh volume. This fixed the ownership failure from the first run.
4. Restored the snapshot, passed SQLite integrity checks, started the container and verified the bookmark again. The test removed its container and volume and exited successfully.

The Debian run used a Linux-only override with host networking, a direct loopback bind and no Docker port publishing because of the [pre-28 networking caveat](https://docs.docker.com/engine/network/port-publishing/). The hosted workflow tests the packaged Compose configuration separately.

| Evidence | SHA-256 |
| --- | --- |
| Validated archive before documentation updates | `f7dfff3f1d5b3fa1b0c270ed74bce00cfec4f0c6b0cf33c4dca310209ebec53b` |
| Complete server validation log | `137140a96e92543bbe167b32ca3e1439da980cb305df7d6162a5cd8de84ec331` |

See [hosted release checks](https://github.com/cheikhMoustaph/cm-opportunity-radar/actions/workflows/ci.yml) for commit-specific results. Live Exa, Telegram delivery and n8n execution remain outside this validation.

## Earlier validation record · December 26, 2026

Windows host, Python 3.12, local SQLite and Chromium. Tests used no paid service or Telegram destination.

## Executed

| Check | Outcome and boundary |
| --- | --- |
| Phase 1 baseline | Original 11 unittest cases passed. Original Chromium smoke passed. Running service and SQLite both returned 39 items. Recalculated 19 verified and 20 unverified across 11 configured jobs. |
| Candidate Python suite | 30 tests passed with python -m unittest. Temporary SQLite files, real local HTTP requests, deterministic dates and mocked remote responses. |
| Browser | python -m tests.smoke passed against a temporary native server and fresh SQLite database. Tested search, status filtering, saved-state persistence, eligibility, registration, reminder, navigation, disabled provider, persistent dark mode, mobile width and escaped markup. The injected-markup case substitutes a local test response. |
| Migration and storage | Created a private pre-upgrade backup. SQLite integrity_check returned ok. Matched all 39 prior IDs with retained bookmarks and personal dates after migration. Separate fixture covers applied-state conversion. |
| Public-source startup scan | Directory plus ten network jobs completed without reported errors. GitHub Blog returned no matches. Database held 39 records after completion, 18 source verified and 21 unverified. Counts vary over time. |
| Service checks | Real /healthz reported 0.1.0 and /readyz reported ready. Exa usage showed zero requests and Telegram was disabled. |
| Packaging | JavaScript syntax checked. Dockerfile JSON forms, Compose YAML and CI YAML parsed. n8n JSON and node references checked. The private build checks the manifest, file signatures, basic credential patterns and ZIP integrity. |

## Simulations

The Exa suite uses mocked success, reflected key, malformed response, HTTP 429 and timeout outcomes. It checks untrusted metadata, normalized duplicates, zero limits, retry cost, reservation concurrency, cache reuse, usage reporting and recovery. Telegram delivery and retry use a fake transport. The scheduler recovery test simulates a failing scan and a second interval. Local integration tests enforce origin, body length, Host and automation boundaries.

## Not executed during the earlier run

No live Exa request, Telegram message, n8n import, Docker build/start, Linux service installation, home-server run, hosted GitHub Actions run or public release. No full six-hour wait, load benchmark, formal accessibility certification, live billing validation or human-reviewed multilingual accuracy benchmark. Browser screenshots show the offline starter directory, not the private operational SQLite file.

Use the [README](README.md) commands to reproduce. Recheck status before publishing. Never include the operator's database or secrets with a bug report.
