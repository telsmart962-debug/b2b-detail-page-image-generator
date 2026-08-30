# B2B Detail Page Image Generator

A reusable Codex skill for producing exactly six premium desktop B2B product-detail images with `gpt-image-2`.

The workflow is designed to reduce buyer decision cost. It combines product-identity-controlled image generation, verified specifications, localized application scenes, sourced market context, procurement questions, brand-safe typography, and desktop readability checks.

## Output

- Exactly 6 visually distinct numbered PNG images
- Exact `1536 x 1024` resolution and 3:2 aspect ratio
- No image larger than `5,000,000` bytes
- Product identity preserved across six genuinely different broad views and camera positions
- Bold, desktop-readable English typography
- Rally Riders brand colors and supplied logo assets
- A clean delivery folder containing only the six final images; prompts, evidence notes, state, sidecars, raw visuals, and rejected files stay under a separate `_work` root
- A 30-minute healthy-provider workflow budget: 3 minutes scope lock, 24 minutes resumable generation, and 3 minutes rendering plus QA
- One shared `_work/workflow-clock.json` enforced by generation, rendering, and final validation

## Required Inputs

1. Three to five high-resolution photos of the same product or model
2. A specification table or structured parameter list
3. Project date or market-data cutoff date
4. One target country or market

Design examples may be supplied as style references, but their text, products, logos, people, claims, and market assumptions are not copied.

## Install

### Paste into Codex (recommended)

Copy the entire message below into a new Codex chat on the other device. No terminal command is required:

```text
请使用 $skill-installer 从以下公开 GitHub 仓库安装 Codex Skill。Skill 位于仓库根目录（path 为 .），安装名称请固定为 b2b-detail-page-images：
https://github.com/telsmart962-debug/b2b-detail-page-image-generator

安装完成后请检查 requirements.txt；如果当前 Python 运行时无法导入 Pillow，请安装其中的依赖。然后检查 SKILL.md 是否可读取，并告诉我它将在下一轮对话中可用。下一轮我会用 $b2b-detail-page-images 调用它；如果没有自动出现，请提示我重启 Codex。不要向我索要或在对话中输出 API 密钥。
```

API credentials are not included. Each teammate must configure any required image-provider key only on their own device and must not paste it into a shared prompt or commit it to this repository.

### Manual fallback

Clone this repository into the Codex skills directory:

```powershell
$codexHome = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME ".codex" }
git clone https://github.com/telsmart962-debug/b2b-detail-page-image-generator.git `
  (Join-Path $codexHome "skills\b2b-detail-page-images")

python -m pip install -r `
  (Join-Path $codexHome "skills\b2b-detail-page-images\requirements.txt")
```

Codex normally detects the installed skill automatically. It is invoked as `$b2b-detail-page-images`; restart Codex only if it does not appear on the next turn.

## Example Request

```text
Use $b2b-detail-page-images to turn my product photos, specification sheet,
project date, and target market into six premium 3:2 B2B detail-page images.
Use the transparent Rally Riders logo and keep all unsupported claims out.
```

## Workflow

1. Start the shared 30-minute workflow clock, then parse the specification source and create an evidence-aware fact sheet.
2. Research current target-market signals from primary or official sources.
3. Plan six buyer questions, six meaningfully different art directions, and six unique broad product-facing angles.
4. Generate one high-quality `gpt-image-2` visual per page with a fair first-pass queue and a 24-minute remote cutoff.
5. Add exact typography and the real logo locally as successful visuals arrive.
6. Inspect each full-size image and a desktop-width product-page preview; do not create a collage or mobile preview.
7. Run `scripts/validate_package.py` on the clean delivery folder before delivery.

Generation jobs can be frozen into a six-job manifest and run with `scripts/run_image_batch.py`. The runner requires all six canonical `vehicle_angle` families and all six canonical `camera_position` slots, injects both into the actual Image-2 request, gives every page a first attempt before retrying failures, uses a conservative two-job queue, stops new calls at the 24-minute cutoff, and preserves checkpoints, atomic downloads, input fingerprints, and resume behavior under `_work`. This keeps `gpt-image-2`, high quality, and `1536 x 1024` unchanged while avoiding the need to restart successful pages after a connection interruption.

## Repository Structure

```text
SKILL.md                         Core Codex skill instructions
agents/openai.yaml               Skill interface metadata
assets/                          Rally Riders logo and brand assets
references/content-architecture.md
references/rendering-and-qa.md
references/page-spec.example.json
references/generation-reliability.md
references/batch-manifest.example.json
requirements.txt                    Python runtime dependency
scripts/render_editorial_page.py
scripts/final_image.py
scripts/render_detail_page.py       Legacy explicit-use panel renderer
scripts/run_image_batch.py
scripts/validate_package.py
scripts/workflow_clock.py
tests/test_run_image_batch.py
tests/test_final_delivery.py
tests/test_workflow_clock.py
```

## Claim Safety

- Never invent product specifications, certifications, test results, commercial terms, market size, or growth rates.
- Application scenes illustrate plausible fit; they do not prove payload, range, road legality, gradeability, or local approval.
- Treat market statistics as context, not as a product-sales forecast.
- Keep missing facts visible as buyer questions instead of hiding uncertainty.

## API Key Safety

No API key is included in this repository. Keep keys in a local `.env` file or another secret store, and configure only an image-provider endpoint your organization trusts. Never place a key in prompts, page specifications, generated images, source records, commits, or browser-side code.

## Validation

```powershell
python scripts/validate_package.py <final-project-folder> `
  --workflow-clock <work-root>/workflow-clock.json
```

The validator requires exactly six unique PNGs numbered `01` through `06`, each at `1536 x 1024`, each at or below `5,000,000` bytes, with no other file or subfolder in the delivery folder.
