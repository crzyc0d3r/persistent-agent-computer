"""The action layer: plugins first, browser fallback, human takeover.

Order of preference when a bot needs to act on an external service:

1. **Plugin/connector** -- a typed API integration. Fast and reliable.
2. **Browser fallback** -- pixel-level control of a real browser session.
   Slower and more fragile, but works for any site; it reuses the
   computer's shared cookies, so a sign-in done once serves every bot.
3. **Takeover flow** -- when an action is blocked (2FA, CAPTCHA, an OAuth
   consent screen), the run pauses, the human takes control of the
   computer, completes only the blocked step, returns control, and the
   bot continues. Secrets requested this way are stored masked.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from computer import AgentComputer


@dataclass
class ActionResult:
    ok: bool
    via: str  # "plugin" | "browser" | "takeover"
    detail: str = ""


class Plugin:
    """A typed connector for one service."""

    def __init__(self, service: str, handler: Callable[[str], str]) -> None:
        self.service = service
        self._handler = handler

    def call(self, request: str) -> str:
        return self._handler(request)


class ActionLayer:
    def __init__(self, computer: AgentComputer) -> None:
        self.computer = computer
        self._plugins: dict[str, Plugin] = {}
        self.log: list[ActionResult] = []

    def register_plugin(self, plugin: Plugin) -> None:
        self._plugins[plugin.service] = plugin

    def act(
        self,
        service: str,
        request: str,
        needs_login: bool = False,
        human: "Human | None" = None,
    ) -> ActionResult:
        """Route one action through the preference order."""
        if service in self._plugins:
            detail = self._plugins[service].call(request)
            result = ActionResult(True, "plugin", detail)
        elif not needs_login or self.computer.has_cookie(service):
            result = ActionResult(True, "browser", f"drove UI for {request!r}")
        elif human is not None:
            # Takeover: pause, hand the machine to the human for only the
            # blocked step, then resume as the bot.
            session = human.complete_blocked_step(service)
            self.computer.set_cookie(service, session)
            result = ActionResult(
                True, "takeover", f"human unblocked {service}; bot continued"
            )
        else:
            result = ActionResult(False, "browser", f"blocked on {service} login")
        self.log.append(result)
        return result


@dataclass
class Human:
    """The account owner, available for takeover and masked secrets."""

    name: str
    sessions_granted: list[str] = field(default_factory=list)

    def complete_blocked_step(self, service: str) -> str:
        """Perform the 2FA/CAPTCHA/consent step and hand back a session."""
        self.sessions_granted.append(service)
        return f"session-{service}-{len(self.sessions_granted)}"

    def provide_secret(self, computer: AgentComputer, tool: str, secret: str) -> str:
        """Masked secret request: agent code only ever sees the handle."""
        return computer.store_credential(tool, secret)
