import io
import json
from pathlib import Path

import httpx
import pytest
from PIL import Image

from kie_api import build_submission_payload, create_run_artifact, prepare_request_for_submission
from kie_api.adapters.market import normalize_market_status_response
from kie_api.artifacts.models import ArtifactSource, RunArtifactCreateRequest
from kie_api.clients.download import DownloadClient
from kie_api.config import KieSettings
from kie_api.models import RawUserRequest
from kie_api.registry.loader import load_registry
from kie_api.services.nano_banana_3 import BASE, LAYERS, SEGMENT, UPSCALE
from kie_api.services.normalizer import RequestNormalizer
from kie_api.services.pricing import PricingRegistry
from kie_api.services.prompt_enhancer import PromptEnhancer
from kie_api.services.validator import RequestValidator

HOST = "https://tempfile.redpandaai.co/"
IMAGE = HOST + "source.png"
MASK = HOST + "mask.png"
VIDEO = "https://youtu.be/example"


@pytest.fixture(scope="module")
def registry():
    return load_registry()


@pytest.mark.parametrize("key,kwargs,pattern", [
    (BASE, {"prompt": "a rose"}, "prompt_only"),
    (BASE, {"prompt": "edit", "images": IMAGE, "options": {"mask_url": MASK}}, "image_edit"),
    (BASE, {"prompt": "frame", "videos": VIDEO}, "multimodal_reference"),
    (BASE, {"prompt": "frame", "videos": VIDEO, "images": [IMAGE] * 14}, "multimodal_reference"),
    (LAYERS, {"images": IMAGE, "options": {"num_layers": "3",
        "layer_prompts": ["sky", "tree", "bird"]}}, "image_edit"),
    (SEGMENT, {"images": IMAGE, "options": {"objects": ["red rose", "pot"]}}, "image_edit"),
    (SEGMENT, {"images": IMAGE, "options": {"marked_image_url": MASK}}, "image_edit"),
    (UPSCALE, {"images": IMAGE}, None),
])
def test_shapes(registry, key, kwargs, pattern):
    raw = RawUserRequest(model_key=key, **kwargs)
    prepared = prepare_request_for_submission(raw, registry=registry)
    normalized = prepared.normalized_request
    context = PromptEnhancer(registry).resolve_context(normalized)
    if pattern:
        assert context.input_pattern == pattern
        assert context.resolved_profile_key == registry.get_model(key).prompt.default_profile_keys_by_input_pattern[pattern]
    payload = build_submission_payload(prepared, registry=registry)
    assert payload["model"] == key
    data = payload["input"]
    if key == BASE:
        assert data.get("image_input", []) == [IMAGE] * len(raw.images)
        assert data.get("video_url") == kwargs.get("videos")
        assert data.get("mask_url") == raw.options.get("mask_url")
        assert data["prompt"] == raw.prompt
    else:
        assert data["image_url"] == IMAGE
        assert "image_input" not in data and "prompt" not in data
    if key == LAYERS:
        assert data["num_layers"] == 3
        assert data["layer_prompts"] == ["sky", "tree", "bird"]
    if key == UPSCALE:
        assert data == {"image_url": IMAGE, "resolution": "2K", "output_format": "auto"}


