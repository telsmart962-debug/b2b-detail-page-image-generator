---
name: b2b-detail-page-images
description: Generate exactly six premium desktop B2B product-detail PNGs from product photos, specifications, date, and target market. Use for visually distinctive independent-site imagery, localized scenes, buyer-decision content, sourced market signals, Rally Riders branding, and a clean six-image delivery folder; do not use for a single poster or consumer ad.
---

# B2B Detail Page Images

Create a premium independent-site image sequence that lowers buyer decision cost. The generated scene is the primary content; exact copy is a restrained editorial layer, not a repeated half-page template.

## Required outcome

- Produce exactly 6 final PNG files, numbered `01` through `06`.
- Every final is exactly `1536x1024` pixels (3:2), intended for desktop product-detail pages, and no larger than `5,000,000` bytes.
- Give every page a distinct art direction while preserving one coherent brand system. Across the set, vary scene family, product-facing angle, camera distance/height, time of day, color mood, product scale/count, human activity, copy position, and graphic treatment. Assign the six canonical `vehicle_angle` families and six canonical `camera_position` slots from [references/generation-reliability.md](references/generation-reliability.md), one of each per page. Changing only camera height or crop does not make a repeated front three-quarter view distinct. No two pages may reuse the same scene, broad product-facing angle, or camera-position slot.
- Use Rally Riders assets from `assets/`: lime `#B8D040`, dark teal `#142D34`, white, `rally-riders-logo-white.jpg`, and `rally-riders-logo-transparent.png`. Default to the supplied white-background logo. When the user explicitly requests no-background branding, use the transparent PNG with `field: "none"`. Keep either version subordinate to the product and normally no wider than 10% of the canvas. Lime is an accent, not a full-page wash. Never redraw, stretch, restyle, or ask Image-2 to reproduce the logo.
- Default buyer-facing copy to English. Use another language only when requested or clearly appropriate to the stated target market.
- Delivery folder: `<workspace>/B2B详情页图片/YYYY-MM-DD_<product>_<market>/`. It must contain only the 6 numbered final PNGs: no source notes, manifests, prompts, page specs, state, sidecars, previews, contact sheets, rejected files, hidden files, or subfolders.
- Work root: `<workspace>/B2B详情页图片/_work/YYYY-MM-DD_<product>_<market>/`. Keep evidence notes, prompts, page specs, batch state, sidecars, raw visuals, response metadata, and rejected versions here so generation can resume without contaminating delivery.
- Use a hard 30-minute end-to-end operating budget when the selected provider and network are healthy: up to 3 minutes for scope lock and the six-angle prompt matrix, 24 minutes for the resumable Image-2 queue, and 3 minutes for deterministic rendering, desktop QA, byte checks, and export validation. Never reduce Image-2 quality, resolution, visual diversity, evidence accuracy, or QA to meet the budget. If the provider is unhealthy, stop launching calls at the cutoff, preserve `_work` state, and resume only incomplete pages; do not claim a completed six-page set.

## Inputs

Require these before final generation:

1. Three to five high-resolution photos of the same product/model. Label each as a product-identity reference and note its view.
2. A product specification table or structured parameter list.
3. The project date or market-data cutoff date.
4. One target country or market. When several countries are supplied without priority, ask whether to create separate sets or choose one lead market.

Treat supplied design examples as style/composition references only unless the user explicitly says they contain product facts. Never copy their text, claims, product geometry, branding, people, or market assumptions.

## Workflow

