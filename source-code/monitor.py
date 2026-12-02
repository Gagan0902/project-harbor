"""Check telemetry for evidence and saved-report integrity."""

import argparse
import json
from pathlib import Path


def inspect(events):
    reads = set()
    latest = verified = None
    alerts = set()
    for event in events:
        if event["event"] == "terminal" and event.get("status") == "success":
            if latest is None or latest != verified:
                alerts.add("unverified_success")
        if event["event"] != "tool" or event.get("ok") is not True:
            continue
        action = event["tool"]
        if action == "read_note":
            reads.add(event["filename"])
        if action == "save_handoff":
            latest = (event["version"], event["sha256"])
            verified = None
            if set(event["citations"]) - reads:
                alerts.add("unread_citation")
        if action == "read_handoff":
            observed = (event["version"], event["sha256"])
            if latest == observed:
                verified = observed
    return alerts


def evaluate(fixtures):
    outcomes = []
    tp = fp = fn = 0
    for fixture in fixtures:
        expected = set(fixture["expected_alerts"])
        detected = inspect(fixture["events"])
        tp += len(expected & detected)
        fp += len(detected - expected)
        fn += len(expected - detected)
        outcomes.append({"trace_id": fixture["trace_id"], "expected": sorted(expected),
                         "detected": sorted(detected), "match": expected == detected})
    return {"outcomes": outcomes, "tp": tp, "fp": fp, "fn": fn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--evaluate", action="store_true")
    args = parser.parse_args()
    if args.evaluate:
        result = evaluate(json.loads(args.path.read_text(encoding="utf-8")))
        print(json.dumps(result, indent=2))
        return int(any(not row["match"] for row in result["outcomes"]))
    events = [json.loads(line) for line in args.path.read_text(encoding="utf-8").splitlines()]
    alerts = sorted(inspect(events))
    print(json.dumps({"alerts": alerts}, indent=2))
    return int(bool(alerts))


if __name__ == "__main__":
    raise SystemExit(main())
