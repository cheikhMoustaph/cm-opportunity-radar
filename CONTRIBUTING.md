# Contributing

Contributions are welcome under the [MIT license](LICENSE). Please confirm you have permission to contribute your changes.

Use Python 3.11 or later. Fork the public repository once available, branch from its default branch and keep changes scoped. Run `python -m unittest -v`, `node --check radar/web/app.js` and the browser test described in README. Include reproducible steps, deployment impact and screenshots for interface changes. Use synthetic fixtures without account data.

For a new collector provide the official API or feed, terms, limits, error behavior and an offline test. Use fixed endpoints with bounded responses. Never follow result links automatically. Treat external text as data. Leave unconfirmed opportunities unverified. Include examples of false positives and accented text for parsing changes. Paid services must default off. Document license and security impact for new dependencies.

Maintainers review tests, compatibility, data rights and migration safety. Report vulnerabilities through [SECURITY.md](SECURITY.md).
