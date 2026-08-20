"""Unit tests: python -m unittest test_sim -v"""

from __future__ import annotations

import shutil
import time
import unittest

from actions import ActionLayer, Human, Plugin
from bots import Bot
from computer import AgentComputer, RecycledSandbox, SnapshotSandbox

STATE = "test_state"


class PersistenceTests(unittest.TestCase):
    def setUp(self) -> None:
        shutil.rmtree(STATE, ignore_errors=True)

    tearDown = setUp

    def test_workspace_survives_restart(self) -> None:
        c = AgentComputer("u", STATE)
        c.write_file("/workspace/a.txt", "hello")
        c.set_cookie("site", "s1")
        c.store_credential("cli", "secret")
        c.shutdown()
        c2 = AgentComputer("u", STATE)
        self.assertEqual(c2.read_file("/workspace/a.txt"), "hello")
        self.assertTrue(c2.has_cookie("site"))
        self.assertIsNotNone(c2.credential_handle("cli"))
        self.assertEqual(c2.boot_count, 2)

    def test_only_workspace_is_durable(self) -> None:
        c = AgentComputer("u", STATE)
        with self.assertRaises(ValueError):
            c.write_file("/tmp/a.txt", "x")

    def test_secrets_are_masked(self) -> None:
        c = AgentComputer("u", STATE)
        handle = c.store_credential("cli", "raw-secret")
        self.assertNotIn("raw-secret", handle)
        self.assertNotIn("raw-secret", c._path.read_text())


class BotTests(unittest.TestCase):
    def setUp(self) -> None:
        shutil.rmtree(STATE, ignore_errors=True)
        self.computer = AgentComputer("u", STATE)

    def tearDown(self) -> None:
        shutil.rmtree(STATE, ignore_errors=True)

    def test_bots_share_one_computer(self) -> None:
        a = Bot("A", "job", "d", self.computer)
        b = Bot("B", "job", "d", self.computer)
        self.computer.write_file("/workspace/shared.txt", "x")
        self.assertIs(a.computer, b.computer)
        self.assertEqual(b.computer.read_file("/workspace/shared.txt"), "x")

    def test_duplicate_copies_settings_not_memory(self) -> None:
        a = Bot("A", "job", "d", self.computer, skills=["s1"], routines=["r1"])
        a.memory.remember_fact("f1")
        a.post("msg")
        clone = a.duplicate("A2")
        self.assertEqual(clone.skills, ["s1"])
        self.assertEqual(clone.routines, ["r1"])
        self.assertEqual(clone.memory.facts, [])
        self.assertEqual(clone.thread, [])
        self.assertIs(clone.computer, a.computer)

    def test_memory_is_distilled_not_replayed(self) -> None:
        a = Bot("A", "job", "d", self.computer)
        a.memory.remember_fact("f")
        a.memory.summarize_session("s1")
        a.memory.summarize_session("s2")
        self.assertIn("s2", a.memory.recall())
        self.assertNotIn("s1", a.memory.recall())  # only latest summary


class ActionLayerTests(unittest.TestCase):
    def setUp(self) -> None:
        shutil.rmtree(STATE, ignore_errors=True)
        self.computer = AgentComputer("u", STATE)
        self.layer = ActionLayer(self.computer)
        self.human = Human("h")

    def tearDown(self) -> None:
        shutil.rmtree(STATE, ignore_errors=True)

    def test_plugin_preferred_over_browser(self) -> None:
        self.layer.register_plugin(Plugin("svc", lambda r: "done"))
        self.assertEqual(self.layer.act("svc", "x").via, "plugin")

    def test_browser_fallback_without_plugin(self) -> None:
        self.assertEqual(self.layer.act("unknown", "x").via, "browser")

    def test_blocked_login_then_takeover_then_shared_cookie(self) -> None:
        r = self.layer.act("portal", "x", needs_login=True)
        self.assertFalse(r.ok)
        r = self.layer.act("portal", "x", needs_login=True, human=self.human)
        self.assertEqual((r.ok, r.via), (True, "takeover"))
        r = self.layer.act("portal", "y", needs_login=True)  # no human needed now
        self.assertEqual((r.ok, r.via), (True, "browser"))


class SandboxContrastTests(unittest.TestCase):
    def test_snapshot_restore_loses_uncommitted_work(self) -> None:
        s = SnapshotSandbox()
        s.live["kept.py"] = "v1"
        s.commit_snapshot()
        s.live["lost.py"] = "wip"
        s.restart()
        self.assertIn("kept.py", s.live)
        self.assertNotIn("lost.py", s.live)

    def test_recycled_sandbox_loses_state_after_sleep(self) -> None:
        r = RecycledSandbox(ttl_s=0.01)
        r.live["a"] = "x"
        time.sleep(0.02)
        r.touch()
        self.assertEqual(r.live, {})


if __name__ == "__main__":
    unittest.main()
