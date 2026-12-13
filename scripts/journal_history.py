"""Explicit ancestry and local history. Neither proximity nor an observation implies causality."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import change_journal as cj


def _hash(event):
    return hashlib.sha256(cj._json_bytes({k: v for k, v in event.items() if k != "_path"})).hexdigest()


def chain_issues(by_id):
    issues = []
    for eid, event in by_id.items():
        parents = event.get("parents", {})
        if not isinstance(parents, dict):
            continue  # validate_event reports the malformed field.
        for pid, digest in parents.items():
            parent = by_id.get(pid)
            if not parent:
                issues.append(f"{eid}: missing parent {pid}")
            elif _hash(parent) != digest:
                issues.append(f"{eid}: changed parent {pid}")
    return issues


def _checked(events):
    by_id = {e["event_id"]: e for e in events}
    if len(events) != len(by_id):
        raise cj.JournalError("duplicate event IDs; inspect doctor")
    issues = chain_issues(by_id)
    if issues:
        raise cj.JournalError(issues[0] + "; inspect doctor")
    return by_id


def link_parents(root, event, prior, work_id):
    raw = _checked(prior)
    ids = event["parents"]
    if not all(key in raw for key in ids):
        raise cj.JournalError("unknown parent; supply an existing event ID")
    parents = cj.project_events(root, [raw[key] for key in ids])
    for parent in parents:
        work_id = work_id or parent.get("work_id", "")
        if (not work_id or parent.get("work_id") != work_id or
                any(parent.get(k, "") != event.get(k, "") for k in ("host_id", "profile_id", "scope_id"))):
            raise cj.JournalError("parent requires the same work, scope, host and profile")
    event["parents"] = {key: _hash(raw[key]) for key in ids}
    return work_id


def markdown_history(root, path, events):
    lines = ["", "## 决策与分支", "", "箭头只表示显式记录的来源。分支不自动关闭待办。", ""]
    group = {e["event_id"]: e for e in events}
    for event in events:
        if not (event.get("parents") or event.get("kind") == "decision"):
            continue
        sources = [f"[{pid}]({cj._event_link(root, path, group[pid])})" if pid in group else pid
                   for pid in event.get("parents", {})]
        prefix = " + ".join(sources) + " → " if sources else ""
        lines.append(f"- {prefix}[{event['event_id']}]({cj._event_link(root, path, event)}) "
                     f"{cj._md(event['summary'])}")
        if event.get("why"):
            lines.append("  - 依据　" + cj._md(event["why"]))
    return lines


def _ancestors(by_id, target):
    if target not in by_id:
        raise cj.JournalError("unknown event ID")
    pending, seen = [target], set()
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        pending.extend(by_id[current].get("parents", {}))
    return seen


def _timeline(root, args):
    from journal_turns import identity, read_index

    term = args.find.strip()
    find = cj.keyword_finder(term, args.word)
    if not any((args.work_id, args.event, term, args.session_id, args.path, args.day)):
        raise cj.JournalError("choose --work-id, --event, --find, --session-id, --day or --path")
    if not 1 <= args.limit <= 100 or args.offset < 0:
        raise cj.JournalError("limit must be 1..100 and offset non-negative")
    if args.day:
        try:
            cj.dt.date.fromisoformat(args.day)
        except ValueError as exc:
            raise cj.JournalError("use --day YYYY-MM-DD (UTC)") from exc
    if not (root / "events").is_dir():
        raise cj.JournalError("journal not found")
    with cj.journal_lock(root):
        raw = cj.load_events(root)
        by_id = _checked(raw)
        events = cj.project_events(root, raw)
        turns = read_index(root)
    ancestry = _ancestors(by_id, args.event) if args.event else None
    path = cj.safe_path(args.path)
    index = {}
    for ref, turn in turns.items():
        index.setdefault(identity(turn), []).append(ref)

    def common(row):
        return all(not getattr(args, k) or getattr(args, k) == row.get(k, "")
                   for k in ("host_id", "profile_id", "session_id")) and (
                       not args.day or row["occurred_at"][:10] == args.day)

    children = {}
    for event in events:
        for pid in event.get("parents", {}):
            children.setdefault(pid, []).append(event["event_id"])
    rows, linked = [], set()
    for e in events:
        eid = e["event_id"]
        if not common(e) or (ancestry is not None and eid not in ancestry):
            continue
        if args.work_id and args.work_id != e.get("work_id"):
            continue
        if path and not any(cj._within(p, path) for p in [e.get("primary_path"), *e.get("changed_paths", [])]):
            continue
        if term and not any(find(str(e.get(k, ""))) >= 0
                            for k in ("summary", "why", "work_title", "work_id", "tags")):
            continue
        row = {k: e.get(k, "") for k in ("event_id", "occurred_at", "actor", "source", "phase",
                                         "kind", "summary", "why", "scope_id", "work_id",
                                         "host_id", "profile_id", "session_id", "turn_id")}
        row["recorded_at"] = e.get("recorded_at", e["occurred_at"])
        row.update(parents=list(e.get("parents", {})), children=sorted(children.get(eid, [])),
                   check=e["verification"]["status"], turns=index.get(identity(e), []))
        linked.update(row["turns"])
        rows.append(row)
    if args.session_id and not any((path, args.work_id, term, ancestry)):
        for ref, turn in turns.items():
            if ref not in linked and common(turn):
                rows.append(dict(turn, turns=[ref], phase="observed", kind="turn", actor=turn["agent"]))

    def order(row):
        if row.get("event_id"):
            return cj._event_order(row)
        return cj._event_order(dict(row, event_id=row["turns"][0]))

    rows.sort(key=order)
    stop = max(0, len(rows) - args.offset)
    start = max(0, stop - args.limit)
    page = rows[start:stop]
    result = {"matched": len(rows), "older": start, "newer": len(rows) - stop, "items": page}
    if args.format == "json":
        return result
    lines = [f"{len(page)}/{len(rows)} • UTC • older={start} newer={len(rows)-stop}"]
    for row in page:
        if not row.get("event_id"):
            lines.append(f"{row['occurred_at']}  {row['actor']}  {row['state']}  turn={row['turn_id']}")
        else:
            label = row["kind"] or row["phase"]
            lines.append(f"{row['occurred_at']}  {row['event_id']}  {label}  "
                         f"{row['actor']}/{row['source']}  {row['phase']}/{row['check']}")
            lines.append(f"  {row['scope_id']} · {row['work_id'] or '-'} · "
                         f"{row['host_id']}/{row['profile_id'] or '-'}")
            lines.append("  " + row["summary"])
            if row["why"]:
                lines.append("  why  " + row["why"])
            if row["parents"]:
                lines.append("  from " + " + ".join(row["parents"]))
            if len(row["children"]) > 1:
                lines.append("  fork " + " | ".join(row["children"]))
        for ref in row["turns"]:
            lines.append("  turn " + ref)
    return "\n".join(lines) + "\n"


def _inventory(root):
    # Exclude projections, transient files and the seal itself.
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for pattern in ("events/*/*/*.json", "turns/*/*.json", "clips/*/*.json")
            for p in sorted(root.glob(pattern)) if not p.name.startswith(".")}


def _seal(root, file, create):
    file = Path(file).expanduser().resolve()
    if not (root / "events").is_dir():
        raise cj.JournalError("journal not found")
    if root.resolve() == file or root.resolve() in file.parents:
        raise cj.JournalError("keep the seal outside the journal")
    with cj.journal_lock(root):
        if create:
            _checked(cj.load_events(root))
        now = _inventory(root)
    if create:
        data = cj._json_bytes({"version": 1, "files": now})
        with open(file, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
            stream.write(data)
        return {"files": len(now), "seal_sha256": hashlib.sha256(data).hexdigest()}
    data = file.read_bytes()
    saved = json.loads(data)
    if (not isinstance(saved, dict) or saved.get("version") != 1 or not isinstance(saved.get("files"), dict)
            or not all(isinstance(v, str) and len(v) == 64 for v in saved["files"].values())):
        raise cj.JournalError("invalid seal")
    old = saved["files"]
    missing = sorted(old.keys() - now.keys())
    changed = sorted(k for k in old.keys() & now.keys() if old[k] != now[k])
    return {"ok": not (missing or changed), "checked": len(old), "added": len(now.keys() - old.keys()),
            "changed": changed, "missing": missing, "seal_sha256": hashlib.sha256(data).hexdigest()}


def add_commands(sub):
    decide = sub.add_parser("decide", help="Record a choice and reason without claiming implementation")
    decide.add_argument("--summary", required=True)
    decide.add_argument("--why", required=True)
    decide.add_argument("--actor", default="human")
    decide.add_argument("--parent", action="append", default=[])
    decide.add_argument("--primary-path", default="")
    decide.add_argument("--idempotency-key", default="")
    timeline = sub.add_parser("timeline", help="Follow explicit parents or find a past decision")
    for parser in (decide, timeline):
        for flag in ("work-id", "host-id", "profile-id", "session-id"):
            parser.add_argument("--" + flag, default="")
    decide.add_argument("--scope-id", default="")
    decide.add_argument("--turn-id", default="")
    for flag in ("event", "find", "day", "path"):
        timeline.add_argument("--" + flag, default="")
    timeline.add_argument("--word", action="store_true", help="Match --find at ASCII word boundaries")
    timeline.add_argument("--format", choices=("text", "json"), default="text")
    timeline.add_argument("--limit", default=12, type=int)
    timeline.add_argument("--offset", default=0, type=int, help="Skip this many newer results")
    for name in ("seal", "verify"):
        sub.add_parser(name, help="Create or check an external file manifest").add_argument("file")


def dispatch(root, args):
    if args.command == "decide":
        return cj.record_event(root, actor=args.actor, source="semantic", kind="decision",
                               phase="observed", summary=args.summary, why=args.why, cwd=os.getcwd(),
                               primary_path=args.primary_path, work_id=args.work_id, parents=args.parent,
                               scope_id=args.scope_id, host_id=args.host_id, profile_id=args.profile_id,
                               turn_id=args.turn_id, session_id=args.session_id, idempotency_key=args.idempotency_key)
    if args.command == "timeline":
        return _timeline(root, args)
    return _seal(root, args.file, args.command == "seal")
