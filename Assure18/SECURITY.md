# Security policy

Assure18 holds sensitive audit evidence, so security reports are taken seriously.

## Reporting a vulnerability

Please report it privately using GitHub's **Report a vulnerability** button on the **Security** tab of this repository. Don't open a public issue, and don't include real evidence or data from your organisation.

Include what you found, the steps to reproduce it, the version, and how it's deployed (hosted, Docker, systemd, cPanel or Windows), if relevant.

You'll get an acknowledgement within 5 business days. Fixes are released as soon as practical, and you'll be credited in the release notes unless you'd rather not be.

## Supported versions

Only the latest release gets security fixes. Self-hosted organisations should update when a new version is published.

## Scope

In scope: the code in this repository and the packages built from it. The live site at assure18.com runs the same code; please don't test against it in ways that could affect other people's workspaces, such as load testing or automated scanning. Use your own copy instead.

The security design and its known limits are in [docs/security.md](docs/security.md).
