# Security policy

## Supported version

Security fixes are applied to the latest version on the default branch.

## Reporting a vulnerability

Please report suspected vulnerabilities privately through the repository's
GitHub **Private vulnerability reporting** or **Security advisory** feature.
Do not publish credentials, personal data, exploit details, or an unpatched
vulnerability in a public issue.

Include the affected version, reproduction steps, expected impact, and any
suggested mitigation. Reports will be acknowledged and assessed before public
disclosure is coordinated.

## Secrets and local data

PazarIQ does not require API keys. Optional SMTP passwords are stored by the
operating system keyring and must never be committed. Local databases, cached
price lists, logs, generated reports, environment files, and application builds
are excluded from version control.
