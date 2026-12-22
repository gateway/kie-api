# Seedance 2.6 and HappyWan

All three models use the SDK's existing Market submission, polling, download and artifact handling. Expect a video and, with `return_last_frame=True`, a final JPEG. The SDK accepts either a URL or a list of URLs for the frame.

| SDK key | Output | Seconds | Images / videos / audio | Prompt characters |
| --- | --- | --- | --- | --- |
| Existing `seedance-2.5` spec | 480p, 720p, 1080p | 4–30 | 30 / 10 / 10 | 30,000 |
| [`seedance-2.6`](https://docs.kie.ai/market/bytedance/seedance-2-6.md) | 720p, 1080p, 4k | 4–30 | 30 / 10 / 10 | 20,480 |
| [`happywan`](https://docs.kie.ai/market/happywan/video.md) | 480P, 720P, 1080P | 2–45 | 50 / 10 / 10 | 20,000 |
| [`happywan-prime`](https://docs.kie.ai/market/happywan/video-prime.md) | HappyWan plus 4K SDR/HDR | 2–45 | 50 / 10 / 10 | 20,000 |

The first row describes our older 2.5 spec. [KIE's current 2.5 playground](https://kie.ai/seedance-2-5) also lists 4K, a 20,480-character cap and a draft workflow. This integration leaves that SDK key unchanged. No speed advantage for Prime was verified.

## Plan a shot offline

Edit the brief and settings. This example runs without an API key, uploads or submission. At 720p for five seconds without video input, the expected totals are 332.5, 100 and 140 credits respectively.

```python
from kie_api import RawUserRequest, build_submission_payload, estimate_request_cost, validate_request

brief = (
    "One continuous macro shot of a cobalt glass perfume bottle on wet black slate. "
    "A narrow stripe of sunrise moves across the bottle as the camera arcs right. "
    "Finish with the bottle still and centered, clear space above for a title. No text."
)
images, videos, audios = [], [], []
settings = {"aspect_ratio": "9:16", "duration": 5, "resolution": "720p", "return_last_frame": True}
for key in ("seedance-2.6", "happywan", "happywan-prime"):
    sound = "generate_audio" if key == "seedance-2.6" else "audio"
    request = RawUserRequest(
        model_key=key, prompt=brief, images=images, videos=videos, audios=audios,
        options={**settings, sound: False},
    )
    result = validate_request(request)
    print(key, result.state, result.errors, result.missing_inputs, result.warnings)
    if not result.errors and not result.missing_inputs:
        print(estimate_request_cost(request).estimated_credits)
        if not (images or videos or audios):
            print(build_submission_payload(result))
```

For a product shot, set `images = [{"path": "product.png", "role": "first_frame"}]`. For an exact ending, add an image with role `last_frame`. HappyWan also accepts the ending alone. With media, the example checks supplied metadata without reading or uploading files.

For style or motion guidance, use role `reference` instead of endpoint frames. For example, set `videos = [{"path": "orbit.mp4", "role": "reference", "duration_seconds": 5}]`. Describe the motion to borrow from `Video1` for HappyWan or `@video1` for Seedance. HappyWan allows media alone. Seedance 2.6 accepts provider asset IDs in the URL field and keeps the SDK requirement for a prompt and explicit duration.

## Model settings

- For references, set `omni_reference_task_type` on Seedance 2.6 or `reference_task_type` on HappyWan. Choose `auto`, `reference`, `edit` or `extend`. Omit the Seedance field for text and endpoint frames.
- Editing and extension require reference video and `adaptive` aspect ratio. Editing requires duration `-1`. For a Seedance edit, use a 4–30 second source.
- Video and audio each have a separate combined cap of 30 seconds for Seedance or 45 seconds for HappyWan. HappyWan allows up to 90 seconds of input video plus output. The SDK checks supplied durations and warns about missing metadata.
- HappyWan defaults to 1080P, automatic duration and sound. Seedance defaults to 720p with sound off and supports `web_search`. All three new keys default to `nsfw_checker=True`.
- Prime requires MP4 for 4K. Use `dynamic_range="hdr"` only at 4K. UHD and DCI ratios require 4K without endpoint frames. Check playback support for 10-bit HEVC.

## Pricing

The SDK budgets maximum output length for automatic duration and maximum input length when video duration is missing. Known input durations are summed and rounded up to whole seconds. Images and audio add no billable seconds. These estimates use public catalog rates checked against market banners on 2026-12-22. Automatic refresh parses each model and input/output/HDR tier separately. Missing or conflicting tiers remain unpriced; incomplete USD data produces credit-only estimates. Public rates remain non-authoritative planning estimates.

| Credits per second | 480p | 720p | 1080p | 4K SDR | 4K HDR |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Seedance 2.6](https://kie.ai/seedance-2-6) without video | — | 66.5 | 167.5 | 267 | — |
| Seedance 2.6 with video, for both input and output | — | 40.5 | 100.5 | 165.5 | — |
| [HappyWan](https://kie.ai/happywan) input and output | 10 | 20 | 40 | — | — |
| [Prime](https://kie.ai/happywan?model=happywan%2Fvideo-prime) output | 13.6 | 28 | 56 | 102 | 118 |
| Prime input | 8.16 | 16.8 | 33.6 | 62 | 62 |

Run `python -m pytest -q tests/test_reference_video_models.py tests/test_reference_video_pricing_refresh.py` for offline checks. The previously approved 720p four-image comparison succeeded for all three models, charging 399, 120 and 168 credits respectively; downloads and artifacts were verified. This release preparation submitted no additional generations. Editing, extension, input-video billing and Prime HDR are covered offline against public contracts; their live behavior has not been verified. Input format, dimensions and codec constraints in the specs are provider requirements, not guarantees from local metadata validation.
