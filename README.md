# Edge Egress Runner

[![CI](https://github.com/Ptolemyy/edge-egress-runner/actions/workflows/ci.yml/badge.svg)](https://github.com/Ptolemyy/edge-egress-runner/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.11%2B-3776ab)

Short-lived, authenticated egress endpoints provisioned entirely from CI.

Edge Egress Runner turns a disposable GitHub Actions job into a reachable network
exit: the job starts a loopback proxy, exposes it through an ephemeral tunnel,
publishes a small endpoint descriptor as a workflow artifact, and then idles until
its lifetime budget is spent. Downstream relays read the descriptor and point
their own traffic at the tunnel — no server, no DNS record, no long-lived secret
exposed to the public internet.

The design goal is **boring operation**: sessions are self-limiting, mutually
independent, and horizontally replaceable. A caller that loses a session just
asks for another one.

## Why

- Managed egress boxes cost money and drift. CI runners are already patched,
  already isolated, and already on the public internet.
- A tunnel that only exists for a few hours is not worth fingerprinting.
- The exit address is disposable by construction, so renewal is the default and
  recovery is a state-machine problem rather than an incident.

## How it works

```
caller ──workflow_dispatch──▶ runner job
                              ├─ fetch pinned binaries (sha256 verified)
                              ├─ start proxy on 127.0.0.1:8080
                              ├─ open ephemeral tunnel
                              ├─ publish endpoint descriptor artifact
                              └─ hold until the lifetime budget expires
```

Each dispatch produces exactly one descriptor and one exit. Descriptors are
published before the hold step so a caller can attach while the session is still
fresh, and they contain no credentials: the UUID and WebSocket path stay in
repository secrets and are shared out of band with the caller.

Nothing is queued or reused. Two dispatch calls produce two independent exits,
which is what makes warm-standby renewal possible.

## Sessions

| Property | Value |
| --- | --- |
| Minimum lifetime | 30 minutes |
| Maximum lifetime | 350 minutes |
| Default lifetime | 330 minutes |
| Hard job ceiling | lifetime + 15 minutes |
| Artifact retention | 1 day |

`350` is not arbitrary: the platform cancels jobs at six hours, so a session must
finish comfortably inside that window. Callers normally request `330` and start a
successor 20–30 minutes before the predecessor is due, then swap traffic over.

### Renewal

`.github/workflows/renew.yml` runs every 20 minutes and reconciles the live pool
without any external controller:

1. no session alive → dispatch one;
2. one session alive and within 50 minutes of the ceiling → dispatch a standby;
3. more than two sessions alive → cancel the oldest.

`tools/reconcile.py` holds the decision table and is unit-tested; the workflow
only applies the plan it prints. Because the schedule survives a caller outage,
renewal keeps working even when the consumer is offline.

> Note: GitHub disables `schedule` triggers on a public repository after 60 days
> without commits. A caller that polls the pool is unaffected; if you rely on the
> scheduled path alone, keep a commit or a manual dispatch in that window.

## Usage

### Dispatch

```bash
gh workflow run session.yml \
  -f duration_minutes=330 \
  -f request_id=edge-$(date +%s)
```

### Attach

```bash
run_id=$(gh run list --workflow session.yml --limit 1 --json databaseId --jq '.[0].databaseId')
gh run download "$run_id" --name "endpoint-$run_id" --dir ./endpoint
jq -r .server ./endpoint/session.json
```

### Client configuration

Point a VLESS/WebSocket client at `https://<server>` on port 443 with the UUID and
path from the repository secrets. TLS is terminated by the tunnel; the proxy
itself only ever listens on loopback.

### Stop

```bash
gh run cancel "$run_id"
```

## Configuration

| Name | Kind | Purpose |
| --- | --- | --- |
| `VLESS_UUID` | secret | Client identity accepted by the proxy |
| `WS_PATH` | secret | WebSocket path the proxy answers on |

`WS_PATH` must be at least 24 characters of `[A-Za-z0-9_-]` with a leading `/`.
Both values are validated on every start, so a malformed secret fails fast
instead of producing an endpoint nobody can reach.

Rotate both together; the old endpoint keeps working until it expires on its own.

## Local development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt

export VLESS_UUID=$(python -c 'import uuid;print(uuid.uuid4())')
export WS_PATH="/$(python -c 'import secrets;print(secrets.token_hex(24))')"
export DURATION_MINUTES=30

python -m edge_runner prepare   # starts the listener and the tunnel
python -m edge_runner hold
```

```bash
ruff check .
pytest -q
```

## Layout

```
edge_runner/
  settings.py    environment validation
  assets.py      pinned binary download + checksum
  xray.py        proxy configuration rendering
  tunnel.py      tunnel log scraping, descriptor metadata
  cli.py         prepare / hold / probe entrypoints
  reconcile.py   renewal planning (pure, unit-tested)
tools/
  reconcile.py   CLI wrapper used by the renewal workflow
tests/
```

## Operations notes

- Sessions ending is normal, not an outage. Treat a missing descriptor the same
  way you would treat a DNS record that has not been created yet.
- Artifacts are the handoff channel; if `endpoint-<run_id>` is missing the
  session never came up and the run log will say why.
- Ephemeral tunnel hostnames are rate limited. A tight renewal loop that
  dispatches far more sessions than it retires will start to see tunnel failures,
  so keep the live pool at one or two.
- The runner blocks private ranges inside the job, which keeps session traffic
  from looping back into the runner network.

## Security

See [SECURITY.md](SECURITY.md). Credentials live in secrets only and never appear
in the descriptor artifact, the run name, or the job summary.

## License

MIT
