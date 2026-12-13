import os
from pathlib import Path
from typing import Optional

import pytest

from kie_api import (
    download_output_file,
    prepare_request_for_submission,
    submit_prepared_request,
    validate_request,
    wait_for_task,
)
from kie_api.clients import CreditsClient, UploadClient
from kie_api.config import KieSettings
from kie_api.enums import JobState, ValidationState
from kie_api.models import RawUserRequest
from kie_api.registry.loader import load_registry


pytestmark = pytest.mark.smoke


def _require_live_smoke() -> None:
    if os.getenv("KIE_RUN_LIVE_SMOKE") != "1":
        pytest.skip("Set KIE_RUN_LIVE_SMOKE=1 to enable live smoke tests.")
    if not os.getenv("KIE_API_KEY"):
        pytest.skip("KIE_API_KEY is required for live smoke tests.")


def _require_live_submit_smoke() -> None:
    _require_live_smoke()
    if os.getenv("KIE_SMOKE_ALLOW_SUBMIT") != "1":
        pytest.skip("Set KIE_SMOKE_ALLOW_SUBMIT=1 to run live submit/status smoke tests.")
    model_key = os.getenv("KIE_SMOKE_SUBMIT_MODEL_KEY", "nano-banana-2")
    if not model_key.startswith("nano-banana"):
        pytest.skip("This pass is intentionally limited to low-cost image models.")


def test_live_credit_balance_smoke() -> None:
    _require_live_smoke()
    client = CreditsClient(KieSettings.from_env())

    result = client.get_balance()

    assert result.success is True
    assert result.raw_response is not None


@pytest.mark.parametrize("flavor", ["flare", "sunburst"])
def test_live_gpt_image_25_generation_and_edit(flavor: str, tmp_path: Path) -> None:
    """Two 1K tasks per flavor, using the generated image as the edit reference."""
    _require_live_smoke()
    if os.getenv("KIE_SMOKE_ALLOW_GPT_IMAGE_25") != "1":
        pytest.skip("Set KIE_SMOKE_ALLOW_GPT_IMAGE_25=1 for GPT Image 2.5 smoke tests.")

    from PIL import Image

    registry = load_registry()
    settings = KieSettings.from_env()
    balance = CreditsClient(settings).get_balance()
    assert balance.success and balance.available_credits is not None
    assert balance.available_credits >= 12, "Each flavor needs an estimated 12 credits."
    source = None
    for mode in ("text-to-image", "image-to-image"):
        model_key = f"gpt-image-2-5-{flavor}-{mode}"
        validation = validate_request(
            RawUserRequest(
                model_key=model_key,
                prompt=(
                    "A blue ceramic mug on a plain cream background, soft studio lighting."
                    if source is None
                    else "Change only the mug to red; preserve shape, framing and lighting."
                ),
                prompt_policy="off",
                images=[str(source)] if source else [],
                options={"aspect_ratio": "1:1", "resolution": "1K"},
            ),
            registry,
        )
        assert validation.state in {
            ValidationState.READY, ValidationState.READY_WITH_DEFAULTS,
            ValidationState.READY_WITH_WARNING,
        }
        prepared = prepare_request_for_submission(validation, registry=registry, settings=settings)
        submission = submit_prepared_request(prepared, registry=registry, settings=settings)
        assert submission.success and submission.task_id
        # Print immediately so an interrupted test can be investigated without resubmitting.
        print(f"{model_key} task: {submission.task_id}", flush=True)
        status = wait_for_task(
            submission.task_id, settings=settings,
            poll_interval_seconds=settings.wait_poll_interval_seconds,
            timeout_seconds=min(settings.wait_timeout_seconds, 600.0),
        ).final_status
        assert status is not None and status.state == JobState.SUCCEEDED
        assert status.output_urls
        source = tmp_path / f"{model_key}.png"
        download = download_output_file(status.output_urls[0], str(source), settings=settings)
        assert download.http_status == 200
        with Image.open(source) as image:
            image.load()
            assert image.width > 0 and image.height > 0


