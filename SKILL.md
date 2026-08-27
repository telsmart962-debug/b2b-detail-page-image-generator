---
name: b2b-detail-page-images
description: Generate a 5-6 image, 3:2 premium B2B product-detail set from product photos, specifications, date, and target market. Use for visually distinctive independent-site imagery, localized scenes, buyer-decision content, sourced market signals, Rally Riders branding, and foldered PNG delivery; do not use for a single poster or consumer ad.
---

# B2B Detail Page Images

Create a premium independent-site image sequence that lowers buyer decision cost. The generated scene is the primary content; exact copy is a restrained editorial layer, not a repeated half-page template.

## Required outcome

- Produce 5 or 6 final PNG files. Default to 6.
- Every final is exactly `1536x1024` pixels (3:2) and saved in one project folder.
- Give every page a distinct art direction while preserving one coherent brand system. Across the set, vary scene family, camera distance/angle, time of day, color mood, product scale/count, human activity, copy position, and graphic treatment. No two pages may reuse the same scene with a different crop.
- Use Rally Riders assets from `assets/`: lime `#B8D040`, dark teal `#142D34`, white, `rally-riders-logo-white.jpg`, and `rally-riders-logo-transparent.png`. Default to the supplied white-background logo. When the user explicitly requests no-background branding, use the transparent PNG with `field: "none"`. Keep either version subordinate to the product and normally no wider than 10% of the canvas. Lime is an accent, not a full-page wash. Never redraw, stretch, restyle, or ask Image-2 to reproduce the logo.
- Default buyer-facing copy to English. Use another language only when requested or clearly appropriate to the stated target market.
- Final folder: `<workspace>/B2B详情页图片/YYYY-MM-DD_<product>_<market>/`. Preserve rejected or earlier versions in sibling folders.
- Include `sources.md` with exact product claims, evidence gaps, market sources, data periods/geographies, generation model/provider, and prompts or prompt-file paths.
- Treat 30 minutes as the normal operational target for a six-page set when the selected provider and network are healthy. Never reduce Image-2 quality, resolution, visual diversity, evidence work, or QA to meet the target.

## Inputs

Require these before final generation:

1. Three to five high-resolution photos of the same product/model. Label each as a product-identity reference and note its view.
2. A product specification table or structured parameter list.
3. The project date or market-data cutoff date.
4. One target country or market. When several countries are supplied without priority, ask whether to create separate sets or choose one lead market.

Treat supplied design examples as style/composition references only unless the user explicitly says they contain product facts. Never copy their text, claims, product geometry, branding, people, or market assumptions.

## Workflow

1. Parse the parameter source with a structured reader. Build a fact sheet containing field, value, unit, model, source, and confidence. Resolve conflicts before using the affected fact. If the supplied table describes a visibly different model, exclude every value from that table. When the correct table is missing, continue only in evidence-limited mode: use visible product structure, sourced market context, and procurement questions; do not manufacture a parameter page. Never invent specifications, certifications, test results, commercial terms, market size, or growth rates.
2. Browse for current target-market evidence because market data is time-sensitive. Prefer official statistics, customs/import data, government agencies, trade associations, and primary research. Record publication date, measurement period, geography, and metric definition. If credible quantitative evidence is unavailable, use a sourced qualitative signal without a percentage.
3. Read [references/content-architecture.md](references/content-architecture.md). Create a six-page story in which each page answers one buyer question and has its own visual thesis. Write the six art-direction briefs side by side before generating so similarity is visible early.
4. Use the installed `imagegen` skill with `gpt-image-2`, one edit/generation call per concept, `1536x1024`, high quality, PNG, and no `input_fidelity`. Use the bundled CLI when compatible. If the user explicitly selected an OpenAI-compatible relay and the CLI cannot target it, use that relay's documented image endpoint; keep the key local, keep `gpt-image-2`, and record the provider in `sources.md`. For a relay batch, read [references/generation-reliability.md](references/generation-reliability.md) and use the resumable manifest runner instead of writing a project-specific one-off request script.
5. For every call, label product images as identity references and any inspiration image as a style/composition reference only. Describe a concrete camera, location, light, atmosphere, cultural context, and graphic idea. Preserve product silhouette, wheel count, frame, lights, racks, controls, body panels, graphics, and supplied accessories.
6. Generate the visual layer without factual typography, numbers, logo, watermark, contact details, price, QR code, certification marks, flags, or platform logos. Do not require a fixed copy area. Ask only for small, composition-aware breathing room where that page's final copy will sit.
7. Read [references/rendering-and-qa.md](references/rendering-and-qa.md). Add exact copy and the real logo with `scripts/render_editorial_page.py`. Use copy only where it improves the buying decision. Default to one headline, one short support line, and either one compact fact cluster or one source note.
8. Inspect every page individually at full size and at `390` px width. Do not build a contact sheet by default. Create one only when the user requests it or when a similarity problem cannot be diagnosed efficiently from the individual pages. Reject a page if it looks like a template reuse, if text dominates the photograph, or if the product has drifted. Regenerate only the faulty visual or revise only its page spec.
9. Run `scripts/validate_package.py <project-folder>`. Finish only when it passes.
10. Deliver the containing-folder link plus direct links to every final image. State the Image-2 model, provider, market-data cutoff, and any facts intentionally left unclaimed.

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
- Design typography for a mobile-width preview as well as the full-size image. On a `1536x1024` page, default to genuinely bold display type and bold numeric values; use eyebrow `26+` px, title `56+` px, body `36+` px, numeric values `44+` px, data labels `28+` px, and source notes `20+` px. Shorten copy before shrinking below these sizes, then inspect the actual `390` px-wide raster instead of judging only at full resolution.
- Use local terrain, work patterns, architecture, clothing, and light without flags, stereotypes, generic safari imagery, or treating a continent as one culture. For regional targets, vary believable sub-regional contexts and avoid country-specific claims.
