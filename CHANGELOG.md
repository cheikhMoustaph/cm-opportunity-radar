# Changelog

## 0.1.0

- Retained the Python collectors, local SQLite data, scheduled scans and Telegram digests.
- Added optional Exa search, persistent cache, reservation limits, failure handling and usage controls.
- Restricted verification to reviewed listings and matching repository evidence. Publisher articles now remain leads.
- Improved international dates, audience and geographic hints, URL normalization, expiry and score explanations.
- Separated registration from eligibility. Existing Applied records migrate to registration.
- Added dark mode, value ceilings, deadline filters, health endpoints, service examples, n8n workflow, security tests and CI configuration.

Back up the database before startup. See [deployment](DEPLOYMENT-GUIDE.md) for rollback.
