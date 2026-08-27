# Reliable Image-2 Batch Generation

Use this mode only when the user has explicitly selected an OpenAI-compatible relay and its documented image endpoint is required.

## Performance contract

- Keep `gpt-image-2`, `1536x1024`, high quality, PNG, and one distinct prompt per page.
- Treat 30 minutes as the normal six-page target under healthy provider and network conditions, not as a reason to lower quality or omit research, copy, or QA.
- Default to two concurrent generation jobs. Increase concurrency only when the provider explicitly supports it and a measured run shows no extra throttling or instability.
- Freeze all six prompts, identity references, and output paths before starting the queue. This lets the first pass run without serial planning pauses.
- Do not generate drafts, extra variants, contact sheets, or decorative previews by default. Spend additional Image-2 calls only on pages that fail visual QA.

## Resume contract

Use `scripts/run_image_batch.py` with a JSON manifest shaped like [batch-manifest.example.json](batch-manifest.example.json).

The runner must be safe to rerun after a terminal or connection interruption:

- every successful page and its fingerprint sidecar are written atomically;
- every state transition is checkpointed without secrets;
- a valid existing `1536x1024` PNG is reused rather than regenerated;
- only missing, invalid, or failed jobs are submitted again;
- transient curl failures, timeouts, HTTP `408`, `409`, `425`, `429`, and `5xx` responses receive bounded exponential retries;
- non-transient authentication, permission, request-shape, and policy errors stop that job promptly instead of consuming repeated paid calls.

The API key may come from the process environment or a local `.env` file. Never put it in the manifest, prompts, checkpoints, logs, filenames, or `sources.md`.

## Run

```powershell
python scripts/run_image_batch.py `
  --manifest path/to/batch-manifest.json `
  --env-file path/to/.env `
  --concurrency 2 `
  --time-budget-minutes 24
```

Rerun the same command to resume. The consolidated state file is written next to the manifest with the suffix `.state.json`; successful outputs receive a sibling `.image2.json` fingerprint sidecar. Use `--rerun 03` only when intentionally replacing a successful or stale page.

After generation, visually inspect the six individual visual layers. Regenerate only failed concepts. Then apply exact copy and the real logo locally with `render_editorial_page.py`.
