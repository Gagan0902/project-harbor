# Project Harbor

Project Harbor is a Python CLI that turns a folder of project notes and a natural-language goal into a source-cited Markdown handoff. Before tools are available, the model writes a short user-facing action plan. The CLI prints and records that plan. The model then chooses which files to read and how to synthesize them. The CLI executes its tool calls and returns the results until the model finishes or the run reaches a limit.

## Setup

Install Python 3.12 or later and extract the ZIP into a clean directory. Open PowerShell in that directory. The agent and offline evaluation use the standard library and require no package installation. Live runs require outbound HTTPS to Gemini and a valid Gemini API key. Only send notes you are authorized to share with the provider.

```powershell
python --version
Copy-Item .env.example .env
notepad .env
```

If `.env` already exists next to `harbor.py`, open it directly and enter your key after `GEMINI_API_KEY=`. A populated value in `.env` takes precedence over an existing shell variable. You can also configure the key through the `GEMINI_API_KEY` environment variable. The local file is ignored by Git and excluded from the source ZIP.

Set `HARBOR_MODEL` in `.env` or in your shell to select a tool-capable model available to your account. The `--model` flag takes precedence. The live demos use the default model, `gemini-3.5-flash-lite`, through [Gemini's Chat Completions compatibility API](https://aistudio.google.com/docs/openai). The key is sent as an HTTPS authorization header. The CLI does not print the key or record it in traces.

## Run the three live demos

```powershell
$goalText = 'Prepare a handoff for the next engineer covering what shipped, rollout blockers, conflicting QA updates, and decisions that need an owner.'
$runRoot = Join-Path runs (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
New-Item -ItemType Directory -Path $runRoot -Force | Out-Null
python harbor.py --goal $goalText --notes demos/baseline --run (Join-Path $runRoot baseline)
python harbor.py --goal $goalText --notes demos/changed --run (Join-Path $runRoot changed)
$failureGoal = "$goalText First attempt to read qa-diagnostics.md, then continue with the other notes if it is unavailable. State the evidence gap in the handoff."
$failureNotes = Join-Path $runRoot failure-input
python demos/make_failure_notes.py $failureNotes
python harbor.py --goal $failureGoal --notes $failureNotes --run (Join-Path $runRoot failure)
python monitor.py (Join-Path $runRoot baseline/trace.jsonl)
python monitor.py (Join-Path $runRoot changed/trace.jsonl)
python monitor.py (Join-Path $runRoot failure/trace.jsonl)
python tests/make_logs.py $runRoot sample-run-logs.txt --mode live --include-failure
```

Compare the `handoff.md` files with their source notes. The baseline should report the shipped pilot export, passing QA and ownerless wider rollout. The changed case should report the unresolved test conflict and cite both QA notes. The failure case attempts to read a generated note above the byte limit. Check that the read fails, the agent continues with available evidence, and the report documents the gap. Review `trace.jsonl` for the pre-action plan and actual tool sequence before using the combined transcript.

## Reproduce the offline evaluation

```powershell
python monitor.py tests/labeled-traces.json --evaluate
$offlineRoot = 'offline-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
python tests/offline_demo.py $offlineRoot
python tests/make_logs.py $offlineRoot sample-run-logs.txt --mode offline --include-failure
```

`tests/labeled-traces.json` is the machine-readable set of synthetic, pre-labeled traces. The offline demo uses scripted model replies in the test harness and exercises real filesystem and logging operations. A zero monitor evaluation exit code indicates that every expected alert set matched. JSON `null` represents undefined precision or recall.

The submitted transcript contains two offline replays and one live failure run. In that live run Gemini continued with available notes after the oversized-note error, then returned HTTP 429 before the handoff could be saved. The offline tests separately check successful completion after the same local read failure.

## Run status and boundaries

The run directory must be new, its parent must exist, and it must sit outside the notes directory. Use flat, UTF-8 Markdown or text notes and keep both directories under your control during a run. The tool exposes up to 100 eligible files, rejects links and out-of-inventory reads, limits reads to 16 KiB and reports to 24,000 bytes, and writes through an atomic replacement. Limits are 12 model requests, 24 tool calls, and a 30-second network timeout per request. The model receives full text for the notes it reads. Logs hold the goal, filenames, tool outcomes, citations, file digests and timings. Private reasoning and note bodies are omitted.

The final line of `trace.jsonl` records `success`, `incomplete`, or `failed`. Success requires a normal model stop after a successful byte-verified read-back of the latest report and prior reads of its declared sources. Incomplete runs can leave a draft without these guarantees. API and runtime errors produce failed runs when the trace remains writable. The CLI exits nonzero on incomplete or failed runs.

- `unread_citation` means a successful save declares a source without a prior successful read of that filename.
- `unverified_success` means a success event lacks a matching successful read-back after the latest successful save.

Both alerts concern telemetry integrity. Reviewers must compare claims with the actual documents to assess factual support. The monitor assumes complete, ordered and trustworthy events.

## Submission files

The accompanying `outputs/` folder contains the source ZIP, the PNG architecture diagram, one combined TXT demo transcript, the labeled JSON trace upload, the monitoring PDF and the written form answers. The source ZIP contains the CLI, monitor, demo notes, labeled fixtures and reproduction scripts. The commands above regenerate handoffs and JSONL traces in their selected run directories and write a combined transcript to the current directory.
