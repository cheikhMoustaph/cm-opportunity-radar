# Security policy

Version 0.1.0 targets one trusted user. No public service, supported production branch or response-time commitment exists.

Use **Security → Report a vulnerability** in the official cm-opportunity-radar repository when available. If this option is missing, contact the maintainer privately through an established channel or request a private contact method without disclosing details. Do not file public issues containing sensitive details.

Include the version, operating system, affected component, impact and minimal reproduction using synthetic data. Never send tokens, raw databases or unredacted logs. Maintainers should reproduce privately, assess affected versions, prepare regression tests and coordinate disclosure with the reporter.

If a credential is exposed, disable collection, revoke it at the issuer, rotate locally, review delivery and billing logs, and check repository history and backups. Deleting a working file alone cannot revoke a credential. See the [audit](SECURITY-AUDIT.md) and [deployment guide](DEPLOYMENT-GUIDE.md).
