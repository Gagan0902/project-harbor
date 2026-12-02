"""Replay test-only model replies through the real filesystem and agent loop."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harbor import run_agent
from demos.make_failure_notes import make_failure_notes
from monitor import inspect

GOAL = ("Prepare a handoff for the next engineer covering what shipped, rollout "
        "blockers, conflicting QA updates, and decisions that need an owner.")
SHIPPED = "CSV export shipped to production for pilot users [source: release.md]."
ROLLOUT = ("The wider rollout decision is open. The owner and expansion date are "
           "undocumented [source: rollout.md].")
BASE_QA = "The pilot smoke test passed on December 1 [source: qa.md]."
GAP = "The oversized qa-diagnostics.md could not be read. Its contents remain unverified."
CHANGED_QA = ("The December 1 smoke test passed [source: qa.md]. The December 2 "
              "rerun failed when a blank field shifted CSV values into wrong columns "
              "[source: qa-follow-up.md]. QA has not reconciled the results. "
              "The investigation leaves wider rollout readiness unresolved "
              "[source: qa-follow-up.md].")


def scripted_completion(scenario):
    findings = CHANGED_QA if scenario == "changed" else BASE_QA
    markdown = f"# CSV export handoff\n\n{SHIPPED}\n\n{findings}\n\n{ROLLOUT}\n"
    steps = [("list_notes", {}), ("read_note", {"filename": "release.md"}),
             ("read_note", {"filename": "qa.md"}),
             ("read_note", {"filename": "rollout.md"})]
    if scenario == "changed":
        steps.append(("read_note", {"filename": "qa-follow-up.md"}))
    if scenario == "failure":
        steps.insert(0, ("read_note", {"filename": "qa-diagnostics.md"}))
        markdown += f"\n{GAP}\n"
    steps.extend([("save_handoff", {"markdown": markdown}), ("read_handoff", {})])
    calls = iter(enumerate(steps))

    def complete(_model, _key, messages, *, planning=False):
        if planning:
            return {"finish_reason": "stop", "message": {
                "content": "1. Find and read relevant notes.\n2. Save and verify the handoff."}}
        if messages[-1]["role"] == "tool":
            result = json.loads(messages[-1]["content"])
            if scenario == "failure" and messages[-1]["tool_call_id"] == "0":
                assert result["error"] == "note exceeds the byte limit"
            else:
                assert "error" not in result
        step = next(calls, None)
        if step is None:
            return {"finish_reason": "stop", "message": {"content": "Saved and verified."}}
        index, (name, args) = step
        return {"finish_reason": "tool_calls", "message": {"tool_calls": [
            {"id": str(index), "type": "function",
             "function": {"name": name, "arguments": json.dumps(args)}}]}}

    return complete


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    args.destination.mkdir()
    for scenario in ("baseline", "changed", "failure"):
        run = args.destination / scenario
        notes = ROOT / "demos" / scenario
        if scenario == "failure":
            notes = args.destination / "failure-input"
            make_failure_notes(notes)
        code = run_agent(notes, run, GOAL,
                         "offline-scripted-fixture", "test-placeholder",
                         complete=scripted_completion(scenario))
        assert code == 0
        events = [json.loads(line) for line in
                  (run / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
        assert not inspect(events)
        assert events[-1]["status"] == "success"
        assert events[2]["event"] == "plan" and events[2]["plan"]
        assert all(event["event"] != "tool" for event in events[:3])
        report = (run / "handoff.md").read_text(encoding="utf-8")
        assert SHIPPED in report and ROLLOUT in report
        assert (CHANGED_QA if scenario == "changed" else BASE_QA) in report
        if scenario == "failure":
            assert GAP in report


if __name__ == "__main__":
    main()
