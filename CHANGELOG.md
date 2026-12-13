# Changelog

## 0.3.0 — 2026-12-13

- Update the README with all 28 model keys and a local cost example. The 0.2.0 Codex plugin now includes Nano Banana 3 guidance.

- Add four Nano Banana 3 Market cards for still generation and editing, layer decomposition, segmentation and upscaling.
- Validate ordered descriptions, auxiliary images and video references. Estimate credits per returned image and warn when automatic layer count is unknown.
- Preserve nested result URLs and repeated positions in callbacks and polling. See the [integration guide](docs/NANO_BANANA_3.md) for live verification limits.

## 0.2.0 — 2026-11-10

- Add GPT Image 2.6 Flare and Sunburst text-to-image and image-to-image model cards, packaged specs, and prompt profiles.
- Validate expanded image controls, reference limits, masks, markup, GIF and SVG options, including hosted input bytes before submission.
- Preserve GIF animation metadata and animated previews; keep SVG originals download-only.
- Ship published token pricing with explicit unknown per-request estimates; preserve token rules during catalog refresh.
- Document settings, validation, live-tested combinations, and downstream integration limits.

Verification: 509 offline tests passed; nine live generation/edit tasks passed. Live coverage is scoped in the GPT Image 2.6 settings guide. No Media Studio changes are included.