def test_live_upload_from_url_smoke() -> None:
    _require_live_smoke()
    source_url = os.getenv("KIE_SMOKE_UPLOAD_SOURCE_URL")
    if not source_url:
        pytest.skip("Set KIE_SMOKE_UPLOAD_SOURCE_URL to run the upload smoke test.")

    client = UploadClient(KieSettings.from_env())
    result = client.upload_from_url(source_url)

    assert result.success is True
    assert result.file_url or result.download_url


@pytest.fixture(scope="module")
def live_submitted_task_id() -> str:
    _require_live_submit_smoke()

    registry = load_registry()
    settings = KieSettings.from_env()
    model_key = os.getenv("KIE_SMOKE_SUBMIT_MODEL_KEY", "nano-banana-2")
    prompt = os.getenv(
        "KIE_SMOKE_PROMPT",
        "Generate a simple square product hero image with soft studio lighting.",
    )
    source_url = os.getenv("KIE_SMOKE_UPLOAD_SOURCE_URL")

    raw_request = RawUserRequest(
        model_key=model_key,
        prompt=prompt,
        images=[source_url] if source_url else [],
        options={"aspect_ratio": "1:1", "output_format": "jpg"},
    )
    validation = validate_request(raw_request, registry)
    if validation.normalized_request is None or validation.state not in {
        ValidationState.READY,
        ValidationState.READY_WITH_DEFAULTS,
        ValidationState.READY_WITH_WARNING,
    }:
        pytest.skip(f"Smoke request did not validate cleanly: {validation.state}")

    prepared = prepare_request_for_submission(
        validation,
        registry=registry,
        settings=settings,
    )
    result = submit_prepared_request(prepared, registry=registry, settings=settings)
    return result.task_id


def test_live_submit_smoke(live_submitted_task_id: str) -> None:
    assert live_submitted_task_id


def test_live_status_smoke(live_submitted_task_id: str) -> None:
    _require_live_smoke()
    settings = KieSettings.from_env()
    result = wait_for_task(
        live_submitted_task_id,
        settings=settings,
        poll_interval_seconds=settings.wait_poll_interval_seconds,
        timeout_seconds=min(settings.wait_timeout_seconds, 300.0),
    ).final_status

    assert result is not None
    assert result.task_id == live_submitted_task_id
    assert result.provider_status is not None


def _run_live_seedance_smoke(
    model_key: str,
    prompt_env: str,
    tmp_path: Path,
    *,
    reference_video_path: Optional[str] = None,
) -> None:
    source_url = os.getenv("KIE_SMOKE_SEEDANCE_FIRST_FRAME_URL")
    if not source_url and not reference_video_path:
        pytest.skip("Set a Seedance first-frame URL or reference-video path for smoke tests.")

    media_inputs = (
        {
            "videos": [
                {
                    "path": reference_video_path,
                    "role": "reference",
                    "duration_seconds": float(
                        os.getenv("KIE_SMOKE_SEEDANCE_25_REFERENCE_VIDEO_DURATION", "5.05")
                    ),
                }
            ]
        }
        if reference_video_path
        else {"images": [{"url": source_url, "role": "first_frame"}]}
    )

    registry = load_registry()
    settings = KieSettings.from_env()
    validation = validate_request(
        RawUserRequest(
            model_key=model_key,
            prompt=os.getenv(
                prompt_env,
                "Animate from this first frame with a gentle cinematic push-in.",
            ),
            **media_inputs,
            options={
                "duration": 4,
                "resolution": "480p",
                "generate_audio": False,
                **({"nsfw_checker": False} if model_key == "seedance-2.5" else {}),
            },
        ),
        registry,
    )
    if validation.normalized_request is None or validation.state not in {
        ValidationState.READY,
        ValidationState.READY_WITH_DEFAULTS,
        ValidationState.READY_WITH_WARNING,
    }:
        pytest.skip(f"Seedance smoke request did not validate cleanly: {validation.state}")

    prepared = prepare_request_for_submission(validation, registry=registry, settings=settings)
    submission = submit_prepared_request(prepared, registry=registry, settings=settings)
    status = wait_for_task(
        submission.task_id,
        settings=settings,
        poll_interval_seconds=settings.wait_poll_interval_seconds,
        timeout_seconds=min(settings.wait_timeout_seconds, 600.0),
    ).final_status

    assert submission.task_id
    assert status is not None
    assert status.task_id == submission.task_id
    assert status.state == JobState.SUCCEEDED
    assert status.output_urls

    download = download_output_file(
        status.output_urls[0],
        str(tmp_path / f"{model_key}-smoke-output.mp4"),
        settings=settings,
    )
    assert download.http_status == 200
    assert Path(download.destination_path).stat().st_size > 0
    print(f"Seedance smoke task: {submission.task_id}")
    print(f"Seedance smoke output: {download.destination_path}")


