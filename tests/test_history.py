"""Branching, revisions, source retention and external audit evidence."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import change_journal as cj


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "local journal"
        self.source = self.base / "sample.jsonl"
        self.seal = self.base / "prior.seal.json"

    def cli(self, *args, trace=False, fail=0, text=False):
        script = "trace_collect.py" if trace else "change_journal.py"
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="ascii")
        for key in ("CODEX_SESSION_ID", "CODEX_THREAD_ID", "CODEX_TURN_ID"):
            env.pop(key, None)
        out = subprocess.run([sys.executable, str(SCRIPTS / script), "--root", str(self.root), *args],
                             cwd=str(self.base), capture_output=True, env=env, timeout=30)
        self.assertEqual(out.returncode, fail, (out.stdout, out.stderr))
        data = (out.stderr if fail == 2 else out.stdout).decode("utf-8")
        return data if text else json.loads(data)

    def decision(self, title="Start", *args, fail=0):
        return self.cli("decide", "--work-id", "pass", "--summary", title, "--why", "No network",
                        *args, fail=fail)

    def log(self, *args):
        return self.cli("timeline", "--format", "json", *args)

    def test_fork_merge_and_resume_keep_old_bytes_and_actions(self):
        base = self.decision()
        head = base["event_id"]
        path = Path(base["event_path"])
        original = path.read_bytes()
        a = self.decision("Paper", "--parent", head)["event_id"]
        b = self.decision("Offline", "--parent", head)["event_id"]
        c = self.cli("record", "--parent", a, "--parent", b, "--actor", "qa", "--source", "semantic",
                     "--phase", "verified", "--summary", "Both tested", "--verification-status", "passed",
                     "--verification-ref", "fixture results", "--follow-up", "field check")
        self.assertEqual(c["work_id"], "pass")
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(self.cli("status")["pending"], 1)
        self.assertEqual(set(self.log("--event", head)["items"][0]["children"]), {a, b})
        lineage = self.log("--event", a)["items"]
        self.assertEqual([row["event_id"] for row in lineage], [head, a])
        merged = self.log("--event", c["event_id"])
        self.assertEqual(merged["matched"], 4)
        self.assertEqual(set(merged["items"][-1]["parents"]), {a, b})
        self.assertEqual(self.cli("show", head)["event"]["verification"]["status"], "not_run")
        self.assertEqual(self.log("--find", "NETWORK")["matched"], 3)
        self.assertEqual(self.log("--find", "paper")["matched"], 1)
        self.assertEqual(self.log("--work-id", "pass", "--limit", "1", "--offset", "1")["items"][0]["event_id"], b)
        self.assertIn("fork ", self.cli("timeline", "--work-id", "pass", text=True))
        self.cli("render")
        work = next((self.root / "views/by-work").glob("*.md")).read_text(encoding="utf-8")
        self.assertIn("No network", work)
        self.assertIn("决策与分支", work)

    def test_parents_are_in_retry_payload_and_never_close_actions(self):
        first = self.decision("one")["event_id"]
        other = self.decision("two")["event_id"]
        args = ("--parent", first, "--idempotency-key", "decision-x")
        created = self.decision("choose", *args)
        self.assertTrue(self.decision("choose", *args)["duplicate"])
        self.assertIn("conflict", self.decision("choose", "--parent", other, *args[2:], fail=2)["error"])
        self.assertEqual(self.log("--work-id", "pass")["matched"], 3)
        self.cli("record", "--parent", created["event_id"], "--actor", "qa", "--source", "semantic",
                 "--phase", "applied", "--summary", "retry", "--follow-up", "confirm")
        last = self.log("--work-id", "pass")["items"][-1]["event_id"]
        self.decision("new idea", "--parent", last)
        self.assertEqual(self.cli("status")["pending"], 1)

    def test_missing_wrong_or_duplicate_parents_refused(self):
        parent = self.decision()["event_id"]
        for flags in (("--profile-id", "other"), ("--host-id", "elsewhere"), ("--scope-id", "OTHER"),
                      ("--work-id", "different"), ("--parent", parent)):
            self.decision("x", "--parent", parent, *flags, fail=2)
        self.decision("x", "--parent", "missing", fail=2)
        self.decision("x", "--why", " ", fail=2)
        self.cli("decide", "--summary", "x", "--why", "y", fail=2)
        self.assertEqual(self.cli("status")["events"], 1)

    def test_modified_or_missing_parent_is_not_authentic_history(self):
        parent = self.decision()
        self.decision("child", "--parent", parent["event_id"])
        p = Path(parent["event_path"])
        data = json.loads(p.read_text(encoding="utf-8"))
        data["why"] = "revision"
        p.write_bytes(cj._json_bytes(data))
        self.assertFalse(self.cli("doctor", fail=1)["ok"])
        self.assertIn("changed parent", self.cli("timeline", "--work-id", "pass", fail=2)["error"])
        p.unlink()
        self.assertFalse(self.cli("doctor", fail=1)["ok"])

    def test_seal_distinguishes_appends_leaf_edits_and_deletion(self):
        original = self.decision()
        self.cli("seal", str(self.root / "seal"), fail=2)
        manifest = self.cli("seal", str(self.seal))
        self.cli("seal", str(self.seal), fail=2)
        self.decision("Later")
        receipt = self.cli("verify", str(self.seal))
        self.assertTrue(receipt["ok"])
        self.assertEqual(receipt["seal_sha256"], manifest["seal_sha256"])
        self.assertEqual(receipt["added"], 1)
        p = Path(original["event_path"])
        p.write_bytes(p.read_bytes() + b" ")
        self.assertEqual(len(self.cli("verify", str(self.seal), fail=1)["changed"]), 1)
        p.unlink()
        self.assertEqual(len(self.cli("verify", str(self.seal), fail=1)["missing"]), 1)

    def feed(self, rows):
        self.source.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    @staticmethod
    def codex(question="Can we work offline?"):
        def event(t, kind, **kw):
            return {"timestamp": "2025-04-04T03:00:00Z", "type": "event_msg",
                    "payload": dict(type=kind, turn_id=t, **kw)}

        def message(kind, text, phase=None):
            return event("t1", "item_completed", item={"type": kind, "phase": phase, "content": [
                {"type": "text" if kind == "UserMessage" else "Text", "text": text}]})

        return [{"type": "session_meta", "payload": {"id": "s1"}},
                event("t1", "task_started"), message("UserMessage", question),
                message("AgentMessage", "PRIVATE progress", "commentary"),
                message("Reasoning", "PRIVATE reasoning"), message("CommandExecution", "PRIVATE tool"),
                message("AgentMessage", "Yes. API_KEY=privateExampleValue", "final_answer"),
                event("t1", "task_complete"), event("t2", "task_started")]

    def ingest(self, *args, agent="codex", fail=0):
        return self.cli("collect", "--agent", agent, "--file", str(self.source), *args, trace=True, fail=fail)

    def test_only_exact_turn_joins_and_default_persists_no_text(self):
        self.feed(self.codex())
        self.assertEqual(self.ingest()["incomplete"], 1)
        self.assertEqual(self.ingest()["reused"], 1)
        self.assertEqual(self.cli("status")["events"], 0)
        self.decision("local", "--actor", "codex", "--session-id", "s1", "--turn-id", "t1")
        self.decision("other", "--actor", "codex", "--session-id", "s1", "--turn-id", "t1", "--profile-id", "work")
        self.decision("someone else", "--actor", "claude-code", "--session-id", "s1", "--turn-id", "t1")
        rows = self.log("--session-id", "s1")["items"]
        self.assertEqual([len(row["turns"]) for row in rows], [1, 0, 0])
        ref = rows[0]["turns"][0]
        self.assertNotIn("offline", next((self.root / "turns").rglob("*.json")).read_text(encoding="utf-8"))
        self.assertFalse((self.root / "clips").exists())
        self.cli("replay", ref, trace=True, fail=2)
        replay = self.cli("replay", ref, "--file", str(self.source), trace=True)
        self.assertEqual(len(replay["messages"]), 2)
        self.assertIn("offline", replay["messages"][0]["text"])
        self.assertNotIn("PRIVATE", str(replay))
        self.assertNotIn("privateExampleValue", str(replay))
        self.feed(self.codex("A different question"))
        self.cli("replay", ref, "--file", str(self.source), trace=True, fail=2)
        self.assertEqual(self.ingest()["added"], 1)
        self.assertEqual(len(self.log("--event", rows[0]["event_id"])["items"][0]["turns"]), 2)

    def test_visible_opt_in_survives_rotation_and_detects_corruption(self):
        self.feed(self.codex())
        self.ingest()
        self.assertEqual(self.ingest("--keep-visible")["clips_added"], 1)
        self.assertEqual(self.ingest("--keep-visible")["clips_added"], 0)
        self.source.unlink()
        found = self.cli("search", "--agent", "codex", "--find", "OFFLINE", trace=True)
        self.assertEqual(found["matched"], 1)
        ref = found["items"][0]["ref"]
        self.assertNotIn("PRIVATE", str(self.cli("replay", ref, trace=True)))
        file = next((self.root / "clips").rglob("*.json"))
        file.write_bytes(b"[]")
        self.cli("replay", ref, trace=True, fail=2)
        self.cli("replay", "../bad", trace=True, fail=2)

    def test_claude_only_visible_pair_and_no_tool_result(self):
        meta = {"sessionId": "sid", "timestamp": "2025-01-01T00:00:00Z"}
        self.feed([dict(meta, type="user", uuid="start", message={"content": "中文问题"}),
                   dict(meta, type="assistant", message={"content": [{"type": "thinking", "text": "private"}]}),
                   dict(meta, type="user", message={"content": [{"type": "tool_result", "content": "tool"}]}),
                   dict(meta, type="assistant", message={"stop_reason": "end_turn", "content": [{"type": "text", "text": "回答"}]})])
        self.ingest("--keep-visible", agent="claude-code")
        row = self.log("--session-id", "sid")["items"][0]
        self.assertEqual(row["turn_id"], "start")
        replay = self.cli("replay", row["turns"][0], trace=True)
        self.assertEqual([m["text"] for m in replay["messages"]], ["中文问题", "回答"])

    def test_current_codex_session_resolution_is_explicit(self):
        from unittest.mock import patch
        import trace_collect
        home = self.base / "codex"
        folder = home / "sessions/2026/03/01"
        folder.mkdir(parents=True)
        with patch.dict(os.environ, {"CODEX_HOME": str(home), "CODEX_THREAD_ID": "s1"}):
            with self.assertRaises(cj.JournalError):
                trace_collect.current_file()
            transcript = folder / "rollout-s1.jsonl"
            transcript.write_bytes(b"")
            self.assertEqual(trace_collect.current_file(), transcript)
            (folder / "duplicate-s1.jsonl").write_bytes(b"")
            with self.assertRaises(cj.JournalError):
                trace_collect.current_file()

    def test_hermes_decisions_have_parents_and_no_implicit_implementation(self):
        import hermes_adapter
        event = dict(profile_id="example", external_event_id="start", kind="decision",
                     summary="first", why="rationale", work_id="boarding")
        start = hermes_adapter.record_payload(event, self.root)
        second = dict(event, external_event_id="next", summary="follow-up", parents=[start["event_id"]])
        follow = hermes_adapter.record_payload(second, self.root)
        row = cj.show_event(self.root, follow["event_id"])["event"]
        self.assertEqual(row["phase"], "observed")
        self.assertIn(start["event_id"], row["parents"])
        with self.assertRaises(cj.JournalError):
            hermes_adapter.record_payload(dict(second, parents="invalid"), self.root)

    def test_incomplete_unsupported_and_aborted_turns(self):
        data = self.codex()
        self.feed(data)
        partial = self.ingest()
        self.assertEqual(partial["incomplete"], 1)
        data.append(dict(data[-1], payload={"type": "turn_aborted", "turn_id": "t2"}))
        self.feed(data)
        resumed = self.ingest()
        self.assertEqual((resumed["added"], resumed["reused"], resumed["incomplete"]), (1, 1, 0))
        rows = self.log("--session-id", "s1")["items"]
        self.assertEqual({x["state"] for x in rows}, {"ended", "aborted"})
        self.feed([{"type": "unknown"}])
        self.ingest(fail=2)

    def test_seal_covers_clips_and_turns(self):
        self.feed(self.codex())
        self.ingest("--keep-visible")
        manifest = self.cli("seal", str(self.seal))
        self.assertEqual(manifest["files"], 2)
        next((self.root / "turns").rglob("*.json")).unlink()
        next((self.root / "clips").rglob("*.json")).write_bytes(b"[]")
        checked = self.cli("verify", str(self.seal), fail=1)
        self.assertEqual((len(checked["changed"]), len(checked["missing"])), (1, 1))

    def test_quoted_values_removed_from_search_and_visible_clip(self):
        payload = json.dumps({"api_key": 'example" value to hide', "password": "two words"})
        self.feed(self.codex("find this " + payload))
        result = self.cli("search", "--agent", "codex", "--file", str(self.source),
                          "--find", "find this", trace=True)
        ref = result["items"][0]["ref"]
        direct = self.cli("replay", ref, "--file", str(self.source), trace=True)
        self.assertFalse(self.root.exists())
        self.ingest("--keep-visible")
        saved = self.cli("replay", ref, trace=True)
        self.assertEqual(saved["messages"], direct["messages"])
        for value in (result, direct, saved):
            self.assertNotIn("to hide", str(value))
            self.assertNotIn("two words", str(value))
            self.assertIn("[REDACTED]", str(value))

    def test_explicit_session_never_borrows_another_turn(self):
        from unittest.mock import patch
        with patch.dict(os.environ, {"CODEX_SESSION_ID": "another", "CODEX_TURN_ID": "t1"}):
            result = cj.record_event(self.root, actor="codex", source="semantic", phase="observed",
                                     session_id="s1", summary="no host link")
        self.assertEqual(cj.show_event(self.root, result["event_id"])["event"]["turn_id"], "")

    def test_visible_message_events_and_mixed_formats(self):
        rows = self.codex()
        def msg(kind, text):
            return dict(rows[1], payload=dict(type=kind, turn_id="t1",
                                              phase="final_answer", message=text))
        self.feed(rows[:2] + [msg("user_message", "hello"), msg("agent_message", "world")] + rows[-2:])
        self.ingest("--keep-visible")
        ref = self.log("--session-id", "s1")["items"][0]["turns"][0]
        messages = self.cli("replay", ref, trace=True)["messages"]
        self.assertEqual([m["text"] for m in messages], ["hello", "world"])
        self.feed(rows[:2] + [msg("agent_message", "duplicate")] + rows[2:])
        self.ingest("--keep-visible")
        self.assertEqual(self.cli("search", "--agent", "codex", "--find", "duplicate", trace=True)["matched"], 0)

    def test_word_query_keeps_mixed_script_matches_and_preserves_substring_mode(self):
        self.decision("commit limit submit")
        self.decision("采用MIT协议")
        self.decision("mit-licensed")
        self.decision("MIT2 and pre_MIT")
        self.assertEqual(self.log("--find", "MIT")["matched"], 4)
        exact = self.log("--find", "MIT", "--word")
        self.assertEqual([e["summary"] for e in exact["items"]], ["采用MIT协议", "mit-licensed"])
        self.cli("timeline", "--word", "--work-id", "pass", fail=2)

    def test_word_search_in_original_and_retained_text_uses_the_matching_excerpt(self):
        self.feed(self.codex("commit " * 45 + "从MIT开始"))
        query = ("search", "--agent", "codex", "--find", "mit", "--word")
        live = self.cli(*query, "--file", str(self.source), trace=True)
        self.assertEqual(live["matched"], 1)
        self.assertIn("从MIT开始", live["items"][0]["excerpt"])
        self.ingest("--keep-visible")
        saved = self.cli(*query, trace=True)
        self.assertEqual(saved["items"], live["items"])
        self.assertEqual((live["incomplete"], saved["incomplete"]), (1, 0))
        self.feed(self.codex("limit + submitted"))
        self.assertEqual(self.cli(*query, "--file", str(self.source), trace=True)["matched"], 0)
        self.feed(self.codex("We used C++ twice"))
        self.assertEqual(self.cli(*query[:-2], "C++", "--word", "--file", str(self.source),
                                  trace=True)["matched"], 1)

    def test_search_is_read_only_and_malformed_import_fails_before_writing(self):
        self.feed(self.codex())
        self.assertEqual(self.cli("search", "--agent", "codex", "--file", str(self.source),
                                  "--find", "offline", trace=True)["matched"], 1)
        self.assertFalse(self.root.exists())
        with self.source.open("ab") as f:
            f.write(b"{")
        self.ingest("--keep-visible", fail=2)
        self.assertFalse(self.root.exists())


if __name__ == "__main__":
    unittest.main()
