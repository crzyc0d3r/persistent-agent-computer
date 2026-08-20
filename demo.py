"""End-to-end walkthrough of the machine-per-person architecture.

Run:  python demo.py
"""

from __future__ import annotations

import shutil
import time

from actions import ActionLayer, Human, Plugin
from bots import Bot
from computer import (
    AgentComputer,
    CookieOnlySession,
    RecycledSandbox,
    SnapshotSandbox,
)

STATE_DIR = "demo_state"


def banner(title: str) -> None:
    print(f"\n=== {title} " + "=" * max(0, 60 - len(title)))


def main() -> None:
    shutil.rmtree(STATE_DIR, ignore_errors=True)
    human = Human("marc")
    computer = AgentComputer(owner="marc", state_dir=STATE_DIR)

    banner("1. One computer, several named bots")
    research = Bot(
        "Scout", "research", "collects and distills sources", computer,
        skills=["web-search"], routines=["daily digest"],
    )
    coder = Bot(
        "Wrench", "coding", "implements and tests changes", computer,
        skills=["git", "pytest"],
    )
    print(f"{research.name} and {coder.name} share machine of {computer.owner} "
          f"({computer.spec.vcpus} vCPU / {computer.spec.ram_gb} GB / no GPU)")

    banner("2. Shared workspace, cookies, and credentials")
    research.post("saving notes")
    computer.write_file("/workspace/notes.md", "candidate libraries: a, b")
    handle = human.provide_secret(computer, "git-cli", "hunter2-not-really")
    print(f"{research.name} wrote /workspace/notes.md")
    print(f"{coder.name} reads it: {computer.read_file('/workspace/notes.md')!r}")
    print(f"git credential visible to every bot as masked handle: {handle}")

    banner("3. Action layer: plugin preferred, browser fallback, takeover")
    layer = ActionLayer(computer)
    layer.register_plugin(Plugin("issue-tracker", lambda r: f"created ticket: {r}"))
    print(layer.act("issue-tracker", "flaky test in CI").detail)
    r = layer.act("legacy-portal", "download invoice", needs_login=True)
    print(f"first try on legacy-portal: ok={r.ok} via={r.via} ({r.detail})")
    r = layer.act("legacy-portal", "download invoice", needs_login=True, human=human)
    print(f"with takeover: ok={r.ok} via={r.via} ({r.detail})")
    r = layer.act("legacy-portal", "download receipt", needs_login=True)
    print(f"next visit reuses shared cookie: ok={r.ok} via={r.via}")

    banner("4. Per-bot memory; duplication copies settings, not memory")
    research.memory.remember_preference("summaries as bullet points")
    research.memory.remember_fact("weekly report due Fridays")
    clone = research.duplicate("Scout-2")
    print(f"{research.name} recalls: {research.memory.recall()!r}")
    print(f"{clone.name} skills copied: {clone.skills}, "
          f"memory empty: {clone.memory.recall()!r}")

    banner("5. Durability across a platform update")
    computer.shutdown()
    same_machine = AgentComputer(owner="marc", state_dir=STATE_DIR)
    print(f"boot #{same_machine.boot_count}: files={same_machine.list_files()}, "
          f"cookie kept={same_machine.has_cookie('legacy-portal')}, "
          f"cred kept={same_machine.credential_handle('git-cli') is not None}")

    banner("6. What per-task state models lose")
    snap = SnapshotSandbox()
    snap.live["uncommitted.py"] = "wip"
    snap.restart()
    print(f"snapshot-restore: uncommitted work after restart -> {snap.live}")
    rec = RecycledSandbox(ttl_s=0.01)
    rec.live["scratch.txt"] = "wip"
    time.sleep(0.02)
    rec.touch()
    print(f"recycled sandbox: state after sleep -> {rec.live}")
    cookies = CookieOnlySession()
    cookies.cookies["site"] = "session"
    cookies.restart()
    print(f"cookie-only: cookies survive ({cookies.cookies}) but no filesystem exists")

    shutil.rmtree(STATE_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
