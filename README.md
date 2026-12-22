# kie-api

**Noncommercial software.** Copyright 2026 Gateway. [PolyForm Noncommercial 1.0.0](LICENSE) permits noncommercial use, modification, and redistribution with the required notices and license terms. Commercial use requires separate permission. Contact [Gateway on X](https://x.com/gateway).

Generate and edit images, create videos, and make music with [Kie.ai](https://kie.ai?ref=e7565cf24a7fad4586341a87eaf21e42) from Python. Check inputs and estimate credits locally before you submit a job.

**[0.4.0](CHANGELOG.md) — December 22, 2026:** Add Seedance 2.6, HappyWan and HappyWan Prime with current per-second pricing refresh.

**Available since 0.3.0** — [Nano Banana 3](docs/NANO_BANANA_3.md) can generate images, split a scene into aligned PNG layers, cut out individual objects, and upscale to 8K.

## Install

Use Python 3.11 or newer. From the repository root, run the following in a terminal.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

## Try a request for free

This example runs locally without an API key. It checks a request for three 2K layers and prints the estimated cost of **18 credits**. You can use the placeholder URL for this check.

```python
from kie_api import RawUserRequest, estimate_request_cost, validate_request

request = RawUserRequest(
    model_key="nano-banana-3-layer-decomposition",
    images=["https://example.org/tabletop.png"],
    options={
        "resolution": "2K",
        "layer_prompts": ["empty tabletop", "red mug", "blue ball"],
    },
)

result = validate_request(request)
print(result.state)
print(estimate_request_cost(request).estimated_credits)
```

Kie charges for each returned layer, including the background. To get just the mug, use `nano-banana-3-segment` with `options={"objects": ["red mug"]}`. See [pricing and estimates](docs/PRICING_AND_PREFLIGHT.md) for other models.

## Run a paid job

Set `KIE_API_KEY` in your environment and replace the example URL with your own image URL or local path. Keep your key out of source control. The [setup guide](docs/CONFIGURATION.md) explains how to load it from a local file.

Continue the Python example above. Preparation uploads the input when needed. Submission spends credits. Save the task ID so you can check the same job again if polling times out.

```python
from kie_api import prepare_request_for_submission, submit_prepared_request, wait_for_task

prepared = prepare_request_for_submission(request)
task = submit_prepared_request(prepared)
print(task.task_id)

status = wait_for_task(task.task_id, model_key=request.model_key).final_status
if status and status.state == "succeeded":
    for url in status.output_urls:
        print(url)
```

For this example, the first URL is the background. The remaining URLs are transparent PNGs in the order you requested. Keep their full canvas size when stacking them.

## Supported models

The SDK includes 31 model keys. Pass a key from the tables below as `model_key`. The [model cards](specs/models) list the inputs, options, and limits for each key.

### Images

| Task | Model keys |
| --- | --- |
| Generate or edit with Nano Banana | `nano-banana-3`, `nano-banana-2`, `nano-banana-pro` |
| Separate a scene into layers | `nano-banana-3-layer-decomposition` |
| Extract objects as transparent PNGs | `nano-banana-3-segment` |
| Upscale to 2K, 4K, or 8K | `nano-banana-3-upscale` |
| Generate or edit with GPT Image 2 | `gpt-image-2-text-to-image`, `gpt-image-2-image-to-image` |
| [GPT Image 2.5](docs/GPT_IMAGE_2_5.md) Flare | `gpt-image-2-5-flare-text-to-image`, `gpt-image-2-5-flare-image-to-image` |
| GPT Image 2.5 Sunburst | `gpt-image-2-5-sunburst-text-to-image`, `gpt-image-2-5-sunburst-image-to-image` |
| [GPT Image 2.6](docs/GPT_IMAGE_2_6_SETTINGS.md) Flare | `gpt-image-2-6-flare-text-to-image`, `gpt-image-2-6-flare-image-to-image` |
| GPT Image 2.6 Sunburst | `gpt-image-2-6-sunburst-text-to-image`, `gpt-image-2-6-sunburst-image-to-image` |

### Video and music

| Task | Model keys |
| --- | --- |
| Create video from text | `kling-2.6-t2v`, `kling-3.0-t2v` |
| Animate an image | `kling-2.6-i2v`, `kling-3.0-i2v`, `kling-3.0-turbo-i2v` |
| Transfer motion from a reference video | `kling-2.6-motion`, `kling-3.0-motion` |
| [Generate, edit, or extend a video](docs/REFERENCE_VIDEO.md) | `seedance-2.6`, `happywan`, `happywan-prime` |
| Create video from text, frames, or reference media | `seedance-2.5`, `seedance-2.0`, `seedance-2.0-fast`, `seedance-2.0-mini` |
| Generate music with Suno | `suno-generate-music` |

## Guides

- [Python examples](examples) and [library usage](docs/LIBRARY_USAGE.md)
- [Save original files and previews](docs/RUN_ARTIFACTS.md)
- [Codex plugin](docs/CODEX_PLUGIN.md) and [agent skills](docs/AGENT_SKILLS.md)
- [Contributing](CONTRIBUTING.md) and [security](SECURITY.md)

## License and support

[PolyForm Noncommercial 1.0.0](LICENSE) permits noncommercial use, modification, and redistribution under its terms. For commercial licensing, contact [Gateway](https://x.com/gateway).

The Kie.ai link above is a referral link that supports maintenance. You can also [visit Kie.ai directly](https://kie.ai).
