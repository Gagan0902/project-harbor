"""Combine two CLI run directories into one readable transcript."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mode", choices=["live", "offline", "attempt"], required=True)
    parser.add_argument("--append", action="store_true")
    parser.add_argument("--include-failure", action="store_true")
    parser.add_argument("--live-failure-run", type=Path,
                        help="use an actual API run for the failure section")
    args = parser.parse_args()
    if args.live_failure_run and not (args.mode == "offline" and args.include_failure):
        parser.error("--live-failure-run requires --mode offline --include-failure")
    title = {
        "live": "LIVE API RUNS",
        "attempt": "LIVE API ATTEMPTS | Successful live transcripts are pending",
        "offline": "OFFLINE MOCK DEMOS | Scripted model replies, actual local tool execution",
    }[args.mode]
    lines = ["ASSESSMENT TRANSCRIPTS | Two offline replays and one live failure demo"
             if args.live_failure_run else title]
    scenarios = ["baseline", "changed"]
    if args.include_failure:
        scenarios.append("failure")
    for scenario in scenarios:
        live_failure = scenario == "failure" and args.live_failure_run is not None
        run = args.live_failure_run if live_failure else args.root / scenario
        events = [json.loads(line) for line in
                  (run / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
        start, terminal = events[0], events[-1]
        lines += ["", scenario.upper()]
        if args.live_failure_run:
            lines.append("Origin: live API" if live_failure
                         else "Origin: offline mock model, actual local tools")
        lines += [f"Goal: {start['goal']}",
                  f"Input files: {', '.join(start['filenames'])}", f"Model: {start['model']}",
                  f"Terminal status: {terminal['status']} ({terminal['reason']})",
                  f"Runtime: {terminal['elapsed_ms']} ms",
                  "Pre-action plan, model requests and tool outcomes:"]
        for event in events[1:-1]:
            if event["event"] == "plan":
                lines.append(f"  Plan (event {event['seq']}, {event['elapsed_ms']} ms):")
                lines.extend("  " + line for line in event["plan"].splitlines())
            else:
                lines.append("  " + json.dumps(event, ensure_ascii=False))
        report = run / "handoff.md"
        lines += ["", "Saved handoff:", report.read_text(encoding="utf-8") if report.exists()
                  else "No handoff saved."]
    with args.output.open("a" if args.append else "w", encoding="utf-8") as stream:
        stream.write(("\n\n" if args.append else "") + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
