# Security policy

## Supported versions

The `main` branch is the supported version. The public deployment is rebuilt from
`main`.

## Reporting a vulnerability

Please do **not** open a public issue for a security problem.

Report it privately through GitHub's **Security → Report a vulnerability**
feature for this repository. Include:

- what you found and where;
- the steps to reproduce it;
- the possible impact;
- any suggested fix.

You will get an acknowledgement as soon as possible. Please allow time for a fix
before public disclosure.

## What is in scope

- API input validation and injection risks
- Cross-site scripting and content security policy
- Path traversal in downloads, snapshots or exports
- Exposure of secrets, credentials or private data
- Denial of service through expensive analysis requests
- Dependency vulnerabilities that affect the deployed service

## What is out of scope

- The public NASA/JPL and NASA API services
- The hosting provider's own infrastructure
- Reports that require a compromised browser or account
- Social engineering
- Missing features, unless they create a security problem

## Current security posture

- No accounts and no private user data. The platform is public and read-mostly.
- No credentials are stored in the repository. Only `.env.example` is tracked.
- Response headers include `Content-Security-Policy`, `X-Content-Type-Options`,
  `X-Frame-Options`, `Referrer-Policy` and `Permissions-Policy`.
- CORS origins are configured; the API does not use a wildcard origin.
- SQL is parameterised and request bodies are validated by Pydantic.
- File downloads are confined to the export directory.
- There is no per-client rate limiting. A reverse-proxy limit is recommended
  before high-traffic public use.

## If a secret is exposed

Removing the value from the latest commit is not enough. Revoke or rotate the
credential first, then remove it from the repository and review the provider's
logs. The history of this repository has been checked for common secret patterns;
no credential was found.
