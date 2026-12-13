"""Build a fictional fork and merge in a disposable journal, with no host hooks or model calls."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def example(root):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CODEX_")}

    def run(*args, trace=False, text=False):
        script = "trace_collect.py" if trace else "change_journal.py"
        result = subprocess.check_output([sys.executable, "-B", str(SCRIPTS / script), "--root",
                                          str(root), *args], env=env, cwd=root.parent)
        return result.decode("utf-8") if text else json.loads(result)

    def event(kind, **kwargs):
        return {"timestamp": "2026-03-01T08:00:00Z", "type": "event_msg",
                "payload": dict(type=kind, turn_id="pier-1", **kwargs)}

    sample = [
        {"type": "session_meta", "payload": {"id": "ferry"}},
        event("task_started"),
        event("item_completed", item={"type": "UserMessage", "content": [
            {"type": "text", "text": "How will we board passengers if the pier loses signal?"}]}),
        event("item_completed", item={"type": "AgentMessage", "phase": "final_answer",
                                      "content": [{"type": "Text", "text": "Compare both paths offline."}]}),
        event("task_complete"),
    ]
    source = root.parent / "fictional.jsonl"
    source.write_text("".join(json.dumps(row) + "\n" for row in sample), encoding="utf-8")
    run("collect", "--file", str(source), "--agent", "codex", "--host-id", "demo", trace=True)
    common = ("--work-id", "boarding", "--host-id", "demo", "--actor", "codex")
    first = run("decide", *common, "--summary", "Keep boarding open", "--why",
                "The pier loses signal.", "--session-id", "ferry", "--turn-id", "pier-1")["event_id"]
    a = run("decide", *common, "--parent", first, "--summary", "Check online",
            "--why", "Only the server knows about last-minute cancellations.")["event_id"]
    b = run("decide", *common, "--parent", first, "--summary", "Check offline",
            "--why", "A signed pass can be checked without a connection.")["event_id"]
    tip = run("decide", *common, "--summary", "Verify locally, reconcile later",
              "--why", "Keep the line moving. Check cancellations when the connection returns.",
              "--parent", a, "--parent", b)["event_id"]
    graph = run("timeline", "--event", tip, "--format", "json")
    ref = next(row for row in graph["items"] if row["event_id"] == first)["turns"][0]
    original = run("replay", ref, "--file", str(source), trace=True)
    print("Fictional example | temporary data | no real boarding system")
    sys.stdout.flush()
    sys.stdout.buffer.write(run("timeline", "--event", tip, text=True).encode("utf-8"))
    print("Original question:", original["messages"][0]["text"])
    if len(graph["items"]) != 4:
        raise RuntimeError("incomplete example")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        example(Path(folder) / "journal")
