<div align="center">

<h1 align="center"><img src="assets/cover-timeline.png" alt="Change Journal" width="100%"></h1>

### Six months later, you can still explain the decision.

A local project timeline for people and AI agents. Trace a change back to the conversation, alternatives and evidence behind it.

[简体中文](README.md) · **English**　·　[Run the demo](#run-the-demo) · [Quick start](#quick-start) · [Revisit a conversation](#revisit-a-conversation) · [Guide](references/history.md#history) · [Agents](#use-with-an-agent)

[![Tests](https://github.com/Moonawn/change-journal/actions/workflows/test.yml/badge.svg)](https://github.com/Moonawn/change-journal/actions/workflows/test.yml) [![MIT](https://img.shields.io/badge/license-MIT-467b70)](LICENSE) [![Python](https://img.shields.io/badge/python-3.9%2B-3f6177)](https://www.python.org/)

</div>

<a id="start-with-a-change"></a>

## Run the demo

You need Git and Python 3.9+. The runtime uses the standard library and runs without a model API, database server or background service.

```bash
git clone https://github.com/Moonawn/change-journal.git
cd change-journal
python3 examples/boarding.py
```

On Windows use `python examples/boarding.py` or `py -3 examples/boarding.py`. The demo creates four decisions in a temporary journal, follows both branches back from a merge and replays the original question. It cleans up on exit and leaves your own journal alone.

<details>
<summary><strong>Explore the example · Why keep offline ticket checks?</strong></summary>

Git can identify the commit that introduced offline checks. What would passengers experience if someone removed them?

![Two approaches to ferry boarding branch from a shared goal. The team chooses local verification followed by reconciliation.](assets/timeline-en.svg)

At this fictional ferry terminal the pier often loses signal. Online checks catch last-minute refunds, but an outage stops boarding. Offline checks keep the line moving, but miss recent cancellations. The team decides to verify locally and reconcile when service returns. Both paths and their reasons remain in the history.

</details>

| Question | Where to start |
| --- | --- |
| Why did we pick this approach? | `timeline --find "refund"` finds the reason. Follow the chain with `timeline --event ID` |
| What else did we consider? | `timeline --work-id boarding` shows recorded alternatives and merges |
| What did the user say? | Find the turn by session and use `replay` against the original file or a retained clip |
| Did the change work? | `query --path … --format text` shows checks and open actions. Use `show ID` for evidence |
| Did someone edit the history? | Keep an independent `seal` and run `verify` against it |

<a id="installation"></a>
<a id="usage"></a>

## Quick start

Make a decision before any code changes, from the repository directory.

```bash
python3 scripts/change_journal.py init
python3 scripts/change_journal.py decide --work-id boarding --summary "Keep offline checks" --why "The pier loses signal"
python3 scripts/change_journal.py timeline --work-id boarding
```

When the decision changes, pass the original event ID to `--parent` on a new entry. Two successors of the same event form a fork. Repeat `--parent` to merge paths. Events without explicit links appear in chronological order.

**A decision records a choice.** Use `record` to document implementation and evidence. Neither branching nor merging closes an open action. [Walk through a fork, merge and verification](references/history.md#history).

<details>
<summary><strong>Install as a Skill or share a local journal across clients</strong></summary>

If the project is already in a skill directory, check that your client can discover [SKILL.md](SKILL.md). For a first install, the following examples use a shared directory. Preserve local customizations if you already have a copy.

macOS / Linux

```bash
git clone https://github.com/Moonawn/change-journal.git "$HOME/.agents/skills/change-journal"
cd "$HOME/.agents/skills/change-journal"
python3 scripts/change_journal.py init
```

Windows PowerShell

```powershell
$skillDir = Join-Path $HOME '.agents/skills/change-journal'
git clone https://github.com/Moonawn/change-journal.git "$skillDir"
Set-Location "$skillDir"
python scripts/change_journal.py init
```

The default journal is `~/.local/share/change-journal/`. Set `CHANGE_JOURNAL_ROOT` or pass `--root` before the subcommand. Agents sharing a journal need compatible writers, the same directory and permission to use it. Installing a Skill does not wire up hooks.

</details>

## Revisit a conversation

Search one authorized native JSONL file without writing an index.

```bash
python3 scripts/trace_collect.py search --agent codex --file session.jsonl --find "refund"
```

Use `collect` for a persistent index of turn metadata and fingerprints. **No chat text is stored by default.** If the original file disappears, an index cannot recover its words. Explicitly opt into `--keep-visible` to retain visible user text and final answers in local plaintext. [Import, replay and privacy](references/history.md#visible-conversation-evidence).

## Use with an Agent

> Use change-journal to find out why we kept offline ticket checks. Follow the evidence back to the original constraint, show the alternatives, and flag any gaps in the record.

| Integration | What it does |
| --- | --- |
| Skill / CLI | Clients with Python access can read and write a shared journal. Default text queries return up to 3 items in 2,000 characters |
| Codex | Index and replay supported native transcripts. Optional hooks connect turns and record possible changes |
| Claude Code | Pair user messages and completion markers in supported JSONL transcripts |
| CiNDY | Experimental `survey` reads metadata and available change sets |
| Hermes | Send event JSON through the adapter with profile isolation |

Clients must request context explicitly. A hook observation alone cannot establish completion. The [Skill](SKILL.md) and [full schema](references/schema.md) are in Chinese. The [history guide](references/history.md#history) includes English instructions.

<details>
<summary><strong>Data, backups and upgrades</strong></summary>

```text
journal/
├── events/          Append-only changes and decisions
├── turns/           Explicitly imported turn references
├── clips/           Optional visible text
├── views/           Rebuildable Markdown reviews
├── registry.json    Path routing
└── work-items.json  Optional historical grouping
```

Run `python3 scripts/change_journal.py render`, then open `views/00_审阅入口_REVIEW.md`. Views reflect the last render. Queries and timelines read events directly.

Parent fingerprints and an external manifest help detect changes. Anyone with write access can edit local files. Keep independent backups and protect the manifest. The runtime never uploads the journal. Redaction cannot guarantee that arbitrary inputs are safe to publish.

Back up your program, data and host configuration before upgrading. Record the current commit. Use `git pull --ff-only` only in a clean, unmodified clone. Run `doctor` and a known query after upgrading. Rolling back code leaves events in place. Avoid mixing writers that interpret the same fields differently.

</details>

## Contributing

```bash
python3 -m unittest discover -s tests -v
```

[CI](https://github.com/Moonawn/change-journal/actions/workflows/test.yml) runs on Linux, macOS and Windows. Real host integration tests are opt-in. [Contributor guide](CONTRIBUTING.md) · [Event schema](references/schema.md) · [MIT License](LICENSE)

Copyright © 2026 Moonawn