@pytest.mark.parametrize("key,options,extra", [
    (BASE, {"mask_url": MASK}, {"images": []}),
    (BASE, {"mask_url": MASK}, {"images": [IMAGE] * 14}),
    (BASE, {"mask_url": MASK}, {"videos": VIDEO}),
    (BASE, {"mask_url": MASK, "aspect_ratio": "1:1"}, {}),
    (BASE, {"mask_url": MASK, "background": "opaque"}, {}),
    (BASE, {"mask_url": "file:///image.png"}, {}),
    (BASE, {"background": "opaque"}, {"images": HOST + "a.webp"}),
    (BASE, {"background": "transparent", "output_format": "jpg"}, {}),
    (BASE, {}, {"videos": [{"url": HOST + "a.mov", "duration_seconds": 601}]}),
    (BASE, {}, {"prompt": "x" * 20001}),
    (BASE, {"video_url": VIDEO}, {}),
    (LAYERS, {"num_layers": 2}, {}),
    (LAYERS, {"num_layers": 4, "layer_prompts": ["sky", "tree", "bird"]}, {}),
    (LAYERS, {"layer_prompts": ["a", "b", "c" * 501]}, {}),
    (LAYERS, {"layer_prompts": "sky"}, {}),
    (SEGMENT, {}, {}),
    (SEGMENT, {"objects": [" "]}, {}),
    (SEGMENT, {"objects": ["a"] * 7}, {}),
    (SEGMENT, {"objects": ["a" * 201]}, {}),
    (UPSCALE, {"resolution": "1K"}, {}),
    (UPSCALE, {}, {"prompt": "change"}),
    (UPSCALE, {}, {"images": [IMAGE, IMAGE]}),
])
def test_invalid(registry, key, options, extra):
    kwargs = {"images": IMAGE, "prompt": "edit" if key == BASE else None, **extra}
    raw = RawUserRequest(model_key=key, options=options, **kwargs)
    request = RequestNormalizer(registry).normalize(raw)
    assert RequestValidator(registry).validate(request).state in {"invalid", "needs_input"}


def test_costs():
    pricing = PricingRegistry()
    for tier, rate in [("1K", 4), ("2K", 6), ("4K", 9), ("8K", 18)]:
        for model, options, count in [
            (BASE, {}, 1), (LAYERS, {"num_layers": 5}, 5), (LAYERS, {}, 6),
            (LAYERS, {"layer_prompts": ["wall", "clock", "desk"]}, 3),
            (SEGMENT, {"objects": ["a", "b"]}, 2), (SEGMENT, {"marked_image_url": MASK}, 1),
        ]:
            cost = pricing.estimate(model, dict(options, resolution=tier))
            assert cost.estimated_credits == rate * count
            assert cost.estimated_cost_usd == pytest.approx(rate * count * 0.005)
        if tier != "1K":
            assert pricing.estimate(UPSCALE, {"resolution": tier}).estimated_credits == rate
    assert any("six layers" in note for note in pricing.estimate(LAYERS).notes)


def test_ordered_layer_download_and_artifacts(tmp_path):
    urls = [HOST + name + ".png" for name in ("wall", "clock", "desk")]
    status = normalize_market_status_response({"code": 200, "data": {
        "taskId": "layers", "state": "success", "resultJson": json.dumps({"resultUrls": urls}),
    }})
    assert status.output_urls == urls

    def respond(request):
        index = urls.index(str(request.url))
        buffer = io.BytesIO()
        Image.new("RGBA", (32, 32), (index, 0, 0, 255 if not index else 0)).save(buffer, "PNG")
        return httpx.Response(200, content=buffer.getvalue())

    outputs = []
    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        client = DownloadClient(KieSettings(trusted_download_hosts=["tempfile.redpandaai.co"]), http)
        for index, url in enumerate(status.output_urls):
            path = tmp_path / str(index) / "layer.png"
            client.download_to_path(url, str(path))
            outputs.append(ArtifactSource(kind="image", role="output", source_path=str(path)))
    run = create_run_artifact(RunArtifactCreateRequest(
        status="succeeded", model_key=LAYERS, outputs=outputs,
    ), output_root=tmp_path / "runs")
    assert len(run.outputs) == 3
    directory = Path(run.run_dir)
    manifest = json.loads((directory / "manifest.json").read_text())
    assert manifest["output_count"] == 3
    saved = json.loads((directory / "run.json").read_text())
    assert [asset["original_path"] for asset in saved["outputs"]] == [
        f"original/output_{i:02}.png" for i in range(1, 4)
    ]
    for index, asset in enumerate(run.outputs):
        assert asset.original_filename == "layer.png"
        for preview in (asset.web_path, asset.thumb_path):
            with Image.open(directory / preview) as derivative:
                assert derivative.size == (32, 32)
                if index:
                    assert derivative.getchannel("A").getextrema() == (0, 0)
        with Image.open(Path(run.run_dir) / asset.original_path) as image:
            assert image.size == (32, 32)
            assert image.getpixel((0, 0)) == (index, 0, 0, 255 if not index else 0)


