"""Persistent, account-scoped agent computers.

The core idea being modeled: instead of provisioning a fresh sandbox per
*task* (and throwing it away, snapshotting it, or letting it sleep), the
platform gives each *user account* one always-on cloud computer. Every bot
the user creates runs on that same machine, so files, browser cookies, and
CLI credentials are shared by construction.

Persistence is simulated with a JSON file per computer: `shutdown()` +
re-`attach()` models a platform update or recovery event, after which the
workspace, cookies, and credentials must still be there.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class MachineSpec:
    """Rough hardware profile of the simulated computer (no GPU)."""

    os: str = "debian-13"
    vcpus: int = 8
    ram_gb: int = 16
    disk_gb: int = 100


class AgentComputer:
    """One durable machine per user account, shared by all of their bots.

    State lives in three shared stores plus a durable ``/workspace``:

    - ``workspace``   : path -> file contents (survives restarts)
    - ``cookies``     : site -> session cookie (browser state, shared)
    - ``credentials`` : tool -> secret handle (CLI sign-ins, shared)

    Secrets are stored as masked handles, never raw values, mirroring the
    "masked secret request" pattern: the human supplies the secret through
    a side channel and the agent only ever sees an opaque reference.
    """

    def __init__(self, owner: str, state_dir: str | Path = "state") -> None:
        self.owner = owner
        self.spec = MachineSpec()
        self._path = Path(state_dir) / f"{owner}.computer.json"
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._state: dict[str, Any] = {
            "workspace": {},
            "cookies": {},
            "credentials": {},
            "boot_count": 0,
        }
        self.attach()

    # -- lifecycle ---------------------------------------------------------

    def attach(self) -> None:
        """Boot (or re-attach after an update/recovery); state is durable."""
        if self._path.exists():
            self._state = json.loads(self._path.read_text())
        self._state["boot_count"] += 1
        self._flush()

    def shutdown(self) -> None:
        """Simulate a platform update or recovery event."""
        self._flush()

    def _flush(self) -> None:
        self._path.write_text(json.dumps(self._state, indent=2))

    @property
    def boot_count(self) -> int:
        return self._state["boot_count"]

    # -- durable /workspace --------------------------------------------------

    def write_file(self, path: str, contents: str) -> None:
        if not path.startswith("/workspace/"):
            raise ValueError("only /workspace is durable; refusing " + path)
        self._state["workspace"][path] = contents
        self._flush()

    def read_file(self, path: str) -> str:
        return self._state["workspace"][path]

    def list_files(self) -> list[str]:
        return sorted(self._state["workspace"])

    # -- shared browser + CLI state ------------------------------------------

    def set_cookie(self, site: str, session: str) -> None:
        self._state["cookies"][site] = session
        self._flush()

    def has_cookie(self, site: str) -> bool:
        return site in self._state["cookies"]

    def store_credential(self, tool: str, secret: str) -> str:
        """Store a secret and return a masked handle (raw value discarded)."""
        handle = f"secret://{tool}/{abs(hash(secret)) % 10**8:08d}"
        self._state["credentials"][tool] = handle
        self._flush()
        return handle

    def credential_handle(self, tool: str) -> str | None:
        return self._state["credentials"].get(tool)


# -- contrasting per-task state models (what machine-per-person replaces) ----


class SnapshotSandbox:
    """Restores a machine image each session: uncommitted work is lost."""

    def __init__(self) -> None:
        self._snapshot: dict[str, str] = {}
        self.live: dict[str, str] = {}

    def commit_snapshot(self) -> None:
        self._snapshot = dict(self.live)

    def restart(self) -> None:
        self.live = dict(self._snapshot)


class RecycledSandbox:
    """Sleeps and may be recycled between tasks: state is best-effort."""

    def __init__(self, ttl_s: float = 0.05) -> None:
        self.ttl_s = ttl_s
        self.live: dict[str, str] = {}
        self._last_used = time.monotonic()

    def touch(self) -> None:
        if time.monotonic() - self._last_used > self.ttl_s:
            self.live = {}  # recycled while asleep
        self._last_used = time.monotonic()


class CookieOnlySession:
    """Keeps browser cookies only; no filesystem survives at all."""

    def __init__(self) -> None:
        self.cookies: dict[str, str] = {}

    def restart(self) -> None:
        pass  # cookies survive; there is no filesystem to lose
