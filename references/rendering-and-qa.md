# Rendering and QA

Use this reference once per run after the six art directions and fact sheet are ready. Parallel batching, probes, and runtime modes live in `SKILL.md`.

## Image-2 visual layer

Use `gpt-image-2`, not `gpt-image-2-high`. One call per page. Label every input by role:

```text
Use case: ads-marketing
Asset type: premium independent-site B2B detail-page visual layer
Input images: Images 1-3: exact product-identity references from the same three views on every page (front three-quarter, side, cargo/rear or the closest equivalents in the supplied set). Add a fourth identity image only when a required part is not visible in those three. Optional last image: style/composition reference only, and only on the pages that need it.
Primary request: <one page-specific visual thesis>
Scene/backdrop: <specific target-market environment and activity>
Subject: preserve the exact supplied product; specify moving/parked, camera angle, scale, and interaction
Style/medium: exceptional commercial photography or cinematic product art direction
Composition/framing: 3:2; describe this page's unique focal geometry; reserve only a small breathing area for later editorial copy
Lighting/mood: <page-specific light and atmosphere>
Color palette: natural local palette with restrained opportunities for lime and dark-teal accents
Constraints: no text, numbers, logo, watermark, contact information, prices, QR codes, certification marks, flags, or platform logos; do not add or remove product equipment; ignore all text and product design in the style reference
Avoid: generic stock-photo composition, repeated half-screen copy area, fake decals, duplicated wheels, altered windshield, invented seats, implausible cargo
```

Use `1536x1024`, high quality, PNG. Do not set input fidelity for `gpt-image-2`. Save bare visuals as `visuals/01.png` through `visuals/06.png`.

## Editorial page spec

Create one JSON file per page named `01.json` through `06.json`. Coordinates are pixels on a `1536x1024` canvas. Copy [page-spec.example.json](page-spec.example.json) and change placement per page. Optional `filename` becomes the final PNG name (`01_hero.png`); otherwise the batch renderer slugs `copy.title`.

Optional blocks:

- `stats`: a compact list with explicit `x`, `y`, `width`, `direction` (`horizontal` or `vertical`), `style` (`minimal`, `glass`, or `rail`), and `items` containing `value` and `label`.
- `chips`: short labels with explicit position; use for buyer questions, not long prose.
- `scrims`: `gradient-left`, `gradient-right`, `gradient-top`, `gradient-bottom`, or `box`. Use the smallest opacity and extent that keeps copy readable.
- `accents`: `bar`, `line`, or `polygon`. Use lime sparingly.

Render the set in one pass:

```powershell
& $python scripts/render_editorial_batch.py `
  --specs page-specs `
  --visuals visuals `
  --logo assets/rally-riders-logo-white.jpg `
  --out-dir 'B2B详情页图片/2026-08-24_Product_Africa_V2'
```

Use `scripts/render_editorial_page.py` only to rebuild a single rejected page. Use the older `render_detail_page.py` only when the user explicitly requests a conventional technical-panel layout.

For explicit no-background branding, pass `assets/rally-riders-logo-transparent.png` and set the page-spec logo field to `"none"`. The renderer preserves PNG alpha; do not place a white or lime rectangle behind the transparent mark.

The renderer rejects visuals that are not already `1536x1024`. Do not crop or pad to fit.

## `sources.md`

Record:

- product/model and source file;
- each number used, including unit and exact model;
- target market and research cutoff;
- source title, publisher, URL, publication date, data period, geography, and metric definition;
- missing evidence and excluded claims;
- Image-2 model, provider/endpoint family, prompt-file paths, and which inputs were identity versus style references.

In `variant` mode, copy the previous market section and name the set it came from. Never place the API key in `sources.md`, prompts, JSON specs, images, or filenames.

## Visual QA

```powershell
& $python scripts/make_contact_sheet.py 'B2B详情页图片/2026-08-24_Product_Africa_V2'
```

Inspect only `contact-sheet.png` and `contact-sheet-390.png`. Regenerate the named cell, not the whole set.

- Product identity and visible configuration match the product references.
- No invented accessory, wheel, decal, certification mark, safety claim, or function.
- Exact text, spelling, numbers, units, market, and dates match the fact sheet.
- Market metrics state geography, period, and metric type; source note is readable.
- Logo is the requested supplied asset, undistorted, clear of edges, and visually subordinate to the product. Default width is about `130-150` px on a `1536` px canvas; do not exceed `160` px without a page-specific reason. When no-background branding is requested, verify that the transparent PNG has a real alpha channel and no visible chroma halo.
- Display titles and numeric values use a true bold face, not only a condensed regular face.
- On the 390 px strip, body copy remains directly legible, parameter labels are not hairline-small, and no text relies on desktop zoom. As a starting floor at full resolution, use eyebrow `26+` px, title `56+` px, body `36+` px, numeric values `44+` px, data labels `28+` px, and source notes `20+` px. Shorten text before reducing size.
- Typography follows the image's geometry and normally covers less than 20% of the canvas.
- Opaque/translucent panels are compact; no fixed half-screen panel recurs across the set.
- At thumbnail size, all six pages have visibly different silhouettes and focal structures.
- The product remains the visual subject and text never overlaps critical product geometry.
- Every final is `1536x1024`, 3:2, PNG, and named `01_` through `06_` with a unique semantic suffix.

Run the package validator last. Correct failures rather than bypassing them.
