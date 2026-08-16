# CloakBrowser Prowlarr Adapter

A small FastAPI service that exposes a limited FlareSolverr-compatible
`POST /v1` endpoint for Prowlarr and renders allowlisted indexer pages through
an existing CloakBrowser `cloakserve` instance over CDP.

## Supported API

- `GET /` — readiness message
- `GET /health` — verifies the CloakBrowser CDP endpoint
- `POST /v1` — supports the FlareSolverr `request.get` command

The response includes the final URL, HTTP status, headers, rendered HTML,
cookies, and browser user-agent.

## Requirements

- CloakBrowser 0.5.7 running `cloakserve`
- Playwright 1.62.0 compatibility
- Both containers connected to the same private Docker network
- No host or public exposure for CDP port 9222 or adapter port 8191

## Deployment

1. Copy this folder to `/opt/agent-stack/cloak-prowlarr-adapter`.
2. Merge `compose.snippet.yaml` into the main Compose file.
3. Add only the configured protected tracker domains to
   `CLOAK_ALLOWED_HOSTS`.
4. Validate and start:

```bash
cd /opt/agent-stack
docker compose config --quiet
docker compose build cloak-prowlarr-adapter
docker compose up -d cloak-prowlarr-adapter
```

5. In Prowlarr, create a FlareSolverr indexer proxy:

```text
Name: CloakBrowser
Host: http://cloak-prowlarr-adapter:8191/
Tags: cloak
Request Timeout: 120
```

6. Assign the `cloak` tag only to indexers that require browser rendering.

## Allowlist behavior

`CLOAK_ALLOWED_HOSTS` is comma-separated. An entry allows the exact hostname
and its subdomains. For example, `1337x.to` also permits `www.1337x.to`.

The default list includes `prowlarr.servarr.com` because Prowlarr uses its ping
URL to test a FlareSolverr proxy. Do not copy the complete Prowlarr definition
catalogue into the allowlist.

## Security boundaries

- Only `http` and `https` targets are accepted.
- URLs containing embedded credentials are rejected.
- Initial and redirected destinations must be allowlisted.
- Browser requests are serialized to one concurrent operation.
- Navigation timeout is clamped to 10–180 seconds.
- The service is intended for an internal Docker network only.
- An optional `X-Cloak-Api-Key` check exists for custom clients, but Prowlarr's
  FlareSolverr integration cannot supply that custom header.

Use only with indexers and content you are authorized to access.

## Validation

From a container on the same Docker network:

```bash
python smoke_test.py
```

Or set a different allowlisted target:

```bash
TARGET_URL=https://example-allowlisted-domain.test/ python smoke_test.py
```