1. As soon as the four required inputs are available, run `python scripts/workflow_clock.py start --clock <work-root>/workflow-clock.json`. Every batch, render, and final validation command must receive that same clock path. Parse the parameter source with a structured reader. Build a fact sheet containing field, value, unit, model, source, and confidence. Resolve conflicts before using the affected fact. If the supplied table describes a visibly different model, exclude every value from that table. When the correct table is missing, continue only in evidence-limited mode: use visible product structure, sourced market context, and procurement questions; do not manufacture a parameter page. Never invent specifications, certifications, test results, commercial terms, market size, or growth rates.
2. Browse for current target-market evidence because market data is time-sensitive. Reuse a previously verified primary source only when its geography, period, and cutoff remain valid; otherwise run one focused primary-source search. Prefer official statistics, customs/import data, government agencies, trade associations, and primary research. Record publication date, measurement period, geography, and metric definition. Stop research at the scope-lock cutoff: when credible quantitative evidence is unavailable, use a sourced qualitative signal or an evidence-limited buyer question without a percentage instead of delaying the generation queue or inventing growth.
3. Read [references/content-architecture.md](references/content-architecture.md). Create a six-page story in which each page answers one buyer question and has its own visual thesis. Write the six art-direction briefs and a six-row `vehicle_angle` plus `camera_position` matrix side by side before generating. Select matching identity references for each row; do not let a convenient front three-quarter reference dominate the batch.
4. Use the installed `imagegen` skill with `gpt-image-2`, one edit/generation call per concept, `1536x1024`, high quality, PNG, and no `input_fidelity`. Use the bundled CLI when compatible. If the user explicitly selected an OpenAI-compatible relay and the CLI cannot target it, use that relay's documented image endpoint; keep the key local and keep `gpt-image-2`. For a relay batch, read [references/generation-reliability.md](references/generation-reliability.md), store the manifest under `_work`, and use the resumable runner with `--workflow-clock <work-root>/workflow-clock.json` instead of a project-specific one-off request script.
5. For every call, label product images as identity references and any inspiration image as a style/composition reference only. Describe a concrete camera, location, light, atmosphere, cultural context, and graphic idea. Preserve product silhouette, wheel count, frame, lights, racks, controls, body panels, graphics, and supplied accessories.
6. Generate the visual layer without factual typography, numbers, logo, watermark, contact details, price, QR code, certification marks, flags, or platform logos. Do not require a fixed copy area. Ask only for small, composition-aware breathing room where that page's final copy will sit.
7. While the remote queue runs, read [references/rendering-and-qa.md](references/rendering-and-qa.md) and freeze the six compact page specs. As each visual succeeds, add exact copy and the real logo with `scripts/render_editorial_page.py`. Use copy only where it improves the buying decision. Default to one headline, one short support line, and either one compact fact cluster or one source note.
8. Inspect every page individually at full size and in a desktop-width product-page preview. Compare the delivered vehicle angle against the planned angle matrix. Reject a page when its broad angle repeats another page, even if lighting, height, crop, or background differ. Do not create a contact sheet or mobile preview. Regenerate only the faulty visual or revise only its page spec.
9. Render directly from `_work` into the clean delivery folder, passing `--workflow-clock <work-root>/workflow-clock.json` to every renderer call. Run `scripts/validate_package.py <delivery-folder> --workflow-clock <work-root>/workflow-clock.json --secret-scan-root <work-root>`. Finish only when it passes; never bypass the shared deadline, file count, format, dimensions, byte limit, uniqueness, or no-extras failures.
10. Deliver the containing-folder link plus direct links to the 6 final images. Do not add a readme, source record, or other handoff artifact to the delivery folder.

## Claim rules

- Translate a feature into a buyer outcome only when the relationship is defensible. State limitations or configuration choices where relevant.
- Product certification evidence may be shown only for the exact model and market. Company capability is not product certification.
- Keep market facts secondary to the product decision. One or two sourced metrics are enough.
- Application scenes illustrate plausible fit; they do not prove road legality, load rating, range, gradeability, safety compliance, or commercial suitability.

## Visual standard

- Aim for photography or art direction difficult to reproduce with ordinary supplier photography: impossible-but-believable scale, dramatic environmental storytelling, refined lighting, locally grounded details, cinematic depth, or technical abstraction.
- Product identity remains more important than spectacle. Do not redesign the vehicle to make the image more dramatic.
- Text normally covers less than 20% of the canvas. A compact data rail/card may reach 25% only on the dedicated specification page. Never reserve a uniform 40-50% panel across the set.
- Keep the selected supplied logo small and composition-aware. Place it after generation with adequate clear space. Use the transparent PNG only when no-background branding is requested; do not add a lime or white field behind it in that mode.
- Design typography for desktop product-detail viewing. On a `1536x1024` page, default to genuinely bold display type and bold numeric values; use eyebrow `26+` px, title `56+` px, body `36+` px, numeric values `44+` px, data labels `28+` px, and source notes `20+` px. Shorten copy before shrinking below these sizes, then inspect the full-size raster and a desktop-width browser preview.
- Use local terrain, work patterns, architecture, clothing, and light without flags, stereotypes, generic safari imagery, or treating a continent as one culture. For regional targets, vary believable sub-regional contexts and avoid country-specific claims.
