# B2B Detail Page Image Generator

A reusable Codex skill for producing a premium 5-6 image B2B product-detail sequence with `gpt-image-2`.

The workflow is designed to reduce buyer decision cost. It combines product-identity-controlled image generation, verified specifications, localized application scenes, sourced market context, procurement questions, brand-safe typography, and mobile readability checks.

## Output

- 5 or 6 visually distinct product-detail images
- Exact `1536 x 1024` resolution and 3:2 aspect ratio
- Product identity preserved across different scenes and camera directions
- Bold, mobile-readable English typography
- Rally Riders brand colors and supplied logo assets
- A `sources.md` record covering claims, evidence gaps, market sources, model, provider, and prompt paths
- Foldered PNG delivery with package validation

## Runtime modes

Pick a mode before generation. Do not restart a `full` run when the user is iterating.

| Mode | When | Expected path |
|---|---|---|
| `full` | New product and new market | Fact sheet, six theses, market research in parallel with a six-page Image-2 wave |
| `variant` | Same market and same six-page architecture; new size, model, or photos | Reuse theses, page-specs, and market sources; regenerate visuals only |
| `overlay` | Visuals already exist; logo, copy, or language change | No Image-2; batch-render over existing `1536x1024` visuals |

After the Image-2 channel probe succeeds, all six production calls go out in one parallel batch. QA is one contact sheet plus one 390 px strip, not six separate inspections.

Run the skill at normal reasoning effort. Extra-high reasoning serializes thinking and does not make Image-2 faster.

## Required Inputs

1. Three to five high-resolution photos of the same product or model
2. A specification table or structured parameter list
3. Project date or market-data cutoff date
4. One target country or market

Design examples may be supplied as style references, but their text, products, logos, people, claims, and market assumptions are not copied.

## Install

Clone this repository into the Codex skills directory:

```powershell
git clone https://github.com/telsmart962-debug/b2b-detail-page-image-generator.git `
  "$env:CODEX_HOME\skills\b2b-detail-page-images"
```

Restart Codex after installation. The skill is invoked as `$b2b-detail-page-images`.

Python overlay scripts need Pillow:

```powershell
pip install -r requirements.txt
```

## Example Request

```text
Use $b2b-detail-page-images to turn my product photos, specification sheet,
project date, and target market into six premium 3:2 B2B detail-page images.
Use the transparent Rally Riders logo and keep all unsupported claims out.
```

Same market, new size:

```text
Variant of the previous Africa set. Same six-page structure and market
sources. Swap in the 1.5 m product photos and keep the transparent logo.
```

Logo only:

```text
Overlay only: keep the current visuals and switch to the transparent logo.
```

## Workflow

1. Choose `full`, `variant`, or `overlay`.
2. For `full`, parse specifications and write six art directions. Start market research in parallel with generation, not before it.
3. Probe Image-2 once, then generate all six `gpt-image-2` visuals in one parallel wave.
4. Batch-render typography and the real logo.
5. Inspect `contact-sheet.png` and `contact-sheet-390.png`.
6. Run `scripts/validate_package.py` before delivery.

## Repository Structure

```text
SKILL.md                         Core Codex skill instructions
agents/openai.yaml               Skill interface metadata
assets/                          Rally Riders logo and brand assets
references/content-architecture.md
references/rendering-and-qa.md
references/page-spec.example.json
scripts/render_editorial_page.py
scripts/render_editorial_batch.py
scripts/make_contact_sheet.py
scripts/render_detail_page.py
scripts/validate_package.py
```

## Claim Safety

- Never invent product specifications, certifications, test results, commercial terms, market size, or growth rates.
- Application scenes illustrate plausible fit; they do not prove payload, range, road legality, gradeability, or local approval.
- Treat market statistics as context, not as a product-sales forecast.
- Keep missing facts visible as buyer questions instead of hiding uncertainty.

## API Key Safety

No API key is included in this repository. Keep keys in a local `.env` file or another secret store. Never place a key in prompts, page specifications, generated images, source records, commits, or browser-side code.

## Validation

```powershell
python scripts/render_editorial_batch.py --specs page-specs --visuals visuals --logo assets/rally-riders-logo-transparent.png --out-dir <final-project-folder>
python scripts/make_contact_sheet.py <final-project-folder>
python scripts/validate_package.py <final-project-folder>
```

The validator requires 5-6 unique PNGs named `01_` through `06_` at `1536 x 1024` and a `sources.md` file.
