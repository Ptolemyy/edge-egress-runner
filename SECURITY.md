# Security policy

## Credentials

Two repository secrets drive a session:

| Secret | Exposure |
| --- | --- |
| `VLESS_UUID` | client identity |
| `WS_PATH` | WebSocket path |

Neither is written to the endpoint artifact, the run name, or the job summary, so
a descriptor may be forwarded or logged freely. Both are validated at start, so a
malformed value fails the job instead of producing an unreachable exit.

Rotate both together. An endpoint that is already serving keeps working until its
lifetime expires; new sessions pick up the new pair.

## Runner model

- The proxy binds `127.0.0.1` only and is reachable solely through the tunnel.
- Binaries are pinned to upstream release URLs and verified against a SHA-256
  digest in `edge_runner/assets.py` before execution.
- Private, loopback, link-local, and unique-local ranges are blackholed so
  session traffic cannot loop back into the runner network.
- The session has no access to repository credentials at runtime; `GITHUB_TOKEN`
  is only used by the renewal workflow to dispatch and cancel runs.

## Hosted-runner caveats

Actions runners are shared infrastructure and this project uses them outside
their primary purpose. Ephemeral tunnel hostnames are rate limited and have no
availability guarantee. Expect occasional failed starts; a caller should retry
rather than depend on a single dispatch.

## Reporting

Open an issue with the failing run id and the relevant step name. Do not paste
secret values; redact the UUID and path if you include a client configuration.
