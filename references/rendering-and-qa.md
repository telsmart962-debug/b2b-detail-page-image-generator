# Rendering and QA

Use this reference after the six art directions and fact sheet are ready.

## Image-2 visual layer

Use one `gpt-image-2` call per page. Label every input by role:

```text
Use case: ads-marketing
Asset type: premium independent-site B2B detail-page visual layer
Input images: Images 1-5: exact product-identity references from different views; Image 6: style/composition reference only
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

Use `1536x1024`, high quality, PNG. Do not set input fidelity for `gpt-image-2`.

## Editorial page spec

Create one JSON file per page for `scripts/render_editorial_page.py`. Coordinates are pixels on a `1536x1024` canvas. Every page can choose its own placement and treatment.

```json
{
  "page_number": "01",
  "scrims": [
    {"kind": "gradient-left", "extent": 0.46, "color": "#142D34", "max_alpha": 175}
  ],
  "accents": [
    {"kind": "bar", "x": 68, "y": 142, "w": 84, "h": 8, "color": "#B8D040"}
  ],
  "copy": {
    "x": 68,
    "y": 174,
    "width": 610,
    "eyebrow": "1.2 M MULTIPURPOSE ELECTRIC TRICYCLE",
    "title": "Built for everyday enterprise",
    "subtitle": "A compact platform for daily work.",
    "title_size": 72,
    "title_color": "#FFFFFF",
    "subtitle_size": 38,
    "subtitle_color": "#E8EEEC"
  },
  "logo": {"x": 68, "y": 66, "width": 140, "field": "white"},
  "source": {"text": "Supplier sheet, 2026-08-24.", "x": 68, "y": 974, "width": 720, "color": "#D7E0DE", "size": 22}
}
```

Optional blocks:

- `stats`: a compact list with explicit `x`, `y`, `width`, `direction` (`horizontal` or `vertical`), `style` (`minimal`, `glass`, or `rail`), and `items` containing `value` and `label`.
- `chips`: short labels with explicit position; use for buyer questions, not long prose.
- `scrims`: `gradient-left`, `gradient-right`, `gradient-top`, `gradient-bottom`, or `box`. Use the smallest opacity and extent that keeps copy readable.
- `accents`: `bar`, `line`, or `polygon`. Use lime sparingly.

Render:

```powershell
& $python scripts/render_editorial_page.py `
  --spec page-specs/01.json `
  --visual visuals/01.png `
  --logo assets/rally-riders-logo-white.jpg `
  --out 'B2B详情页图片/2026-08-24_Product_Africa_V2/01_hero.png'
```

Use the older `render_detail_page.py` only when the user explicitly requests a conventional technical-panel layout.

For explicit no-background branding, pass `assets/rally-riders-logo-transparent.png` and set the page-spec logo field to `"none"`. The renderer preserves PNG alpha; do not place a white or lime rectangle behind the transparent mark.

## `sources.md`

Record:

- product/model and source file;
- each number used, including unit and exact model;
- target market and research cutoff;
- source title, publisher, URL, publication date, data period, geography, and metric definition;
- missing evidence and excluded claims;
- Image-2 model, provider/endpoint family, prompt-file paths, and which inputs were identity versus style references.

Never place the API key in `sources.md`, prompts, JSON specs, images, or filenames.

## Visual QA

Inspect all finals individually at full size and at `390` px width. Do not spend time producing a six-page contact sheet unless the user explicitly asks for one or a suspected similarity issue genuinely requires it for diagnosis.

- Product identity and visible configuration match the product references.
- No invented accessory, wheel, decal, certification mark, safety claim, or function.
- Exact text, spelling, numbers, units, market, and dates match the fact sheet.
- Market metrics state geography, period, and metric type; source note is readable.
- Logo is the requested supplied asset, undistorted, clear of edges, and visually subordinate to the product. Default width is about `130-150` px on a `1536` px canvas; do not exceed `160` px without a page-specific reason. When no-background branding is requested, verify that the transparent PNG has a real alpha channel and no visible chroma halo.
- Display titles and numeric values use a true bold face, not only a condensed regular face.
- Inspect the actual `390` px-wide downscaled raster. Body copy remains directly legible, parameter labels are not hairline-small, and no text relies on desktop zoom. As a starting floor at full resolution, use eyebrow `26+` px, title `56+` px, body `36+` px, numeric values `44+` px, data labels `28+` px, and source notes `20+` px. Shorten text before reducing size.
- Typography follows the image's geometry and normally covers less than 20% of the canvas.
- Opaque/translucent panels are compact; no fixed half-screen panel recurs across the set.
- At thumbnail size, all six pages have visibly different silhouettes and focal structures.
- At full size, the product remains the visual subject and text never overlaps critical product geometry.
- Every final is `1536x1024`, 3:2, and has a unique semantic filename.

Run the package validator last. Correct failures rather than bypassing them.