def test_live_seedance_first_frame_submit_smoke(tmp_path: Path) -> None:
    _require_live_smoke()
    if os.getenv("KIE_SMOKE_ALLOW_SEEDANCE") != "1":
        pytest.skip("Set KIE_SMOKE_ALLOW_SEEDANCE=1 to run Seedance 2.0 smoke tests.")
    _run_live_seedance_smoke("seedance-2.0", "KIE_SMOKE_SEEDANCE_PROMPT", tmp_path)


def test_live_seedance_25_reference_video_submit_smoke(tmp_path: Path) -> None:
    _require_live_smoke()
    if os.getenv("KIE_SMOKE_ALLOW_SEEDANCE_25") != "1":
        pytest.skip("Set KIE_SMOKE_ALLOW_SEEDANCE_25=1 to run Seedance 2.5 smoke tests.")
    reference_video_path = os.getenv("KIE_SMOKE_SEEDANCE_25_REFERENCE_VIDEO_PATH")
    if not reference_video_path:
        pytest.skip(
            "Set KIE_SMOKE_SEEDANCE_25_REFERENCE_VIDEO_PATH to run the lower-cost video-reference smoke."
        )
    _run_live_seedance_smoke(
        "seedance-2.5",
        "KIE_SMOKE_SEEDANCE_25_PROMPT",
        tmp_path,
        reference_video_path=reference_video_path,
    )


def test_live_suno_prompt_mode_submit_smoke() -> None:
    _require_live_smoke()
    if os.getenv("KIE_SMOKE_ALLOW_SUNO") != "1":
        pytest.skip("Set KIE_SMOKE_ALLOW_SUNO=1 to run Suno music smoke tests.")
    callback_url = os.getenv("KIE_SMOKE_SUNO_CALLBACK_URL")
    if not callback_url:
        pytest.skip("Set KIE_SMOKE_SUNO_CALLBACK_URL for the Suno smoke test.")

    registry = load_registry()
    settings = KieSettings.from_env()
    validation = validate_request(
        RawUserRequest(
            model_key="suno-generate-music",
            prompt=os.getenv(
                "KIE_SMOKE_SUNO_PROMPT",
                "A short bright synth pop chorus with a driving bassline.",
            ),
            options={"suno_model": os.getenv("KIE_SMOKE_SUNO_MODEL", "V5")},
            callback_url=callback_url,
        ),
        registry,
    )
    if validation.normalized_request is None or validation.state not in {
        ValidationState.READY,
        ValidationState.READY_WITH_DEFAULTS,
        ValidationState.READY_WITH_WARNING,
    }:
        pytest.skip(f"Suno smoke request did not validate cleanly: {validation.state}")

    prepared = prepare_request_for_submission(validation, registry=registry, settings=settings)
    submission = submit_prepared_request(prepared, registry=registry, settings=settings)
    status = wait_for_task(
        submission.task_id,
        model_key="suno-generate-music",
        registry=registry,
        settings=settings,
        poll_interval_seconds=settings.wait_poll_interval_seconds,
        timeout_seconds=min(settings.wait_timeout_seconds, 900.0),
    ).final_status

    assert submission.task_id
    assert status is not None
    assert status.task_id == submission.task_id


