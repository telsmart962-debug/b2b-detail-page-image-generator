# Reliable Image-2 Batch Generation

Use this mode only when the user has explicitly selected an OpenAI-compatible relay and its documented image endpoint is required.

## Performance contract

- Keep `gpt-image-2`, `1536x1024`, high quality, PNG, and one distinct prompt per page.
- Start one shared clock with `python scripts/workflow_clock.py start --clock <work-root>/workflow-clock.json`. Pass it to the runner, every renderer, and final validator. Reserve at most 3 minutes for scope lock, 24 minutes for remote generation, and 3 minutes for local rendering, desktop QA, byte checks, and validation. The validator refuses an expired batch, so the workflow cannot claim a late six-image delivery; six successful images still require a healthy provider and network.
- Default to two concurrent generation jobs and allow at most three. Increase to three only when the selected provider has already passed a measured batch without throttling or instability.
- Freeze exactly six prompts, identity references, and `_work` output paths before starting the queue. Assign each canonical `vehicle_angle` exactly once: `front-left-three-quarter`, `true-right-side`, `head-on`, `rear-right-three-quarter`, `true-rear`, and `rear-left-three-quarter`. Assign each canonical `camera_position` exactly once: `eye-level-wide`, `low-tracking`, `low-symmetric`, `elevated-documentary`, `telephoto-compression`, and `low-wide-environmental`. The runner rejects any other value, repeat, or job count before a network call, fingerprints both fields, and appends both as non-negotiable instructions to the actual Image-2 prompt.
- Give every incomplete job one first attempt before scheduling any retry. A retryable failure returns to the queue tail and never sleeps inside a worker, so slow pages cannot starve pages that have not been attempted.
- Resume-pending downloads enter the same fair queue instead of running serially before it. Valid pending URLs download without a paid generation call; expired URLs fall through to a fresh request in that job's slot.
- Use at most two generation attempts per job in one run. A later resume run supplies the next attempt while reusing every valid success.
- Cap remote `Retry-After` delays at 30 seconds. Never launch a new generation attempt after the 24-minute cutoff, and cap every process timeout to the exact remaining budget.
- Keep raw `output_path` values under the manifest's work directory. Download attempts use a separate three-attempt budget with a maximum 90-second timeout per attempt.
- Freeze page specs and final copy while the visual queue runs. Render each successful visual as soon as it is available; do not wait for all six remote calls before deterministic local work.
- Prioritize the identity reference that best supports the assigned `vehicle_angle` first in each job's reference list. This reduces correction cycles caused by the same convenient view dominating all six outputs.
- Do not generate drafts, extra variants, contact sheets, mobile previews, or decorative previews. Spend additional Image-2 calls only on a page that fails product identity, angle, or visual QA.

## Resume contract

Use `scripts/run_image_batch.py` with a JSON manifest shaped like [batch-manifest.example.json](batch-manifest.example.json).

The runner must be safe to rerun after a terminal or connection interruption:

- every successful page and its fingerprint sidecar are written atomically;
- every state transition is checkpointed without secrets;
- a valid existing `1536x1024` PNG is reused rather than regenerated;
- only missing, invalid, or failed jobs are submitted again;
- transient curl failures, timeouts, HTTP `408`, `409`, `425`, `429`, and `5xx` responses receive bounded exponential retries;
- non-transient authentication, permission, request-shape, and policy errors stop that job promptly instead of consuming repeated paid calls.
- a valid pending URL resumes without a paid generation call; an expired or rejected pending URL is removed so the job can request a fresh image within the remaining budget;
- raw visuals, sidecars, pending URLs, state, response metadata, and rejected outputs remain under `_work`; only locally rendered final pages may enter the delivery folder.

The API key may come from the process environment or a local `.env` file. Never put it in the manifest, prompts, checkpoints, logs, filenames, evidence notes, or images.

## Run

```powershell
python scripts/run_image_batch.py `
  --manifest path/to/batch-manifest.json `
  --workflow-clock path/to/workflow-clock.json `
  --env-file path/to/.env `
  --concurrency 2 `
  --time-budget-minutes 24
```

To resume within an active window, rerun the same command. When the shared clock has expired, run `workflow_clock.py start` again first; it opens a new 30-minute window while the batch runner reuses all fingerprint-matched successes. The consolidated state file is written next to the manifest with the suffix `.state.json`; successful raw outputs receive a sibling `.image2.json` fingerprint sidecar under `_work`. Use `--rerun 03` only when intentionally replacing a successful or stale page.

Inspect the six individual visual layers against the frozen angle matrix. Regenerate only a failed concept or repeated angle. Apply exact copy and the real logo locally with `render_editorial_page.py`, write the numbered PNGs to the clean delivery folder, and run `validate_package.py` last.
