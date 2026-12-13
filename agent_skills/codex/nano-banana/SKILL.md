---
name: kie-nano-banana
description: Generate, edit, decompose, segment or upscale images with Nano Banana 3, or use Nano Banana 2 and Pro through kie-api.
---

# Nano Banana images

Choose the model by the requested result. Use kie-api 0.3.0 or later for Nano Banana 3.

| Request | Model and inputs |
| --- | --- |
| Generate or edit an image | `nano-banana-3` takes a prompt, up to 14 images and optionally one video reference. |
| Separate a scene into layers | `nano-banana-3-layer-decomposition` takes one image. Use automatic selection or request 3–6 layers including the background. Put the background first in `layer_prompts`. |
| Cut out objects | `nano-banana-3-segment` takes one source image and `objects` (1–6 descriptions), `marked_image_url`, or both. |
| Upscale | `nano-banana-3-upscale` takes one image without a prompt. Choose 2K, 4K or 8K. |
| Earlier generation or editing models | `nano-banana-2` accepts up to 14 images and `nano-banana-pro` accepts up to 8. |

For masked Nano Banana 3 edits, supply a matching PNG in `options.mask_url`. White is editable. Put the source first, limit the image list to 13, use automatic background and aspect ratio, and omit video. For transparent output without a mask, use PNG or WebP.

## Before submission

1. Build a `RawUserRequest` and run `validate_request`. Resolve missing or invalid inputs before uploading.
2. Use `estimate_request_cost` and `run_preflight`. Explain the estimate before a paid run. Layers and cutouts are priced per returned image. Automatic decomposition budgets six layers when no descriptions are provided. Actual charges can vary.
3. Use `prepare_request_for_submission` and `submit_prepared_request` for an authorized job. Keep the task ID and use `wait_for_task` to check it again if needed.

## Return the results

Download each URL in `final_status.output_urls` in order with `download_output_file`. Use distinct filenames and keep the original PNGs and their transparency. For layers, preserve the full canvas and identify the background. Record the files with `create_run_artifact` and report the model, task ID, cost if available, local files and artifact folder. Flag incomplete downloads.