def test_upscale_geometry(registry, tmp_path):
    path = tmp_path / "wide.png"
    Image.new("RGB", (160, 16)).save(path)
    raw = RawUserRequest(model_key=UPSCALE, images=[path])
    request = RequestNormalizer(registry).normalize(raw)
    assert RequestValidator(registry).validate(request).state == "invalid"


def test_revalidate_before_prepare_and_submit(registry):
    from unittest.mock import Mock
    from kie_api.clients.submit import SubmitClient
    from kie_api.exceptions import RequestPreparationError
    from kie_api.models import PreparedRequest

    uploader = Mock()
    transport = Mock()
    client = SubmitClient(KieSettings(api_key="mock"), registry, http_client=transport)
    for raw in [
        RawUserRequest(model_key=SEGMENT, images=IMAGE),
        RawUserRequest(model_key=BASE, prompt="edit", images=IMAGE, task_mode="text_to_image"),
        RawUserRequest(model_key=BASE, prompt="edit", task_mode="image_edit"),
        RawUserRequest(model_key=LAYERS, images=IMAGE, options={"num_layers": 4, "layer_prompts": ["a", "b", "c"]}),
        RawUserRequest(model_key=SEGMENT, images=IMAGE, options={"objects": [1]}),
        RawUserRequest(model_key=BASE, prompt="original"),
    ]:
        request = RequestNormalizer(registry).normalize(raw)
        if raw.prompt == "original":
            request.final_prompt_used = "x" * 20001
        with pytest.raises(RequestPreparationError):
            client.submit(request)
        with pytest.raises(RequestPreparationError):
            build_submission_payload(PreparedRequest(normalized_request=request), registry=registry)
        with pytest.raises(RequestPreparationError):
            prepare_request_for_submission(request, registry=registry, upload_client=uploader)
    assert not transport.mock_calls and not uploader.mock_calls


@pytest.mark.parametrize("key,count,options,video", [
    (BASE, 0, {}, None),
    (BASE, 14, {"background": "transparent", "output_format": "webp"}, VIDEO),
    (BASE, 0, {}, VIDEO),
    (BASE, 13, {"mask_url": MASK}, None),
    (LAYERS, 1, {}, None),
    (LAYERS, 1, {"num_layers": 4}, None),
    (LAYERS, 1, {"layer_prompts": ["room", "desk", "lamp"]}, None),
    (SEGMENT, 1, {"marked_image_url": MASK}, None),
    (SEGMENT, 1, {"objects": ["desk", "lamp"]}, None),
    (SEGMENT, 1, {"objects": ["lamp"], "marked_image_url": MASK}, None),
    (UPSCALE, 1, {}, None),
])
def test_complete_market_payload(registry, key, count, options, video):
    images = [HOST + f"source-{i}.png" for i in range(count)]
    callback = "https://example.org/callback"
    raw = RawUserRequest(model_key=key, images=images, videos=[video] if video else [],
                         prompt="edit" if key == BASE else None, options=options, callback_url=callback)
    expected = {
        BASE: dict(prompt="edit", output_format="auto", aspect_ratio="auto", background="auto", resolution="1K"),
        LAYERS: dict(image_url=images[0] if images else None, aspect_ratio="auto", resolution="1K", num_layers="auto"),
        SEGMENT: dict(image_url=images[0] if images else None, placement="original", resolution="1K"),
        UPSCALE: dict(image_url=images[0] if images else None, resolution="2K", output_format="auto"),
    }[key]
    if key == BASE and images:
        expected["image_input"] = images
    if video:
        expected["video_url"] = video
    expected.update(options)
    prepared = prepare_request_for_submission(raw, registry=registry)
    assert not prepared.upload_results
    assert build_submission_payload(prepared, registry=registry) == {
        "model": key, "input": expected, "callBackUrl": callback,
    }


