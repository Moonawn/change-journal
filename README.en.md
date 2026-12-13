<h1 align="center"><img src="assets/cover-timeline.png" alt="Change Journal" width="100%"></h1>

<div align="center">

**Six months later, you can still explain why.**

A local timeline for people and AI agents.\
Trace decisions back to the conversation.

[简体中文](README.md) · [Quick start](#quick-start) · [Agents](#use-with-an-agent) · [History guide](references/history.md#history)

[![Tests](https://github.com/Moonawn/change-journal/actions/workflows/test.yml/badge.svg)](https://github.com/Moonawn/change-journal/actions/workflows/test.yml) [![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-5c646e)](https://www.python.org/) [![MIT](https://img.shields.io/badge/license-MIT-99412d)](LICENSE)

</div>

<a id="start-with-a-change"></a>

## Run the demo

**Can we safely remove offline ticket checks?** Git can find the commit that added them. Change Journal takes you back to the constraints. The pier often loses signal, and only the server knows about last-minute refunds. The team chose to check tickets locally and reconcile when the connection returns.

```bash
git clone https://github.com/Moonawn/change-journal.git
cd change-journal
python3 examples/boarding.py
```

All you need is Git and Python 3.9+. On Windows, use `python` or `py -3` in place of `python3`. The demo follows two branches back from a merge and replays the original question. It uses fictional data in a temporary journal and cleans up on exit.

<details>
<summary><strong>See how four decisions fit together</strong></summary>

![Two approaches branch from a shared goal of keeping boarding open. The team combines offline verification with online reconciliation.](assets/timeline-en.svg)

“How will we board passengers if the pier loses signal?” The original question tells a new maintainer what would break if they removed offline checks. [Rebuild the timeline step by step](references/history.md#record-a-decision).

</details>

<a id="installation"></a>
<a id="usage"></a>

## Quick start

The next commands write to **your own journal**. Run them from the repository directory. Replace the example work ID, decision and reason with your own.

```bash
python3 scripts/change_journal.py init
python3 scripts/change_journal.py decide --work-id boarding --summary "Keep offline checks" --why "The pier loses signal"
python3 scripts/change_journal.py timeline --work-id boarding
```

- **Change a decision.** Pass the previous event ID to `--parent`. The earlier entry stays available.
- **Explore alternatives.** Start two branches from the same event. Repeat `--parent` to merge their histories.
- **Document the outcome.** Use `record` for implementation and verification. Decisions and merges leave follow-ups open.

| What you need | Command |
| --- | --- |
| The original reason | `timeline --find "signal"` |
| A decision’s ancestry | `timeline --event ID` |
| Other branches of the same work | `timeline --work-id boarding` |
| Checks and open actions | `query --path PATH --format text` |
| Evidence for one event | `show ID` |

Prefix each command with `python3 scripts/change_journal.py`. Replace `ID` or `PATH` with your event ID or project path.

## Use with an Agent

> Use change-journal to find out why we kept offline ticket checks. Show the options we considered, cite the evidence and point out any gaps in the record.

Your client needs Python and access to [SKILL.md](SKILL.md) (in Chinese). Multiple clients can use one journal. Each requests context as needed. Text queries default to at most 3 items in 2,000 characters.

<details>
<summary><strong>Install the Skill on macOS, Linux or Windows</strong></summary>

If you already have a clone, register that directory with your client. For a first install, choose one option below if your client supports `~/.agents/skills/`. Back up local customizations if the directory already exists.

**macOS / Linux**

```bash
git clone https://github.com/Moonawn/change-journal.git "$HOME/.agents/skills/change-journal"
cd "$HOME/.agents/skills/change-journal"
python3 scripts/change_journal.py init
```

**Windows PowerShell**

```powershell
$skillDir = Join-Path $HOME '.agents/skills/change-journal'
git clone https://github.com/Moonawn/change-journal.git "$skillDir"
Set-Location "$skillDir"
python scripts/change_journal.py init
```

Clients need the same journal directory, compatible writers and appropriate file permissions. Configure hooks separately. See [adapters and privacy](references/schema.md#适配器与隐私) (in Chinese).

</details>

<details>
<summary><strong>What can each client read or write?</strong></summary>

| Client | Integration |
| --- | --- |
| Skill / CLI | Read and write events, look up decisions and review evidence |
| Codex | Index and replay supported transcripts. Optional hooks link turns and flag possible changes |
| Claude Code | Pair user messages with completion markers in supported JSONL transcripts |
| CiNDY | Experimental `survey` reads session metadata and available change sets |
| Hermes | Write events through a JSON adapter with profile isolation |

Sharing a journal does not automatically import other clients’ conversations. A hook observation alone cannot establish completion.

</details>

## Revisit a conversation

Search a single transcript you have permission to read. Replace `session.jsonl` with its path.

```bash
python3 scripts/trace_collect.py search --agent codex --file session.jsonl --find "refund"
```

| Command | What stays on disk |
| --- | --- |
| `search --file` | No journal entry. The terminal displays matching excerpts |
| `collect` | Turn identifiers, timestamps and fingerprints. The index alone cannot recover lost text |
| `collect --keep-visible` | Also saves **plaintext copies** of visible user messages and final answers |

Use `replay` with the source file or a retained copy. See [conversation evidence](references/history.md#visible-conversation-evidence).

## Data and privacy

By default, data lives in `~/.local/share/change-journal/`. Set `CHANGE_JOURNAL_ROOT` or pass `--root` before the subcommand to change it. Keep journals outside your repository and use separate directories for different access groups.

**Change Journal never uploads your journal automatically.** Events and query output can include hostnames, file paths and session identifiers. Review them before sharing screenshots, posting issues or sending context to an external model. Use fictional data for public examples.

<details>
<summary><strong>Files, integrity checks and upgrades</strong></summary>

```text
journal/
├── events/          Append-only changes and decisions
├── turns/           Imported turn references
├── clips/           Optional plaintext copies
├── views/           Rebuildable Markdown reviews
├── registry.json    Path routing
└── work-items.json  Optional historical grouping
```

- **Review.** Run `python3 scripts/change_journal.py render` and open `views/00_审阅入口_REVIEW.md`. Views reflect the last render. Queries and timelines read events directly.
- **Verify.** Create an independent manifest with `seal` and check previously recorded files with `verify`. Anyone with write access can edit local files. Protect the manifest and backups separately. See [integrity checks](references/history.md#integrity).
- **Upgrade.** Back up the program, journal and host configuration. Note the current commit. Run `git pull --ff-only` in a clean clone, then run `doctor` and a known query. Rolling back code leaves events in place. Avoid mixing incompatible writers.

</details>

## Contributing

[Contributing and tests](CONTRIBUTING.md#contributing) · [Event schema (Chinese)](references/schema.md) · [CI](https://github.com/Moonawn/change-journal/actions/workflows/test.yml) · [MIT License](LICENSE)

Copyright © 2026 Moonawn
