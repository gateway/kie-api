# Copyright 2026 Gateway. Noncommercial use. See repository LICENSE.
import json
from pathlib import Path

import httpx
import pytest

from kie_api import (
    build_submission_payload,
    prepare_request_for_submission,
    validate_request,
)
from kie_api.adapters.market import normalize_market_status_response
from kie_api.clients.download import DownloadClient
from kie_api.config import KieSettings
from kie_api.models import RawUserRequest
from kie_api.registry.loader import load_registry
from kie_api.services.pricing import PricingRegistry
from kie_api.services.prompt_enhancer import PromptEnhancer

SEED, WAN, PRIME = "seedance-2.6", "happywan", "happywan-prime"
MODELS = [SEED, WAN, PRIME]
HOST = "https://tempfile.redpandaai.co/"
FIRST = {"url": HOST + "start.jpg", "role": "first_frame"}
LAST = {"url": HOST + "end.jpg", "role": "last_frame"}
REF = {"url": HOST + "look.jpg", "role": "reference"}
VIDEO = {"url": HOST + "move.mp4", "role": "reference", "duration_seconds": 5}
AUDIO = {"url": HOST + "sound.wav", "role": "reference", "duration_seconds": 4}


@pytest.fixture(scope="module")
def registry():
    return load_registry()


@pytest.mark.parametrize("key,provider,credits", [
    (SEED, "bytedance/seedance-2-6", 266),
    (WAN, "happywan/video", 80),
    (PRIME, "happywan/video-prime", 112),
])
def test_text_contract(registry, key, provider, credits):
    raw = RawUserRequest(model_key=key, prompt="A sailboat", prompt_policy="preview",
                         options={"duration": 4, "resolution": "720p"})
    request = validate_request(raw, registry).normalized_request
    assert request.task_mode == "text_to_video"
    assert PromptEnhancer(registry).resolve_context(request).resolved_preset_key.endswith("_t2v_v1")
    payload = build_submission_payload(request, registry)
    assert payload["model"] == provider
    expected = {
        "prompt": "A sailboat", "duration": 4, "aspect_ratio": "adaptive",
        "return_last_frame": False, "nsfw_checker": True, "output_format": "mp4",
    }
    if key == SEED:
        expected.update(resolution="720p", generate_audio=False, web_search=False)
    else:
        expected.update(resolution="720P", audio=True, reference_task_type="auto")
        if key == PRIME:
            expected["dynamic_range"] = "sdr"
    assert payload["input"] == expected
    assert PricingRegistry().estimate_request(request).estimated_credits == credits


@pytest.mark.parametrize("key", MODELS)
@pytest.mark.parametrize("images", [[FIRST], [FIRST, LAST], [LAST]])
def test_endpoints(registry, key, images):
    raw = RawUserRequest(model_key=key, prompt="pan" if key == SEED else None, images=images,
                         prompt_policy="preview", options={"duration": 4})
    result = validate_request(raw, registry)
    if key == SEED and images == [LAST]:
        assert result.errors
        return
    data = build_submission_payload(result, registry)["input"]
    assert data.get("first_frame_url") == (FIRST["url"] if FIRST in images else None)
    assert data.get("last_frame_url") == (LAST["url"] if LAST in images else None)
    context = PromptEnhancer(registry).resolve_context(result.normalized_request)
    assert context.resolved_preset_key.endswith("_first_last_frame_v1" if LAST in images else "_first_frame_v1")


@pytest.mark.parametrize("key,credits", [(SEED, 364.5), (WAN, 180), (PRIME, 196)])
@pytest.mark.parametrize("task", ["reference", "edit", "extend"])
def test_reference_contract(registry, key, credits, task):
    field = "omni_reference_task_type" if key == SEED else "reference_task_type"
    raw = RawUserRequest(model_key=key, prompt="A sailboat", prompt_policy="preview",
                         videos=[VIDEO], images=[REF], audios=[AUDIO],
                         options={field: task, "resolution": "720p", "duration": -1 if task == "edit" else 4})
    result = validate_request(raw, registry)
    request = result.normalized_request
    assert request.task_mode == "reference_to_video"
    data = build_submission_payload(result, registry)["input"]
    assert data[field] == task
    for kind, item in zip(("image", "video", "audio"), (REF, VIDEO, AUDIO)):
        assert data[f"reference_{kind}_urls"] == [item["url"]]
    context = PromptEnhancer(registry).resolve_context(request)
    assert context.resolved_preset_key.endswith("_multimodal_reference_v1")
    assert ("@video1" if key == SEED else "Video1") in context.rendered_system_prompt
    if task != "edit":
        estimate = PricingRegistry().estimate_request(request)
        assert estimate.estimated_credits == pytest.approx(credits)
        assert estimate.estimated_cost_usd == pytest.approx(credits / 200)


