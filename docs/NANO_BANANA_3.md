# Nano Banana 3

Checked the [Kie playground and API fields](https://kie.ai/nano-banana-3), the four Google references below and the [pricing catalog](https://kie.ai/pricing) on 2026-12-13. All four keys use Market jobs. POST to `/api/v1/jobs/createTask` with `model`, `input` and optional `callBackUrl`. Poll `/api/v1/jobs/recordInfo` with the task ID. Read every URL in the parsed `resultJson.resultUrls` array in order.

## [Generation and editing](https://docs.kie.ai/market/google/nano-banana-3)

`nano-banana-3` returns one image. Supply a prompt of up to 20,000 characters. Describe edits, exact colors and typography in the prompt.

- The wrapper maps `images` to ordered `image_input` URLs. Supply 0–14 JPEG, PNG or WebP images up to 50 MB each. Kie describes up to ten object and four character references. Refer to images by position.
- `videos` accepts one public YouTube link or an MP4, MOV or WebM reference with duration metadata, up to 100 MB and ten minutes. Combine it with images if desired. Ordinary media follows upload preparation. Public YouTube links go directly to `video_url`.
- `options.mask_url` takes a PNG URL up to 50 MB matching the first image's displayed dimensions. White edits and black preserves. Use 1–13 images including the target, auto aspect and auto background. Omit video.
- `background` defaults to `auto`. Both `transparent` and `opaque` require PNG or JPEG inputs. Transparent auto output is an alpha PNG. Explicit PNG or WebP can also carry transparency.
- `output_format` accepts auto, png, webp, jpeg and jpg. Auto usually yields JPEG for ordinary images. Inspect the returned file type.
- Generation and layers share `aspect_ratio` choices of auto, 1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9, 1:4, 4:1, 1:8 and 8:1. Auto typically follows the source or uses square for text alone. Resolution is a pixel area tier.

## Single-source operations

Each takes one JPEG or PNG up to 50 MB in `images`, sent as scalar `image_url`.

- [Layer decomposition](https://docs.kie.ai/market/google/nano-banana-3-layer-decomposition) uses `nano-banana-3-layer-decomposition`. The optional prompt allows 2,000 characters. Use `num_layers` auto or integer 3–6 including the background. Optional `layer_prompts` accepts 3–6 ordered descriptions of 1–500 characters each. Match the count or use auto. The first PNG is the opaque cleaned background. Stack the remaining transparent PNGs in their original positions. Kie supplies separate raster files without a PSD or editable text.
- [Segmentation](https://docs.kie.ai/market/google/nano-banana-3-segment) uses `nano-banana-3-segment`. Supply `objects` with 1–6 descriptions of 1–200 characters each, a `marked_image_url` with a red box or circle on a same-size JPEG or PNG copy up to 50 MB, or both. Optional prompt up to 500 characters. Expect one transparent PNG per description in order, or one for markings alone. Default `placement=original` preserves relative position. Scale to source dimensions before overlay. Centered placement crops and may redraw objects.
- [Upscale](https://docs.kie.ai/market/google/nano-banana-3-upscale) uses `nano-banana-3-upscale` without a prompt. Input sides must be 16–16,384 px, at most 67,108,864 pixels total, within 1:8 to 8:1. One result keeps the source ratio. Choose auto (JPEG), jpeg, png or webp.

## Preflight

| Resolution | Credits per returned image | USD per image |
| --- | ---: | ---: |
| 1K (default except upscale) | 4 | $0.020 |
| 2K (upscale minimum and default) | 6 | $0.030 |
| 4K | 9 | $0.045 |
| 8K | 18 | $0.090 |

Count the background. Five 2K layers cost 30 credits. Auto typically returns 3–6 images. Preflight budgets six when no count or descriptions are supplied. Actual totals may differ. Reconcile against provider usage after completion.

```python
from kie_api import estimate_request_cost, validate_request
from kie_api.models import RawUserRequest

request = RawUserRequest(
    model_key="nano-banana-3-layer-decomposition",
    images=["https://example.org/still.png"],
    options={"resolution": "2K", "layer_prompts": ["empty room", "chair", "lamp"]},
)
print(validate_request(request).state)
print(estimate_request_cost(request).estimated_credits)  # 18
```

Use `prepare_request_for_submission` before building a live payload. Mask and marked-copy URLs also go through upload preparation. Remote byte size, actual format, geometry, video accessibility and missing duration metadata require provider verification.

## Live verification

Four jobs on 2026-12-13 used 26 credits in total. Kie reported the same charges as the account balance changes.

| Request | Result | Credits |
| --- | --- | ---: |
| Generate a 1K square product photo | One 1024 × 1024 PNG | 4 |
| Separate the tabletop, mug and ball | One opaque background and two transparent PNGs at 1024 × 1024 | 12 |
| Extract the mug at its original position | One transparent 1024 × 1024 PNG | 4 |
| Upscale the original to 2K | One 2048 × 2048 PNG | 6 |

The decomposed mug kept a soft shadow. Segmentation gave a tighter cutout. Stacking the layers reproduced the layout with small differences in pixel values. Keep the source if you need an exact original.

These jobs used polling. They did not test live callbacks, mask or video references, automatic layer counts, marked copies, centered or multiple cutouts, or 4K and 8K outputs.
