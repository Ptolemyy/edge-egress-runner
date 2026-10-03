# Temporary authenticated VLESS session

A manually dispatched GitHub Actions workflow running Xray with VLESS over WebSocket behind a Cloudflare Quick Tunnel. It stops after the selected duration and has no schedules or automatic restarts.

**Platform limitations:** GitHub-hosted Actions is intended for software development workflows. Using it as a personal browsing proxy is outside that purpose and can result in restrictions or suspension. Cloudflare Quick Tunnels are intended for testing/development and have no production availability guarantee. This is not a stable or supported VPN hosting solution.

The workflow uses standard public-repository runners. Credentials must be stored in the `VLESS_UUID` and `WS_PATH` repository secrets. Never commit credentials, client configurations, subscriptions, or browsing data. The uploaded artifact contains only the temporary hostname and expiry, without authentication credentials.

The client needs VLESS, WebSocket transport, TLS with certificate verification, the generated hostname on port 443, and the matching UUID and WebSocket path. Each new run gets a different hostname. Cancelling the workflow stops the endpoint. Only one session runs at a time.

Downloads are pinned to upstream release URLs and SHA-256 digests. The server binds to localhost, requires authentication, and blocks private destination IP ranges. The repository does not include any user's local routing rules.