def _nano_banana_3_cases(source):
    return [
        (RawUserRequest(
            model_key="nano-banana-3",
            prompt="Square product photo. One red ceramic mug on the left and one blue ball on "
                   "the right, separated by a gap on an empty cream tabletop. No text.",
            options={"aspect_ratio": "1:1", "output_format": "png"},
        ), 4, 1),
        (RawUserRequest(
            model_key="nano-banana-3-layer-decomposition", images=[source],
            options={"num_layers": 3, "layer_prompts": ["empty cream tabletop", "red mug", "blue ball"]},
        ), 12, 3),
        (RawUserRequest(
            model_key="nano-banana-3-segment", images=[source], options={"objects": ["red mug"]},
        ), 4, 1),
        (RawUserRequest(
            model_key="nano-banana-3-upscale", images=[source], options={"output_format": "png"},
        ), 6, 1),
    ]


def test_live_nano_banana_3_family(tmp_path):
    """Opt-in paid chain. Stop on the first discrepancy and never resubmit a task."""
    from PIL import Image
    from kie_api import (
        build_submission_payload, create_run_artifact, download_output_file,
        get_credit_balance, run_preflight,
    )
    from kie_api.artifacts.models import ArtifactSource, RunArtifactCreateRequest

    _require_live_smoke()
    if os.getenv("KIE_SMOKE_ALLOW_SUBMIT") != "1" or os.getenv("KIE_SMOKE_NB3_FAMILY") != "1":
        pytest.skip("Set KIE_SMOKE_ALLOW_SUBMIT and KIE_SMOKE_NB3_FAMILY to 1 for four paid jobs.")
    settings = KieSettings.from_env()
    registry = load_registry()
    remaining = 26
    source = tmp_path / "source.png"
    for request, expected, count in _nano_banana_3_cases(source):
        balance = get_credit_balance(settings).available_credits
        assert balance is not None and balance >= expected
        preflight = run_preflight(
            request, registry=registry, settings=settings, remaining_credits=min(remaining, balance),
            confirmation_granted=True,
        )
        assert preflight.can_submit and preflight.estimated_cost.estimated_credits == expected
        prepared = prepare_request_for_submission(request, registry=registry, settings=settings)
        payload = build_submission_payload(prepared, registry=registry, settings=settings)
        assert payload["model"] == request.model_key
        task = submit_prepared_request(prepared, registry=registry, settings=settings)
        result = wait_for_task(task.task_id, model_key=request.model_key, settings=settings,
                               registry=registry, timeout_seconds=600).final_status
        assert result is not None and result.state == "succeeded"
        usage = result.raw_response["data"].get("creditsConsumed")
        print(request.model_key, "outputs", len(result.output_urls), "credits", usage)
        assert usage is not None and float(usage) == expected
        remaining -= expected
        assert len(result.output_urls) == count
        outputs = []
        dimensions = set()
        for index, url in enumerate(result.output_urls):
            path = source if request.model_key == "nano-banana-3" else tmp_path / f"{request.model_key}-{index}.png"
            download_output_file(url, str(path), settings=settings)
            with Image.open(path) as image:
                assert image.format == "PNG"
                dimensions.add(image.size)
                alpha = image.convert("RGBA").getchannel("A").getextrema()
                print("image", index, image.size, image.mode, "alpha", alpha)
                if index or request.model_key.endswith("-segment"):
                    assert alpha[0] == 0 and alpha[1] > 0
                elif count > 1:
                    assert alpha == (255, 255)
                if request.model_key.endswith("-upscale"):
                    with Image.open(source) as original:
                        assert image.width > original.width and image.height > original.height
            outputs.append(ArtifactSource(kind="image", role="output", source_path=str(path)))
        assert len(dimensions) == 1
        run = create_run_artifact(RunArtifactCreateRequest(
            status="succeeded", model_key=request.model_key, outputs=outputs,
        ), output_root=tmp_path / "artifacts")
        assert len(run.outputs) == count
    assert remaining == 0
