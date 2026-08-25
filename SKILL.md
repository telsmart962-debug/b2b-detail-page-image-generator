---
name: b2b-detail-page-images
description: Generate a 5-6 image, 3:2 premium B2B product-detail set from product photos, specifications, date, and target market. Use for visually distinctive independent-site imagery, localized scenes, buyer-decision content, sourced market signals, Rally Riders branding, and foldered PNG delivery; do not use for a single poster or consumer ad. Use variant when the user repeats the same market and page structure and only changes size, model, or photos; use overlay when visuals already exist and only logo or copy changes.
---

# B2B Detail Page Images

Create a premium independent-site image sequence that lowers buyer decision cost. The generated scene is the primary content; exact copy is a restrained editorial layer, not a repeated half-page template.

## Runtime mode

Pick one mode before any Image-2 call. If the user says "同样的要求", "same requirements", or only changes size, model, photos, logo, language, or copy, do not use `full`.

| Mode | When | Do |
|---|---|---|
| `full` | New product **and** new market | Fact sheet, six theses, market research in parallel with generation, probe, then a six-page Image-2 wave |
| `variant` | Same market and same six-page architecture; new size, model, or photos | Update the fact sheet and identity photos only. Reuse theses, page-spec coordinates, and the previous market section. Do not browse again. |
| `overlay` | Visuals already exist; logo, copy, or language change | No Image-2. Batch-render over the existing visuals. |

Transparent vs white-background logo is `overlay` when the six visuals are already on disk.

## Required outcome

- Produce 5 or 6 final PNG files. Default to 6.
- Every final is exactly `1536x1024` pixels (3:2) and saved in one project folder.
- Give every page a distinct art direction while preserving one coherent brand system. Across the set, vary scene family, camera distance/angle, time of day, color mood, product scale/count, human activity, copy position, and graphic treatment. No two pages may reuse the same scene with a different crop.
- Use Rally Riders assets from `assets/`: lime `#B8D040`, dark teal `#142D34`, white, `rally-riders-logo-white.jpg`, and `rally-riders-logo-transparent.png`. Default to the supplied white-background logo. When the user explicitly requests no-background branding, use the transparent PNG with `field: "none"`. Keep either version subordinate to the product and normally no wider than 10% of the canvas. Lime is an accent, not a full-page wash. Never redraw, stretch, restyle, or ask Image-2 to reproduce the logo.
- Default buyer-facing copy to English. Use another language only when requested or clearly appropriate to the stated target market.
- Final folder: `<workspace>/B2B详情页图片/YYYY-MM-DD_<product>_<market>/`. Preserve rejected or earlier versions in sibling folders.
- Include `sources.md` with exact product claims, evidence gaps, market sources, data periods/geographies, generation model/provider, and prompts or prompt-file paths.

## Inputs

Require these before final generation:

1. Three to five high-resolution photos of the same product/model. Label each as a product-identity reference and note its view.
2. A product specification table or structured parameter list.
3. The project date or market-data cutoff date.
4. One target country or market. When several countries are supplied without priority, ask whether to create separate sets or choose one lead market.

Treat supplied design examples as style/composition references only unless the user explicitly says they contain product facts. Never copy their text, claims, product geometry, branding, people, or market assumptions.

## Workflow

Brand, folder, claim, and `sources.md` rules apply in every mode.

### overlay

1. Point `--visuals` at the existing visual PNGs. Each file must already be exactly `1536x1024`.
2. Update page-specs for logo `field`, copy, or language only.
3. Continue at [Batch overlay and QA](#batch-overlay-and-qa).

### variant

1. Update the fact sheet for the new model or size. Copy the market section from the previous `sources.md` and keep its cutoff unless the user asks to refresh it.
2. Reuse the six visual theses and page-spec geometry. Replace identity references and size-dependent copy only.
3. Continue at [Generate](#generate).

### full

1. Parse the parameter source with a structured reader. Build a fact sheet containing field, value, unit, model, source, and confidence. Resolve conflicts before using the affected fact. Never invent specifications, certifications, test results, commercial terms, market size, or growth rates.
2. Read [references/content-architecture.md](references/content-architecture.md). Write six buyer questions and six visual theses side by side. Image prompts need a local environment in one phrase, not market statistics.
3. Start generation as soon as the six theses exist. Run market research in parallel with the Image-2 wave: at most two official or primary sources, stop after five minutes. Put numbers only on page 5 overlay and in `sources.md`. If no credible quantitative evidence exists, use one sourced qualitative signal without a percentage.
4. Continue at [Generate](#generate).

### Generate

Used by `full` and `variant`. Read [references/rendering-and-qa.md](references/rendering-and-qa.md) once per run, not once per page.

1. Write all six Image-2 prompts before the first production call. Use the installed `imagegen` skill with `gpt-image-2`, `1536x1024`, high quality, PNG, and no `input_fidelity`. Never `gpt-image-2-high`. Use the bundled CLI when compatible. If the user explicitly selected an OpenAI-compatible relay and the CLI cannot target it, use that relay's documented image endpoint; keep the key local, keep `gpt-image-2`, and record the provider in `sources.md`. Follow the identity-reference rule in the rendering reference.
2. Probe the channel with the shortest page-1 prompt and a single identity image. If the request is blocked or unauthorized, stop and diagnose. Do not open the other pages.
3. After the probe succeeds, issue all six production calls in one parallel tool batch: one call per page, every page in the same wave. Do not overlay, inspect, or finish page 1 before launching pages 2-6.
4. Continue at [Batch overlay and QA](#batch-overlay-and-qa).

### Batch overlay and QA

1. Add exact copy and the real logo with `scripts/render_editorial_batch.py`. Use copy only where it improves the buying decision. Default to one headline, one short support line, and either one compact fact cluster or one source note.
2. Run `scripts/make_contact_sheet.py <project-folder>`. Inspect `contact-sheet.png` and `contact-sheet-390.png` only. Reject a named cell if it looks like a template reuse, if text dominates the photograph, or if the product has drifted. Regenerate only that visual or its page spec.
3. Run `scripts/validate_package.py <project-folder>`. Finish only when it passes.
4. Deliver the containing-folder link plus direct links to every final image. State the Image-2 model, provider, market-data cutoff, and any facts intentionally left unclaimed.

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
- Design typography for a mobile-width preview as well as the full-size image. On a `1536x1024` page, default to genuinely bold display type and bold numeric values; use eyebrow `26+` px, title `56+` px, body `36+` px, numeric values `44+` px, data labels `28+` px, and source notes `20+` px. Shorten copy before shrinking below these sizes. Check the 390 px strip from `scripts/make_contact_sheet.py` instead of opening each page separately.
- Use local terrain, work patterns, architecture, clothing, and light without flags, stereotypes, generic safari imagery, or treating a continent as one culture. For regional targets, vary believable sub-regional contexts and avoid country-specific claims.