@pytest.mark.parametrize("kwargs", [
    {"images": HOST + "photo.svg"},
    {"images": IMAGE, "options": {"mask_url": HOST + "a.tiff"}},
    {"images": IMAGE, "options": {"mask_url": HOST + "image.mp4"}},
    {"videos": HOST + "clip.png"},
    {"videos": [{"url": HOST + "file", "mime_type": "video/x-msvideo"}]},
])
def test_unsupported_media_format(registry, kwargs):
    request = RequestNormalizer(registry).normalize(RawUserRequest(model_key=BASE, prompt="edit", **kwargs))
    assert RequestValidator(registry).validate(request).state == "invalid"


def test_preflight_counts_each_returned_image_once(registry):
    from kie_api import estimate_request_cost, run_preflight

    pricing = PricingRegistry()
    for key, options, credits in [
        (LAYERS, {"resolution": "2K", "num_layers": 5, "layer_prompts": list("abcde")}, 30),
        (LAYERS, {}, 24),
        (SEGMENT, {"marked_image_url": MASK}, 4),
        (SEGMENT, {"resolution": "4K", "marked_image_url": MASK, "objects": ["bag", "hat"]}, 18),
        (UPSCALE, {}, 6),
    ]:
        raw = RawUserRequest(model_key=key, images=IMAGE, options=options)
        assert estimate_request_cost(raw, registry, pricing).estimated_credits == credits
        result = run_preflight(raw, registry, pricing, remaining_credits=credits - 1)
        assert not result.can_submit and result.decision == "reject"
        if key == LAYERS and not options:
            assert any("six layers" in warning for warning in result.warnings)


def test_missing_tier_never_uses_base_rate():
    pricing = PricingRegistry()
    rule = pricing.get_rule(BASE).model_copy(deep=True)
    del rule.multipliers["resolution"]["8k"]
    incomplete = PricingRegistry.from_rules([rule])
    for model, options in [(BASE, {"resolution": "8K"}), (BASE, {"resolution": "12K"})]:
        estimate = incomplete.estimate(model, options)
        assert not estimate.has_numeric_estimate and estimate.estimated_credits is None
    assert not pricing.estimate(UPSCALE, {"resolution": "1K"}).has_numeric_estimate


def test_missing_middle_layer_cannot_publish_success(tmp_path):
    def respond(request):
        if request.url.path == "/1.png":
            return httpx.Response(503)
        buffer = io.BytesIO()
        Image.new("RGBA", (32, 32)).save(buffer, "PNG")
        return httpx.Response(200, content=buffer.getvalue())

    paths = [tmp_path / f"{i}.png" for i in range(3)]
    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        client = DownloadClient(KieSettings(trusted_download_hosts=["tempfile.redpandaai.co"]), http)
        for index in (0, 2):
            client.download_to_path(HOST + paths[index].name, str(paths[index]))
        with pytest.raises(httpx.HTTPStatusError):
            client.download_to_path(HOST + paths[1].name, str(paths[1]))
    assert not paths[1].exists() and not list(tmp_path.glob("*.part"))
    outputs = [ArtifactSource(kind="image", role="output", source_path=str(path)) for path in paths]
    with pytest.raises(FileNotFoundError):
        create_run_artifact(RunArtifactCreateRequest(
            status="succeeded", model_key=LAYERS, outputs=outputs,
        ), output_root=tmp_path / "runs")
    assert not list(tmp_path.rglob("manifest.json"))
    assert not list(tmp_path.rglob("run.json"))
