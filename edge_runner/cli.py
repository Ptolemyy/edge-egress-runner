"""Command line entrypoints used by the workflow.

Subcommands are intentionally separate so the workflow can publish the endpoint
descriptor between them; `prepare` returns as soon as the exit works, and `hold`
does the waiting.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import suppress
from pathlib import Path

from . import assets, tunnel, xray
from . import settings as settings_module

STATE = Path(".session")
ENDPOINT_DIR = Path("endpoint")
PROCESSES = STATE / "processes.json"
DESCRIPTOR = ENDPOINT_DIR / "session.json"
TUNNEL_LOG = STATE / "tunnel.log"
XRAY_LOG = STATE / "xray.log"
HOLD_TICK_SECONDS = 15
PROBE_ATTEMPTS = 10
PROBE_PAUSE_SECONDS = 6


def _log(message: str) -> None:
    print(message, flush=True)


def _summary(line: str) -> None:
    """Append a row to the job summary when running under Actions."""

    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")


def _spawn(binary: Path, arguments: list[str], log: Path) -> subprocess.Popen:
    handle = log.open("wb")
    return subprocess.Popen(
        [str(binary.resolve()), *arguments],
        stdout=handle,
        stderr=handle,
        start_new_session=True,
    )


def _require_alive(*processes: subprocess.Popen) -> None:
    for process in processes:
        if process.poll() is not None:
            raise tunnel.TunnelError("a supervised process exited during startup")


def _terminate(*processes: subprocess.Popen) -> None:
    for process in processes:
        with suppress(ProcessLookupError):
            process.send_signal(signal.SIGTERM)


def check() -> None:
    """Validate the environment without touching the network."""

    config = settings_module.load()
    _log(f"identity ok, path ok, lifetime {config.duration_minutes} minutes")
    _summary(f"- input validated: {config.duration_minutes} minute budget")


def prepare() -> None:
    """Start the proxy and tunnel, then publish a descriptor."""

    config = settings_module.load()
    STATE.mkdir(mode=0o700, exist_ok=True)
    _log(f"provisioning pinned binaries for a {config.duration_minutes} minute session")
    binaries = assets.provision(STATE)

    xray.write(xray.build(config.identity, config.ws_path), STATE / "xray.json")
    _log(f"starting listener on {xray.LISTEN_HOST}:{xray.LISTEN_PORT}{config.ws_path}")
    proxy = _spawn(binaries["xray"], ["run", "-c", str((STATE / "xray.json").resolve())], XRAY_LOG)

    _log("opening ephemeral tunnel")
    tunnel_process = _spawn(
        binaries["cloudflared"],
        ["tunnel", "--no-autoupdate", "--url", f"http://{xray.LISTEN_HOST}:{xray.LISTEN_PORT}", "--protocol", "http2"],
        TUNNEL_LOG,
    )

    try:
        hostname = tunnel.wait_for_hostname(TUNNEL_LOG, lambda: _require_alive(proxy, tunnel_process))
    except Exception:
        _terminate(proxy, tunnel_process)
        raise

    document = tunnel.descriptor(hostname, config.duration_minutes, int(time.time()), os.environ.get("GITHUB_RUN_ID"))
    tunnel.publish(document, DESCRIPTOR)
    PROCESSES.write_text(json.dumps({"pids": [proxy.pid, tunnel_process.pid], "expires_at": document["expires_at"]}))
    _log(f"endpoint ready: {hostname}")
    _summary(f"- endpoint: `{hostname}` — expires at <t:{document['expires_at']}:t>")


def probe() -> None:
    """Confirm the published endpoint is reachable from outside the loopback."""

    document = json.loads(DESCRIPTOR.read_text())
    url = f"https://{document['server']}"
    request = urllib.request.Request(
        url + os.environ["WS_PATH"],
        headers={"Upgrade": "websocket", "Connection": "Upgrade"},
    )
    for attempt in range(1, PROBE_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=15) as response:  # noqa: S310 - fixed https
                _log(f"probe {attempt}: reachable ({response.status})")
                return
        except urllib.error.HTTPError as error:
            # 400/426 is the expected answer for a bare WebSocket handshake.
            if error.code in (400, 426):
                _log(f"probe {attempt}: reachable ({error.code})")
                return
            reason = f"HTTP {error.code}"
        except OSError as error:
            reason = str(error)
        _log(f"probe {attempt}: {reason}")
        time.sleep(PROBE_PAUSE_SECONDS)
    raise tunnel.TunnelError("endpoint never answered a handshake")


def hold() -> None:
    """Keep the session open until its budget runs out."""

    state = json.loads(PROCESSES.read_text())
    pids = state["pids"]
    remaining = state["expires_at"] - time.time()
    _log(f"holding for {max(0, int(remaining))} seconds")
    _summary(f"- lifetime budget: {max(0, int(remaining)) // 60} minutes")
    try:
        while time.time() < state["expires_at"]:
            for pid in pids:
                try:
                    os.kill(pid, 0)
                except ProcessLookupError as error:
                    raise tunnel.TunnelError("a supervised process terminated unexpectedly") from error
                stat = Path(f"/proc/{pid}/stat")
                if stat.exists() and stat.read_text().split()[2] == "Z":
                    raise tunnel.TunnelError("a supervised process exit was not reaped")
            time.sleep(min(HOLD_TICK_SECONDS, max(0.0, state["expires_at"] - time.time())))
    finally:
        for pid in pids:
            with suppress(ProcessLookupError):
                os.kill(pid, signal.SIGTERM)
    _log("session finished; the endpoint is offline")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="edge_runner", description=__doc__)
    parser.add_argument("command", choices=("check", "prepare", "probe", "hold"))
    arguments = parser.parse_args(argv)
    try:
        {"check": check, "prepare": prepare, "probe": probe, "hold": hold}[arguments.command]()
    except (settings_module.ConfigError, assets.AssetError, tunnel.TunnelError) as error:
        print(f"error: {error}", file=sys.stderr, flush=True)
        return 1
    return 0
