#!/usr/bin/env python3
"""Survey local metadata or index an explicitly selected JSONL file. No network or model calls."""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_journal as cj  # noqa: E402
import trace_sources as ts  # noqa: E402
import journal_turns as jt  # noqa: E402
TRACE_DIR = "turns"


def cmd_survey(args: argparse.Namespace) -> int:
    root = cj.root_from(args.root)
    print(f"root: {root}")
    print(f"{TRACE_DIR}/ 存在: {(root / TRACE_DIR).exists()}   （survey 不写任何东西）\n")

    print(f"{'agent':14s} {'turn':>7s} {'有变更':>7s} {'会话':>5s} {'路径(去重)':>11s} {'命令动词':>8s} {'日期范围':>21s}")
    print("-" * 82)

    grand: Counter = Counter()
    for agent, reader in ts.READERS.items():
        turns = 0
        with_changes = 0
        sessions: set = set()
        paths: set = set()
        verbs: set = set()
        lo = hi = ""
        error = ""
        try:
            for record in reader():
                turns += 1
                sessions.add(record["session_id"])
                if record["changed_paths"]:
                    with_changes += 1
                    paths.update(record["changed_paths"])
                verbs.update(record["command_verbs"])
                stamp = record["occurred_at"]
                if stamp:
                    if not lo or stamp < lo:
                        lo = stamp
                    if not hi or stamp > hi:
                        hi = stamp
        except Exception as exc:  # 单源失败不该拖垮整张表
            error = f"{type(exc).__name__}: {exc}"
        span = f"{lo[:10]} ~ {hi[:10]}" if lo else "—"
        print(f"{agent:14s} {turns:7d} {with_changes:7d} {len(sessions):5d} {len(paths):11d} {len(verbs):8d} {span:>21s}")
        if error:
            print(f"{'':14s} ⚠️ {error}")
        grand[agent] = turns

    print("-" * 82)
    print(f"{'合计':14s} {sum(grand.values()):7d}")
    return 0



def current_file():
    """Resolve an explicit --current request to exactly one local Codex session."""
    sid = cj.safe_id(os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SESSION_ID"), "session")
    if not sid:
        raise cj.JournalError("no current Codex session; supply --file instead")
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    matches = [p for folder in ("sessions", "archived_sessions")
               for p in (home / folder).rglob("*.jsonl") if p.name.endswith("-" + sid + ".jsonl")]
    if len(matches) != 1:
        raise cj.JournalError("cannot resolve one current Codex transcript; supply --file")
    return matches[0]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("survey", help="Read metadata across supported local sources without writing")
    collect = sub.add_parser("collect", help="Index a single explicitly selected transcript")
    collect.add_argument("--keep-visible", action="store_true", help="Also retain visible text locally in plaintext")
    replay = sub.add_parser("replay", help="Return visible messages from a file or a retained clip")
    replay.add_argument("ref")
    search = sub.add_parser("search", help="Search visible text in one input file or retained clips")
    search.add_argument("--find", required=True)
    search.add_argument("--word", action="store_true", help="Match --find at ASCII word boundaries")
    search.add_argument("--limit", type=int, default=5)
    for action in (collect, search, replay):
        source = action.add_mutually_exclusive_group(required=action is collect)
        source.add_argument("--file", type=Path)
        source.add_argument("--current", action="store_true", help="Resolve the current Codex session only")
    for action in (collect, search, replay):
        action.add_argument("--agent", required=action is not replay, default="codex", choices=["codex", "claude-code"])
        action.add_argument("--profile-id", default="")
        action.add_argument("--host-id", default="")
    args = parser.parse_args(argv)
    root = cj.root_from(args.root)
    try:
        if args.command == "survey":
            return cmd_survey(args)
        if args.current:
            if getattr(args, "agent", "codex") != "codex":
                raise cj.JournalError("--current is specific to Codex")
            args.file = current_file()
        if args.command == "collect":
            result = jt.collect(root, args.file, args.agent, args.profile_id, args.keep_visible, args.host_id)
        elif args.command == "search":
            result = jt.search(root, args)
        else:
            result = jt.replay(root, args.ref, args.file, args.agent, args.host_id, args.profile_id)
        sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False) + "\n").encode("utf-8"))
        return 0
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
        reason = str(exc) if isinstance(exc, cj.JournalError) else type(exc).__name__
        print(json.dumps({"ok": False, "error": reason}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
