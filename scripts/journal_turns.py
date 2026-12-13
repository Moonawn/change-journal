"""Local, explicit, one-file imports. Only visible text blocks can enter an optional clip."""
from __future__ import annotations

import hashlib
import json
import re
import socket

import change_journal as cj


def _digest(value):
    return hashlib.sha256(cj._json_bytes(value)).hexdigest()


def identity(row):
    actor = row.get("agent", row.get("actor", "")).lower()
    if actor == "observer" and row.get("source") == "codex-hook":
        actor = "codex"
    if actor == "claude":
        actor = "claude-code"
    return (actor,) + tuple(row.get(k, "") for k in ("host_id", "profile_id", "session_id", "turn_id"))


def _visible(blocks):
    if isinstance(blocks, str):
        blocks = [{"type": "text", "text": blocks}]
    if not isinstance(blocks, list):
        return ""
    text = "\n".join(b["text"] for b in blocks if isinstance(b, dict)
                     and b.get("type") in ("text", "Text", "input_text", "output_text")
                     and isinstance(b.get("text"), str))
    return cj._redact(text)[0]


def _time(value):
    if not isinstance(value, str):
        raise cj.JournalError("missing turn timestamp")
    stamp = cj.dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise cj.JournalError("timestamp needs timezone")
    return stamp.astimezone(cj.dt.timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _lines(path):
    with path.open("rb") as source:
        for number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except (ValueError, UnicodeError) as exc:
                raise cj.JournalError(f"invalid JSONL at line {number}; retry after the writer finishes") from exc
            if not isinstance(obj, dict):
                raise cj.JournalError(f"expected an object at line {number}")
            yield obj


def _codex(path, stats):
    session, active = "", {}
    for row in _lines(path):
        p = row.get("payload")
        if not isinstance(p, dict):
            continue
        if row.get("type") == "session_meta":
            sid = cj.safe_id(p.get("session_id") or p.get("id"), "session")
            if not sid or (session and session != sid):
                raise cj.JournalError("expected a single Codex session per file")
            session = sid
        if row.get("type") != "event_msg":
            continue
        kind, tid = p.get("type"), p.get("turn_id")
        if not tid:
            continue
        if kind == "task_started":
            if not session or tid in active:
                raise cj.JournalError("missing session or overlapping turn ID")
            active[cj.safe_id(tid, "turn")] = (_time(row.get("timestamp")), [], [])
        elif tid in active and (kind == "user_message" or
                                (kind == "agent_message" and p.get("phase") == "final_answer")):
            text = _visible(p.get("message"))
            if text:
                role = "user" if kind == "user_message" else "assistant"
                active[tid][2].append({"role": role, "text": text})
        elif kind == "item_completed" and tid in active:
            item = p.get("item") or {}
            role = item.get("type")
            if role == "UserMessage" or (role == "AgentMessage" and item.get("phase") == "final_answer"):
                text = _visible(item.get("content"))
                if text:
                    active[tid][1].append({"role": "user" if role == "UserMessage" else "assistant",
                                          "text": text})
        elif kind in ("task_complete", "turn_aborted"):
            if tid not in active:
                stats["incomplete"] += 1
                continue
            at, messages, fallback = active.pop(tid)
            # Some hosts emit both encodings of the same text. Prefer completed items.
            for role in ("user", "assistant"):
                if not any(m["role"] == role for m in messages):
                    messages.extend(m for m in fallback if m["role"] == role)
            messages.sort(key=lambda m: m["role"] != "user")
            yield session, tid, at, "ended" if kind == "task_complete" else "aborted", messages
    stats["incomplete"] += len(active)


def _claude(path, stats):
    active = None
    for row in _lines(path):
        if row.get("isSidechain") or row.get("isMeta"):
            continue
        msg = row.get("message") or {}
        if not isinstance(msg, dict):
            continue
        content = msg.get("content")
        if row.get("type") == "user":
            if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result"
                                                 for b in content):
                continue
            if active:
                stats["incomplete"] += 1
            active = None
            session = cj.safe_id(row.get("sessionId"), "session")
            tid = cj.safe_id(row.get("promptId") or row.get("uuid"), "turn")
            if not session or not tid:
                stats["incomplete"] += 1
                continue
            text = _visible(content)
            active = (session, tid, _time(row.get("timestamp")), [{"role": "user", "text": text}] if text else [])
        elif (row.get("type") == "assistant" and active and row.get("sessionId") == active[0]
              and msg.get("stop_reason") in ("end_turn", "stop_sequence")):
            session, tid, at, messages = active
            text = _visible(content)
            if text:
                messages.append({"role": "assistant", "text": text})
            yield session, tid, at, "ended", messages
            active = None
    stats["incomplete"] += int(active is not None)


