# Architecture

## Session lifecycle

```
dispatch ─▶ verify ─▶ provision ─▶ probe ─▶ publish descriptor ─▶ hold ─▶ expire
              │            │          │                              │
              │            │          └─ handshake must answer       └─ terminate
              │            └─ proxy on 127.0.0.1:8080 + tunnel
              └─ lint and unit tests (same image as CI)
```

Every stage fails closed. `provision` tears down both processes if the tunnel
never becomes ready; `probe` fails the run if the published hostname does not
answer a handshake; `hold` terminates the processes and lets the job end, which
is also the only way the exit disappears.

## Why the descriptor is an artifact

The caller needs the hostname, and the job needs a handoff channel that
disappears with the job. Artifacts give both, plus retention as a safety net, and
they are invisible to anything that does not already have repository access.

Descriptors are credential-free on purpose: a caller may cache, log, or forward
them. The UUID and path stay in secrets.

## Pool model

Sessions are interchangeable, so the pool is two slots:

| Slot | Meaning |
| --- | --- |
| serving | the exit the caller currently uses |
| standby | a freshly started exit, ready to replace the serving one |

The serving slot is only promoted away from when a replacement already answers.
Renewal is therefore overlap-and-swap, never stop-then-start.

Both the renewal workflow and the downstream relay can drive the swap; both use
the same artifact contract, and both are idempotent as long as the live pool stays
at two.

## Failure modes

| Symptom | Cause | Handling |
| --- | --- | --- |
| no descriptor, run failed | bad secret, tunnel rate limit | retry; run log names the stage |
| descriptor expires | session hit its budget | next dispatch; caller swaps |
| hostname answers 502 | tunnel up, proxy dead | probe catches it before publish |
| pool grows past two | overlapping renewals | reconciliation cancels the oldest |
