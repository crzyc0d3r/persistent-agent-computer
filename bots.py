"""Named bots: role definitions with isolated memory on a shared computer.

A bot is deliberately small: a short name, one primary job, and a
description. What makes it feel like a colleague is the pairing of a
persistent thread with *working memory* -- distilled facts, preferences,
and summaries that are carried forward, instead of replaying the entire
message history every session.

Memory is strictly per-bot. Duplicating a bot copies its settings, skills,
and routines, but never its memory or thread history.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field

from computer import AgentComputer

_ids = itertools.count(1)


@dataclass
class WorkingMemory:
    """Distilled state, not transcript replay."""

    facts: list[str] = field(default_factory=list)
    preferences: list[str] = field(default_factory=list)
    summaries: list[str] = field(default_factory=list)

    def remember_fact(self, fact: str) -> None:
        if fact not in self.facts:
            self.facts.append(fact)

    def remember_preference(self, pref: str) -> None:
        if pref not in self.preferences:
            self.preferences.append(pref)

    def summarize_session(self, summary: str) -> None:
        self.summaries.append(summary)

    def recall(self) -> str:
        return "; ".join(self.facts + self.preferences + self.summaries[-1:])


@dataclass
class Bot:
    """A named role bound to its owner's one persistent computer."""

    name: str
    primary_job: str
    description: str
    computer: AgentComputer
    skills: list[str] = field(default_factory=list)
    routines: list[str] = field(default_factory=list)
    memory: WorkingMemory = field(default_factory=WorkingMemory)
    thread: list[str] = field(default_factory=list)
    bot_id: int = field(default_factory=lambda: next(_ids))

    def post(self, message: str) -> None:
        """Append to this bot's persistent thread."""
        self.thread.append(message)

    def duplicate(self, new_name: str) -> "Bot":
        """Copy settings/skills/routines -- but NOT memory or history."""
        return Bot(
            name=new_name,
            primary_job=self.primary_job,
            description=self.description,
            computer=self.computer,  # same machine: sharing is by account
            skills=list(self.skills),
            routines=list(self.routines),
            # memory and thread intentionally start empty
        )
