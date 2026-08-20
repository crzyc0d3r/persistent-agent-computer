# persistent-agent-computer

A dependency-free, runnable simulation of the **machine-per-person** architecture for hosted AI agents: one always-on cloud computer per user account, shared by every named bot that user creates, instead of one throwaway sandbox per task.

## What it does and why

Hosted agent platforms answer "where does the agent's state live?" in very different ways. Some restore a machine snapshot each session (uncommitted work is lost), some let a sandbox sleep and recycle it (state is best-effort), and some persist only browser cookies (there is no filesystem to keep). The machine-per-person model instead binds one durable computer to the *account*: a persistent `/workspace`, shared browser cookies, and shared CLI credentials that every bot on the account can use, with each bot keeping its own isolated working memory.

This project makes those design choices concrete and testable:

- **Durable per-account computer** — a JSON-backed machine whose `/workspace`, cookies, and credential handles survive simulated platform updates and recovery (`shutdown()` + re-`attach()`).
- **Named bots** — a bot is a short name, one primary job, and a description, with a persistent thread and *distilled* working memory (facts, preferences, latest summary) rather than transcript replay. Duplicating a bot copies settings, skills, and routines but never memory or history.
- **Action layer** — plugins/connectors are preferred; pixel-level browser control is the fallback; when a step is blocked (2FA, CAPTCHA, consent), a **takeover flow** pauses the run, the human completes only the blocked step on the shared machine, and the bot continues. Secrets are stored as masked handles, never raw values.
- **Contrast models** — minimal implementations of snapshot-restore, recycle-on-sleep, and cookie-only state so the trade-offs show up in test assertions, not prose.

## Code map

| File | Responsibility |
|---|---|
| `computer.py` | `AgentComputer` (durable `/workspace`, shared cookies, masked credentials, boot/recovery lifecycle) plus the three contrasting per-task state models: `SnapshotSandbox`, `RecycledSandbox`, `CookieOnlySession`. |
| `bots.py` | `Bot` (name + primary job + description, persistent thread) and `WorkingMemory` (facts / preferences / summaries); `Bot.duplicate()` copies settings but not memory. |
| `actions.py` | `ActionLayer` routing: `Plugin` connectors → browser fallback → `Human` takeover flow; masked secret intake. |
| `demo.py` | Six-scene walkthrough tying it all together. |
| `test_sim.py` | Unit tests for durability, sharing, memory isolation, action routing, and what each per-task model loses. |

How the pieces fit: `demo.py` and `test_sim.py` drive `Bot`s (from `bots.py`), which all hold a reference to one `AgentComputer` (from `computer.py`); `ActionLayer` (from `actions.py`) reads and writes that same computer's cookie/credential stores, which is exactly why a sign-in done once (by takeover or otherwise) serves every bot on the account.

## Architecture

```mermaid
flowchart TB
    subgraph account["one user account"]
        subgraph machine["persistent AgentComputer (survives updates)"]
            WS["/workspace (durable files)"]
            CK["shared browser cookies"]
            CR["masked CLI credentials"]
        end
        B1["Bot: Scout (research)\nown thread + memory"]
        B2["Bot: Wrench (coding)\nown thread + memory"]
    end
    H["Human owner"]
    P["Plugin / connector"]
    BR["Browser fallback (pixels)"]
    B1 --> machine
    B2 --> machine
    B1 & B2 --> AL["ActionLayer"]
    AL -->|"preferred"| P
    AL -->|"no plugin"| BR
    BR -->|"blocked step (2FA/CAPTCHA)"| H
    H -->|"takeover: unblock, return control"| CK
    H -->|"masked secret request"| CR
```

## Run it

```bash
python demo.py                     # narrated walkthrough
python -m unittest test_sim -v     # 11 unit tests
```

No third-party dependencies; Python 3.10+.
