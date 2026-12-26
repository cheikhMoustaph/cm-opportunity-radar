# Security audit · 0.1.0

Scope covers the existing collectors, parsing, database, local HTTP server, interface, optional integrations, release files and deployment examples. This is a code review and targeted regression exercise. No third-party penetration testing or certification was performed.

## Findings and treatment

| Risk | Finding | Treatment and residual risk |
| --- | --- | --- |
| High | Host validation accepted arbitrary suffixes. Local HTTP has no login. | Exact loopback authority format, same-origin write guard, required custom header, timeouts and restricted automation route. Keep the listener private. Host headers can be forged outside a browser. |
| High | Exa requests could create account charges. | Off by default, server-only key, explicit limits, SQLite reservations before every attempt, cache, pause and no redirect following. External price changes and concurrent account users remain outside local control. |
| High | External HTML, instructions and links can mislead operators. | Fixed destinations, HTTPS, bounded fetches, no returned URL crawling, plain text parsing, output escaping, CSP and no model/tool interpreter. Common injection phrases are filtered as defense in depth. Syntactic URL checks do not resolve DNS or guarantee safe clicked pages. |
| Medium | RSS publication had the same verification weight as a primary listing. | RSS, community and Exa claims remain unverified. A matching editorial listing or repository can independently verify the same canonical link. Recheck provider terms before applying. |
| Medium | Personal dates could extend an expired listing. | Earlier upcoming reminders only. Published expiry and closure cues override scoring. Calendar-day precision and inferred regions remain imperfect. |
| Medium | Tracking URLs split records and registration mixed eligibility with application state. | Normalize GitHub paths and campaign parameters. Independent registration migration. Ambiguous existing key collisions retain both annotations. Different programs on the same URL can still merge. |
| Medium | Request logs and release copies could reveal secrets. | No request-path logging, response errors omit raw exceptions, automation uses a separate credential, local data is excluded from release. SQLite and backups are plaintext. |
| Medium | Failed scans could stop scheduling. | Scheduler catches exceptions and retries next interval. Prior evidence survives source failures. A slow stream can still occupy a worker. |
| Low | Unbounded growth and full-state responses. | Acceptable for a small personal store. Add retention policies, pagination at the API level and circuit breakers before multi-user deployment. |

## Source permissions and dependency review

- [GitHub API terms](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#h-api-terms) restrict abusive access. The collector makes a single bounded public search per scan without token rotation. A reported MIT license describes a repository, not every linked artifact. No code is cloned.
- [Algolia HN API](https://hn.algolia.com/api) exposes public story search. Seven bounded queries run per scan. No general right to republish posts was established. The API documentation was not fully readable during review. Keep use local and review limits before wider deployment.
- [GitHub Blog RSS](https://blog.github.com/feed/) and [Hugging Face RSS](https://huggingface.co/blog/feed.xml) were reachable. [Hugging Face terms](https://huggingface.co/terms-of-service) reserve proprietary rights. Treat feeds as reading and discovery inputs. The release includes no feed dump or collected database. A public feed does not grant a blanket redistribution license.
- The editorial directory contains short descriptions and provider links. Value ceilings were checked against [Google Cloud](https://cloud.google.com/startup) and [Microsoft for Startups](https://www.microsoft.com/en-us/startups). Review the dated directory periodically. Provider names and trademarks remain their owners' property.
- Exa uses the documented [Search endpoint](https://exa.ai/docs/reference/search) with fixed query text. No account or grant was activated. Recheck service terms and third-party content rights before live use. Telegram is opt-in and sends selected listing data outside the host.
- No third-party Python packages or dashboard libraries are required. CPython uses the [PSF license](https://docs.python.org/3/license.html) with component notices. [SQLite](https://sqlite.org/copyright.html) is public domain. The optional test runner uses [Playwright](https://github.com/microsoft/playwright/blob/main/LICENSE) under Apache-2.0 and a separately installed browser. Neither is bundled. The Docker base image and CI tools are referenced, not redistributed in the source archive. Inventory and scan the built image before distributing binaries. The image manifest and GitHub Actions are pinned by digest and revision. Review upstream updates regularly.

## Residual release gates

Review private reporting settings for each release. Restrict home-server access and repeat the [recovery checks](TEST-REPORT.md) after deployment changes. No claim of legal clearance, production hardening or complete data-source licensing is made.