@pytest.mark.parametrize("key,options,media", [
    (SEED, {"resolution": "480p"}, {}),
    (SEED, {"omni_reference_task_type": "auto"}, {}),
    (SEED, {"duration": -1, "omni_reference_task_type": "edit"}, {"videos": [dict(VIDEO, duration_seconds=3)]}),
    (SEED, {"duration": 31}, {}),
    (WAN, {"resolution": "4K"}, {}),
    (WAN, {"dynamic_range": "sdr"}, {}),
    (WAN, {"reference_task_type": "extend"}, {"images": [REF]}),
    (PRIME, {"reference_task_type": "edit"}, {"videos": [VIDEO]}),
    (PRIME, {"reference_task_type": "extend", "aspect_ratio": "16:9"}, {"videos": [VIDEO]}),
    (PRIME, {"dynamic_range": "hdr"}, {}),
    (PRIME, {"aspect_ratio": "UHD"}, {}),
    (PRIME, {"resolution": "4K", "aspect_ratio": "DCI"}, {"images": [FIRST]}),
    (PRIME, {"resolution": "4K", "output_format": "mov"}, {}),
    (WAN, {"duration": 1}, {}),
    (PRIME, {"duration": 46}, {}),
])
def test_invalid_combinations(registry, key, options, media):
    raw = RawUserRequest(model_key=key, prompt="pan", options={"duration": 4, **options}, **media)
    assert validate_request(raw, registry).errors


@pytest.mark.parametrize("key", MODELS)
def test_limits(registry, key):
    def check(prompt="pan", **media):
        return validate_request(RawUserRequest(model_key=key, prompt=prompt, options={"duration": 4}, **media), registry)
    count, seconds, chars = (30, 30, 20480) if key == SEED else (50, 45, 20000)
    assert check(prompt=None).missing_inputs
    assert not check(prompt="a" * chars, images=[REF] * count).errors
    assert check(prompt="a" * (chars + 1)).errors
    assert check(images=[REF] * (count + 1)).errors
    assert check(images=[FIRST], audios=[AUDIO]).errors
    assert check(videos=[dict(VIDEO, role="last_frame")]).errors
    for field, item in (("videos", VIDEO), ("audios", AUDIO)):
        assert check(**{field: [dict(item, duration_seconds=seconds), item]}).errors
        assert check(**{field: [dict(item, duration_seconds=2)] * 11}).errors


def test_asset_and_prime_pricing(registry):
    raw = RawUserRequest(model_key=SEED, prompt="pan", images=[dict(FIRST, url="asset://start")],
                         options={"duration": 4, "resolution": "4K"})
    prepared = prepare_request_for_submission(raw, registry)
    assert not prepared.upload_results
    assert build_submission_payload(prepared, registry)["input"]["resolution"] == "4k"
    prime = RawUserRequest(model_key=PRIME, videos=[dict(VIDEO, duration_seconds=None)],
                           options={"dynamic_range": "hdr", "resolution": "4K", "aspect_ratio": "DCI"})
    result = validate_request(prime, registry)
    assert build_submission_payload(result, registry)["input"]["dynamic_range"] == "hdr"
    assert PricingRegistry().estimate_request(result.normalized_request).estimated_credits == 45 * (118 + 62)


@pytest.mark.parametrize("frame_array", [False, True])
def test_video_and_last_frame_download(tmp_path, frame_array):
    video, frame = HOST + "output.mp4", HOST + "last.jpg"
    status = normalize_market_status_response({"code": 200, "data": {
        "taskId": "video", "state": "success", "resultJson": json.dumps({
            "resultUrls": [video], "lastFrameUrl": [frame] if frame_array else frame,
        }),
    }})
    assert status.output_urls == [video, frame]
    def respond(request):
        return httpx.Response(200, content=request.url.path.encode())
    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        client = DownloadClient(KieSettings(trusted_download_hosts=["tempfile.redpandaai.co"]), http)
        for url in status.output_urls:
            path = tmp_path / Path(url).name
            client.download_to_path(url, str(path))
            assert path.read_bytes() == ("/" + path.name).encode()


@pytest.mark.parametrize("key,limit", [(SEED, 20480), (WAN, 20000), (PRIME, 20000)])
def test_effective_transmitted_prompt(registry, key, limit):
    request = validate_request(RawUserRequest(model_key=key, prompt="short", options={"duration": 4}), registry).normalized_request
    request.final_prompt_used = "x" * (limit + 1)
    assert any(item.code == "prompt_too_long" for item in validate_request(request, registry).impossible_inputs)
    request.final_prompt_used = "x" * limit
    assert not validate_request(request, registry).errors
    assert build_submission_payload(request, registry)["input"]["prompt"] == request.final_prompt_used
    request.final_prompt_used = "   "
    assert validate_request(request, registry).missing_inputs
    request.final_prompt_used = ""
    assert build_submission_payload(request, registry)["input"]["prompt"] == "short"
    request.prompt = None
    request.final_prompt_used = "enhanced"
    assert not validate_request(request, registry).missing_inputs
    if key != SEED:
        request = validate_request(RawUserRequest(model_key=key, images=[FIRST]), registry).normalized_request
        request.final_prompt_used = "  "
        assert not validate_request(request, registry).missing_inputs
        assert "prompt" not in build_submission_payload(request, registry)["input"]


@pytest.mark.parametrize("key", MODELS)
def test_preflight_uses_input_seconds_and_confirmation(key, registry):
    from kie_api.enums import GuardDecision
    from kie_api.services.preflight import PreflightService
    request = validate_request(RawUserRequest(model_key=key, prompt="Scene", videos=[VIDEO], options={"duration": 4, "resolution": "720p"}), registry).normalized_request
    settings = KieSettings(confirm_credit_threshold=150)
    service = PreflightService(settings=settings)
    assert service.evaluate(request, remaining_credits=100).decision == GuardDecision.REJECT
    assert service.evaluate(request, remaining_credits=10000).decision == GuardDecision.REQUIRE_CONFIRMATION
    assert service.evaluate(request, remaining_credits=10000, confirmation_granted=True).decision == GuardDecision.ALLOW