def _scan(path, agent, host, profile, stats):
    reader = _codex if agent == "codex" else _claude
    for session, turn, at, state, messages in reader(path, stats):
        if any(cj._redact(value)[1] for value in (host, profile, session, turn)):
            raise cj.JournalError("unsafe session metadata")
        meta = dict(agent=agent, host_id=host, profile_id=profile, session_id=session, turn_id=turn,
                    occurred_at=at, state=state, visible_sha256=_digest(messages),
                    users=sum(m["role"] == "user" for m in messages),
                    answers=sum(m["role"] == "assistant" for m in messages))
        yield _digest(meta), meta, messages


def _file(root, folder, ref):
    if not re.fullmatch(r"[0-9a-f]{64}", ref):
        raise cj.JournalError("invalid turn reference")
    return root / folder / ref[:2] / (ref + ".json")


def _read(path, expected):
    value = json.loads(path.read_bytes())
    if _digest(value) != expected:
        raise cj.JournalError("turn content changed; verify against a trusted seal")
    return value


def read_index(root):
    return {p.stem: _read(p, p.stem) for p in sorted((root / "turns").glob("*/*.json"))}


def _append(path, value):
    if path.exists():
        if _read(path, _digest(value)) != value:
            raise cj.JournalError("turn conflict")
        return False
    cj._atomic_write(path, cj._json_bytes(value), overwrite=False)
    return True


def collect(root, path, agent, profile="", keep_visible=False, host=""):
    host = cj.safe_id(host or socket.gethostname(), "host")
    profile = cj.safe_id(profile, "profile")
    stats = dict(added=0, reused=0, incomplete=0, clips_added=0)
    # Finish parsing before writing. Never store file paths or raw transcripts.
    turns = [(ref, meta, messages if keep_visible else None)
             for ref, meta, messages in _scan(path, agent, host, profile, stats)]
    if not turns and not stats["incomplete"]:
        raise cj.JournalError("no supported turns in this source")
    cj.init_root(root)
    with cj.journal_lock(root):
        for ref, meta, messages in turns:
            created = _append(_file(root, "turns", ref), meta)
            stats["added" if created else "reused"] += 1
            if messages:
                stats["clips_added"] += _append(_file(root, "clips", ref), messages)
    stats["sessions"] = sorted({meta["session_id"] for _, meta, _ in turns})
    return stats


def replay(root, ref, path=None, agent="codex", host="", profile=""):
    saved = _file(root, "turns", ref)
    if saved.is_file():
        meta = _read(saved, ref)
        agent, host, profile = identity(meta)[:3]
    elif not path:
        raise cj.JournalError("no local index for this turn; supply --file or collect it first")
    if path:
        for digest, _, messages in _scan(path, agent, host or socket.gethostname(), profile,
                                        {"incomplete": 0}):
            if digest == ref:
                if not messages:
                    raise cj.JournalError("turn boundary only; no supported visible text")
                return dict(turn=ref, messages=messages, source="file")
        raise cj.JournalError("no exact match; source changed or wrong session")
    clip = _file(root, "clips", ref)
    if not clip.is_file():
        raise cj.JournalError("metadata only; supply --file with the original JSONL")
    return dict(turn=ref, messages=_read(clip, meta["visible_sha256"]), source="clip")


def search(root, args):
    term = args.find.strip()
    if not term or not 1 <= args.limit <= 50:
        raise cj.JournalError("provide a search term and a limit of 1..50")
    find = cj.keyword_finder(term, args.word)
    stats = {"incomplete": 0}
    profile = cj.safe_id(args.profile_id, "profile")
    host = cj.safe_id(args.host_id or socket.gethostname(), "host")
    if args.file:
        rows = _scan(args.file, args.agent, host, profile, stats)
    else:
        def saved():
            for ref, meta in read_index(root).items():
                if meta["host_id"] != host or meta["profile_id"] != profile or meta["agent"] != args.agent:
                    continue
                if _file(root, "clips", ref).is_file():
                    yield ref, meta, replay(root, ref)["messages"]
        rows = saved()
    hits = []
    for ref, meta, messages in rows:
        for m in messages:
            pos = find(m["text"])
            if pos >= 0:
                hits.append(dict(ref=ref, session=meta["session_id"], turn=meta["turn_id"],
                                 at=meta["occurred_at"], role=m["role"],
                                 excerpt=m["text"][max(0, pos - 50):pos + 110]))
                break
    hits.sort(key=lambda x: x["at"], reverse=True)
    return dict(stats, matched=len(hits), items=hits[:args.limit])
