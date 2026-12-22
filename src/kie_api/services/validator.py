# Copyright 2026 Gateway. Noncommercial use. See repository LICENSE.
"""Validate normalized requests against explicit model specs."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, List

from .._video_models import FRAME_REFERENCE_MODELS, HAPPYWAN, REFERENCE_TASK_MODELS
from .. import _gpt_image_2_6 as gpt26
from ..enums import MediaRole, OptionType, TaskMode, ValidationState
from ..models import (
    InvalidInput,
    MediaReference,
    MissingInput,
    NormalizedRequest,
    ValidationMessage,
    ValidationResult,
)
from ..registry.loader import SpecRegistry
from . import nano_banana_3



class RequestValidator:
    """Validate normalized requests and return structured recoverable gaps."""

    def __init__(self, registry: SpecRegistry):
        self.registry = registry

    def validate(self, request: NormalizedRequest) -> ValidationResult:
        spec = self.registry.get_model(request.model_key)
        missing_inputs: List[MissingInput] = []
        normalized = deepcopy(request)
        _apply_value_aliases(spec.options, normalized.options)
        defaulted_fields = deepcopy(normalized.defaulted_fields)
        warning_details: List[ValidationMessage] = []
        impossible_inputs = gpt26.validate_edit_roles(normalized)
        is_gpt26 = request.model_key in gpt26.MODEL_KEYS

        if spec.key in nano_banana_3.MODELS:
            nano_banana_3.validate(normalized, spec, impossible_inputs, missing_inputs)

        if request.task_mode not in spec.task_modes:
            impossible_inputs.append(
                InvalidInput(
                    field="task_mode",
                    code="unsupported_task_mode",
                    message=f"{request.model_key} does not support task mode {request.task_mode}.",
                    received=str(request.task_mode),
                )
            )

        effective_prompt = (request.final_prompt_used or request.prompt) if spec.key in REFERENCE_TASK_MODELS else request.prompt
        needs_text = spec.key in HAPPYWAN and not (request.images or request.videos or request.audios)
        if (spec.prompt.required or needs_text) and not (effective_prompt or "").strip():
            if not (
                request.model_key in {"kling-3.0-t2v", "kling-3.0-i2v"}
                and normalized.options.get("multi_shots") is True
            ):
                missing_inputs.append(
                    MissingInput(field="prompt", message="A prompt is required for this model.")
                )
        if (effective_prompt or "").strip():
            prompt_length = len(effective_prompt or "")
            if spec.prompt.min_chars is not None and prompt_length < spec.prompt.min_chars:
                impossible_inputs.append(
                    InvalidInput(
                        field="prompt",
                        code="prompt_too_short",
                        message=f"Prompt must be at least {spec.prompt.min_chars} characters.",
                        received=prompt_length,
                    )
                )
            if spec.prompt.max_chars is not None and prompt_length > spec.prompt.max_chars:
                impossible_inputs.append(
                    InvalidInput(
                        field="prompt",
                        code="prompt_too_long",
                        message=f"Prompt must be {spec.prompt.max_chars} characters or fewer.",
                        received=prompt_length,
                    )
                )

        media_collections = {
            "image": normalized.images,
            "video": normalized.videos,
            "audio": normalized.audios,
        }
        if is_gpt26 and request.task_mode == TaskMode.IMAGE_EDIT:
            media_collections["image"] = gpt26.reference_images(normalized)
            impossible_inputs.extend(gpt26.validate_edit_images(normalized, spec))
            if any(item.url and not item.path for item in normalized.images):
                warning_details.append(ValidationMessage(
                    field="images",
                    code="remote_image_bytes_unverified",
                    message="Hosted image bytes and alignment are checked at submission; dry runs cannot verify them.",
                ))

        for media_name, count_spec in spec.inputs.items():
            current_count = len(media_collections[media_name])
            if current_count < count_spec.required_min:
                missing_inputs.append(
                    MissingInput(
                        field=media_name,
                        message=(
                            f"{spec.label} requires at least {count_spec.required_min} {media_name} "
                            f"input(s)."
                        ),
                        media_type=media_name,
                        min_count=count_spec.required_min,
                        current_count=current_count,
                    )
                )
            if count_spec.required_max is not None and current_count > count_spec.required_max:
                impossible_inputs.append(
                    InvalidInput(
                        field=media_name,
                        code="too_many_media_inputs",
                        message=(
                            f"{spec.label} accepts at most {count_spec.required_max} {media_name} "
                            f"input(s), received {current_count}."
                        ),
                        received=current_count,
                    )
                )

        if request.model_key == "kling-3.0-i2v":
            image_count = len(normalized.images)
            if image_count == 1:
                normalized.debug["frame_guidance_mode"] = "start_frame"
            elif image_count == 2:
                normalized.debug["frame_guidance_mode"] = "first_last_frames"
                if normalized.options.get("aspect_ratio") is not None:
                    impossible_inputs.append(
                        InvalidInput(
                            field="aspect_ratio",
                            code="aspect_ratio_not_allowed_with_first_last_frames",
                            message=(
                                "Kling 3.0 Image to Video does not allow 'aspect_ratio' when both "
                                "first and last frame images are provided."
                            ),
                            received=normalized.options.get("aspect_ratio"),
                        )
                    )
            if normalized.options.get("multi_shots") is True and image_count > 1:
                impossible_inputs.append(
                    InvalidInput(
                        field="image",
                        code="too_many_images_for_kling_multi_shot",
                        message=(
                            "Kling 3.0 multi-shot mode only supports a single first-frame image."
                        ),
                        received=image_count,
                    )
                )

        if request.model_key in FRAME_REFERENCE_MODELS:
            check_durations = spec.key == "seedance-2.5" or spec.key in REFERENCE_TASK_MODELS
            seedance_label = spec.label
            max_reference_images = spec.inputs["image"].required_max
            max_reference_videos = spec.inputs["video"].required_max
            max_reference_audios = spec.inputs["audio"].required_max
            constraints = spec.input_constraints
            video_total_duration_limit = (
                constraints.video_total_duration_max_seconds if constraints else None
            )
            audio_total_duration_limit = (
                constraints.audio_total_duration_max_seconds if constraints else None
            )
            first_frame_images = _media_with_role(normalized.images, MediaRole.FIRST_FRAME)
            last_frame_images = _media_with_role(normalized.images, MediaRole.LAST_FRAME)
            reference_images = _media_with_role(normalized.images, MediaRole.REFERENCE)
            reference_videos = _media_with_role(normalized.videos, MediaRole.REFERENCE)
            reference_audios = _media_with_role(normalized.audios, MediaRole.REFERENCE)
            has_reference_media = bool(reference_images or reference_videos or reference_audios)
            has_frame_mode = bool(first_frame_images or last_frame_images)

            if spec.key in REFERENCE_TASK_MODELS:
                options = normalized.options
                task_field = "reference_task_type" if spec.key in HAPPYWAN else "omni_reference_task_type"
                task = options.get(task_field)
                ratio = options.get("aspect_ratio")
                invalid = self._invalid_option
                if normalized.multi_prompt:
                    impossible_inputs.append(invalid(
                        "multi_prompt", "unsupported_option", f"{spec.label} takes a single prompt.", None
                    ))
                if task is not None and not has_reference_media and (
                    spec.key == "seedance-2.6" or task != "auto"
                ):
                    impossible_inputs.append(invalid(
                        task_field, "references_required", f"{task_field} requires reference media.", task
                    ))
                if task in ("edit", "extend"):
                    if not reference_videos:
                        impossible_inputs.append(invalid(
                            task_field, "video_required", f"{task} requires a reference video.", task
                        ))
                    if ratio != "adaptive":
                        impossible_inputs.append(invalid(
                            "aspect_ratio", "adaptive_required", f"{task} requires adaptive aspect ratio.", ratio
                        ))
                    if task == "edit" and options.get("duration") != -1:
                        impossible_inputs.append(invalid(
                            "duration", "auto_duration_required", "Editing requires duration -1.", options.get("duration")
                        ))

                video_min = 4 if spec.key == "seedance-2.6" and task == "edit" else constraints.video_duration_min_seconds
                for field, items, minimum, maximum in (
                    ("videos", reference_videos, video_min, constraints.video_duration_max_seconds),
                    ("audios", reference_audios, constraints.audio_duration_min_seconds, constraints.audio_duration_max_seconds),
                ):
                    for item in items:
                        seconds = item.duration_seconds
                        if seconds is not None and not minimum <= seconds <= maximum:
                            impossible_inputs.append(invalid(
                                field, "invalid_reference_duration",
                                f"Each reference in {field} must be {minimum} to {maximum} seconds.", seconds
                            ))

                if spec.key == "happywan-prime":
                    is_4k = options.get("resolution") == "4K"
                    if options.get("dynamic_range") == "hdr" and not is_4k:
                        impossible_inputs.append(invalid(
                            "dynamic_range", "hdr_requires_4k", "HDR requires 4K.", "hdr"
                        ))
                    if is_4k and options.get("output_format") != "mp4":
                        impossible_inputs.append(invalid(
                            "output_format", "mp4_required", "4K requires MP4.", options.get("output_format")
                        ))
                    if ratio in ("UHD", "DCI") and (not is_4k or has_frame_mode):
                        impossible_inputs.append(invalid(
                            "aspect_ratio", "invalid_4k_ratio", "UHD and DCI require 4K without frame inputs.", ratio
                        ))

                invalid_roles = [
                    item for item in normalized.images
                    if item.role not in (MediaRole.FIRST_FRAME, MediaRole.LAST_FRAME, MediaRole.REFERENCE)
                ] + [item for item in normalized.videos + normalized.audios if item.role != MediaRole.REFERENCE]

            else:
                invalid_roles = [
                    item for item in normalized.images + normalized.videos + normalized.audios
                    if item.role is None
                ]

            if invalid_roles:
                impossible_inputs.append(
                    InvalidInput(
                        field="media",
                        code="seedance_media_role_required",
                        message=(
                            f"{seedance_label} images require first_frame, last_frame, or reference. "
                            "Video and audio require reference."
                        ),
                        received=[item.model_dump() for item in invalid_roles],
                    )
                )

            if normalized.task_mode == TaskMode.TEXT_TO_VIDEO and (
                normalized.images or normalized.videos or normalized.audios
            ):
                impossible_inputs.append(
                    InvalidInput(
                        field="task_mode",
                        code="seedance_text_to_video_cannot_include_media",
                        message=(
                            f"{seedance_label} text-to-video requests cannot include "
                            "first/last frame inputs or reference media."
                        ),
                        received=normalized.task_mode.value,
                    )
                )

            if normalized.task_mode == TaskMode.REFERENCE_TO_VIDEO and not (
                normalized.images or normalized.videos or normalized.audios
            ):
                missing_inputs.append(
                    MissingInput(
                        field="media",
                        message=(
                            f"{seedance_label} reference-to-video requests require a first "
                            "frame, first+last frames, or reference media."
                        ),
                    )
                )

            if has_frame_mode and has_reference_media:
                impossible_inputs.append(
                    InvalidInput(
                        field="images",
                        code="seedance_frames_and_references_are_mutually_exclusive",
                        message=(
                            f"{seedance_label} does not allow first/last frame guidance "
                            "together with multimodal reference assets."
                        ),
                        received={
                            "first_frame_count": len(first_frame_images),
                            "last_frame_count": len(last_frame_images),
                            "reference_image_count": len(reference_images),
                            "reference_video_count": len(reference_videos),
                            "reference_audio_count": len(reference_audios),
                        },
                    )
                )

            if last_frame_images and not first_frame_images and spec.key not in HAPPYWAN:
                impossible_inputs.append(
                    InvalidInput(
                        field="images",
                        code="seedance_last_frame_requires_first_frame",
                        message=(
                            f"{seedance_label} requires a first-frame image when a "
                            "last-frame image is provided."
                        ),
                        received={"last_frame_count": len(last_frame_images)},
                    )
                )

            if len(first_frame_images) > 1:
                impossible_inputs.append(
                    InvalidInput(
                        field="images",
                        code="too_many_first_frame_images",
                        message=f"{seedance_label} accepts at most one first-frame image.",
                        received=len(first_frame_images),
                    )
                )

            if len(last_frame_images) > 1:
                impossible_inputs.append(
                    InvalidInput(
                        field="images",
                        code="too_many_last_frame_images",
                        message=f"{seedance_label} accepts at most one last-frame image.",
                        received=len(last_frame_images),
                    )
                )

            if max_reference_images is not None and len(reference_images) > max_reference_images:
                impossible_inputs.append(
                    InvalidInput(
                        field="images",
                        code="too_many_reference_images",
                        message=(
                            f"{seedance_label} accepts at most {max_reference_images} "
                            "reference images."
                        ),
                        received=len(reference_images),
                    )
                )

            if max_reference_videos is not None and len(reference_videos) > max_reference_videos:
                impossible_inputs.append(
                    InvalidInput(
                        field="videos",
                        code="too_many_reference_videos",
                        message=(
                            f"{seedance_label} accepts at most {max_reference_videos} "
                            "reference videos."
                        ),
                        received=len(reference_videos),
                    )
                )

            if max_reference_audios is not None and len(reference_audios) > max_reference_audios:
                impossible_inputs.append(
                    InvalidInput(
                        field="audios",
                        code="too_many_reference_audios",
                        message=(
                            f"{seedance_label} accepts at most {max_reference_audios} "
                            "reference audios."
                        ),
                        received=len(reference_audios),
                    )
                )

            video_total_duration = _sum_known_media_durations(reference_videos)
            if (
                video_total_duration is not None
                and video_total_duration_limit is not None
                and video_total_duration > video_total_duration_limit
            ):
                impossible_inputs.append(
                    InvalidInput(
                        field="videos",
                        code="reference_video_duration_limit_exceeded",
                        message=(
                            f"{seedance_label} reference videos must total "
                            f"{video_total_duration_limit} seconds or less."
                        ),
                        received=video_total_duration,
                    )
                )

            if (
                check_durations
                and reference_videos
                and video_total_duration is None
            ):
                warning_details.append(
                    ValidationMessage(
                        field="videos",
                        code="seedance_reference_video_duration_unverified",
                        message=(
                            f"{seedance_label} reference video duration metadata is incomplete; "
                            f"verify the combined duration is at most {video_total_duration_limit} seconds."
                        ),
                    )
                )

            audio_total_duration = _sum_known_media_durations(reference_audios)
            if check_durations:
                if (
                    audio_total_duration is not None
                    and audio_total_duration_limit is not None
                    and audio_total_duration > audio_total_duration_limit
                ):
                    impossible_inputs.append(
                        InvalidInput(
                            field="audios",
                            code="reference_audio_duration_limit_exceeded",
                            message=(
                                f"{seedance_label} reference audios must total "
                                f"{audio_total_duration_limit} seconds or less."
                            ),
                            received=audio_total_duration,
                        )
                    )
            elif reference_audios:
                warning_details.append(
                    ValidationMessage(
                        field="audios",
                        code="seedance_reference_audio_duration_unverified",
                        message=(
                            f"{seedance_label} reference audio count is validated, but total "
                            "reference audio duration still needs live verification."
                        ),
                    )
                )

            if (
                check_durations
                and reference_audios
                and audio_total_duration is None
            ):
                warning_details.append(
                    ValidationMessage(
                        field="audios",
                        code="seedance_reference_audio_duration_unverified",
                        message=(
                            f"{seedance_label} reference audio duration metadata is incomplete; "
                            f"verify the combined duration is at most {audio_total_duration_limit} seconds."
                        ),
                    )
                )

        if request.model_key in {"kling-3.0-t2v", "kling-3.0-i2v"}:
            multi_shots_enabled = normalized.options.get("multi_shots") is True
            if normalized.multi_prompt and not multi_shots_enabled:
                impossible_inputs.append(
                    InvalidInput(
                        field="multi_prompt",
                        code="multi_prompt_requires_multi_shots",
                        message=(
                            "Kling 3.0 only accepts 'multi_prompt' when 'multi_shots' is enabled."
                        ),
                        received=[item.model_dump() for item in normalized.multi_prompt],
                    )
                )
            if multi_shots_enabled and not normalized.multi_prompt:
                missing_inputs.append(
                    MissingInput(
                        field="multi_prompt",
                        message=(
                            "Kling 3.0 multi-shot mode requires a 'multi_prompt' array of shots."
                        ),
                    )
                )
            for index, shot in enumerate(normalized.multi_prompt):
                if shot.duration < 1 or shot.duration > 12:
                    impossible_inputs.append(
                        InvalidInput(
                            field=f"multi_prompt[{index}].duration",
                            code="invalid_multi_prompt_duration",
                            message=(
                                "Each Kling 3.0 multi-shot entry must use a duration between 1 and 12 seconds."
                            ),
                            received=shot.duration,
                        )
                    )
                if len(shot.prompt) > 500:
                    impossible_inputs.append(
                        InvalidInput(
                            field=f"multi_prompt[{index}].prompt",
                            code="multi_prompt_prompt_too_long",
                            message=(
                                "Each Kling 3.0 multi-shot prompt must be 500 characters or fewer."
                            ),
                            received=len(shot.prompt),
                        )
                    )

        if request.model_key in {
            "gpt-image-2-image-to-image",
            "gpt-image-2-text-to-image",
        }:
            aspect_ratio = normalized.options.get("aspect_ratio")
            resolution = normalized.options.get("resolution")
            if resolution == "4K" and aspect_ratio == "1:1":
                impossible_inputs.append(
                    InvalidInput(
                        field="resolution",
                        code="gpt_image_2_square_4k_not_allowed",
                        message=(
                            "GPT Image 2 does not allow 4K resolution with a 1:1 "
                            "aspect ratio."
                        ),
                        received={"aspect_ratio": aspect_ratio, "resolution": resolution},
                    )
                )
            if resolution in {"2K", "4K"} and aspect_ratio == "auto":
                impossible_inputs.append(
                    InvalidInput(
                        field="resolution",
                        code="gpt_image_2_auto_aspect_high_resolution_not_allowed",
                        message=(
                            "GPT Image 2 only supports 1K output when aspect_ratio "
                            "is auto or omitted."
                        ),
                        received={"aspect_ratio": aspect_ratio, "resolution": resolution},
                    )
                )

        if request.model_key == "suno-generate-music":
            _validate_suno_request(
                normalized,
                missing_inputs=missing_inputs,
                impossible_inputs=impossible_inputs,
            )

        for option_name, option_spec in spec.options.items():
            if option_name not in normalized.options or normalized.options[option_name] is None:
                if option_spec.required and not (
                    option_name == "aspect_ratio"
                    and option_spec.allow_infer_from_media
                    and normalized.images
                ):
                    missing_inputs.append(
                        MissingInput(
                            field=option_name,
                            message=f"Option '{option_name}' is required for {spec.label}.",
                        )
                    )
                elif option_spec.allow_infer_from_media and normalized.images:
                    message = (
                        f"Option '{option_name}' was omitted and will be inferred from image input "
                        f"by {spec.label}."
                    )
                    if (
                        request.model_key == "kling-3.0-i2v"
                        and option_name == "aspect_ratio"
                        and len(normalized.images) == 2
                    ):
                        message = (
                            "Option 'aspect_ratio' was omitted because Kling 3.0 treats it as invalid "
                            "when both first and last frame images are provided."
                        )
                    warning_details.append(
                        ValidationMessage(
                            field=option_name,
                            code="provider_inferred_from_media",
                            message=message,
                        )
                    )
                continue

            value = normalized.options[option_name]

            if option_spec.type == OptionType.BOOL and not isinstance(value, bool):
                impossible_inputs.append(
                    self._invalid_option(
                        option_name,
                        "invalid_boolean",
                        f"Option '{option_name}' must be a boolean.",
                        value,
                    )
                )
            elif option_spec.type == OptionType.ENUM and option_spec.allowed and value not in option_spec.allowed:
                impossible_inputs.append(
                    self._invalid_option(
                        option_name,
                        "invalid_enum_value",
                        (
                            f"Option '{option_name}' must be one of {option_spec.allowed}, "
                            f"received {value!r}."
                        ),
                        value,
                    )
                )
            elif option_spec.type == OptionType.INT_RANGE:
                if not isinstance(value, int):
                    impossible_inputs.append(
                        self._invalid_option(
                            option_name,
                            "invalid_integer",
                            f"Option '{option_name}' must be an integer.",
                            value,
                        )
                    )
                else:
                    is_allowed_sentinel = bool(
                        option_spec.allowed and value in option_spec.allowed
                    )
                    if (
                        not is_allowed_sentinel
                        and option_spec.min is not None
                        and value < option_spec.min
                    ):
                        impossible_inputs.append(
                            self._invalid_option(
                                option_name,
                                "below_minimum",
                                f"Option '{option_name}' must be >= {option_spec.min}.",
                                value,
                            )
                        )
                    if (
                        not is_allowed_sentinel
                        and option_spec.max is not None
                        and value > option_spec.max
                    ):
                        impossible_inputs.append(
                            self._invalid_option(
                                option_name,
                                "above_maximum",
                                f"Option '{option_name}' must be <= {option_spec.max}.",
                                value,
                            )
                        )
            elif option_spec.type == OptionType.NUMBER_RANGE:
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    impossible_inputs.append(
                        self._invalid_option(
                            option_name,
                            "invalid_number",
                            f"Option '{option_name}' must be a number.",
                            value,
                        )
                    )
                else:
                    if option_spec.min is not None and value < option_spec.min:
                        impossible_inputs.append(
                            self._invalid_option(
                                option_name,
                                "below_minimum",
                                f"Option '{option_name}' must be >= {option_spec.min}.",
                                value,
                            )
                        )
                    if option_spec.max is not None and value > option_spec.max:
                        impossible_inputs.append(
                            self._invalid_option(
                                option_name,
                                "above_maximum",
                                f"Option '{option_name}' must be <= {option_spec.max}.",
                                value,
                            )
                        )
            elif option_spec.type == OptionType.STRING_LIST:
                if (
                    not isinstance(value, list)
                    or (option_spec.min is not None and len(value) < option_spec.min)
                    or (option_spec.max is not None and len(value) > option_spec.max)
                    or any(
                        not isinstance(item, str) or not item.strip()
                        or (option_spec.max_chars is not None and len(item) > option_spec.max_chars)
                        for item in value
                    )
                ):
                    impossible_inputs.append(self._invalid_option(
                        option_name, "invalid_string_list",
                        f"{option_name} requires a list of nonblank strings within the specified "
                        f"count and character limits.", value,
                    ))
            elif option_spec.type == OptionType.STRING:
                if not isinstance(value, str):
                    impossible_inputs.append(
                        self._invalid_option(
                            option_name,
                            "invalid_string",
                            f"Option '{option_name}' must be a string.",
                            value,
                        )
                    )
                elif option_spec.max_chars is not None and len(value) > option_spec.max_chars:
                    impossible_inputs.append(
                        self._invalid_option(
                            option_name,
                            "string_too_long",
                            f"Option '{option_name}' must be {option_spec.max_chars} characters or fewer.",
                            len(value),
                        )
                    )

        if is_gpt26:
            impossible_inputs.extend(gpt26.validate_request_options(normalized, spec))

        for option_name in normalized.options:
            if option_name not in spec.options and spec.key not in nano_banana_3.MODELS:
                if is_gpt26 or spec.key in REFERENCE_TASK_MODELS:
                    impossible_inputs.append(self._invalid_option(
                        option_name,
                        "unsupported_option",
                        f"{spec.label} does not support option '{option_name}'.",
                        normalized.options[option_name],
                    ))
                    continue
                warning_details.append(
                    ValidationMessage(
                        field=option_name,
                        code="provider_passthrough_option",
                        message=f"Unknown option '{option_name}' preserved for provider passthrough.",
                    )
                )

        errors = [item.message for item in impossible_inputs]
        warnings = [item.message for item in warning_details]

        if impossible_inputs:
            return ValidationResult(
                state=ValidationState.INVALID,
                normalized_request=normalized,
                missing_inputs=missing_inputs,
                defaulted_fields=defaulted_fields,
                warning_details=warning_details,
                impossible_inputs=impossible_inputs,
                errors=errors,
                warnings=warnings,
            )

        if missing_inputs:
            return ValidationResult(
                state=ValidationState.NEEDS_INPUT,
                normalized_request=normalized,
                missing_inputs=missing_inputs,
                defaulted_fields=defaulted_fields,
                warning_details=warning_details,
                warnings=warnings,
            )

        if warning_details:
            return ValidationResult(
                state=ValidationState.READY_WITH_WARNING,
                normalized_request=normalized,
                defaulted_fields=defaulted_fields,
                warning_details=warning_details,
                warnings=warnings,
            )

        if defaulted_fields:
            return ValidationResult(
                state=ValidationState.READY_WITH_DEFAULTS,
                normalized_request=normalized,
                defaulted_fields=defaulted_fields,
            )

        return ValidationResult(
            state=ValidationState.READY,
            normalized_request=normalized,
        )

    def _invalid_option(
        self, field: str, code: str, message: str, received: Any
    ) -> InvalidInput:
        return InvalidInput(field=field, code=code, message=message, received=received)


def _media_with_role(
    media: List[MediaReference],
    role: MediaRole,
) -> List[MediaReference]:
    return [item for item in media if item.role == role]


def _apply_value_aliases(
    option_specs: dict[str, Any],
    options: dict[str, Any],
) -> None:
    for option_name, option_spec in option_specs.items():
        if option_name not in options:
            continue
        value = options[option_name]
        if option_spec.value_aliases and isinstance(value, str):
            options[option_name] = option_spec.value_aliases.get(value, value)


def _validate_suno_request(
    request: NormalizedRequest,
    *,
    missing_inputs: List[MissingInput],
    impossible_inputs: List[InvalidInput],
) -> None:
    options = request.options
    custom_mode = options.get("custom_mode") is True
    instrumental = options.get("instrumental") is True
    suno_model = options.get("suno_model") or "V5"
    prompt = request.prompt or ""
    style = options.get("style") or ""
    title = options.get("title") or ""

    if not request.callback_url:
        missing_inputs.append(
            MissingInput(
                field="callback_url",
                message="Suno music generation requires a callback URL.",
            )
        )

    if not custom_mode and not prompt.strip():
        missing_inputs.append(
            MissingInput(field="prompt", message="Suno prompt mode requires a prompt.")
        )

    if custom_mode:
        if not instrumental and not prompt.strip():
            missing_inputs.append(
                MissingInput(field="prompt", message="Suno custom vocal mode requires lyrics prompt text.")
            )
        if not style.strip():
            missing_inputs.append(
                MissingInput(field="style", message="Suno custom mode requires a style.")
            )
        if not title.strip():
            missing_inputs.append(
                MissingInput(field="title", message="Suno custom mode requires a title.")
            )

    if not custom_mode and len(prompt) > 500:
        impossible_inputs.append(
            InvalidInput(
                field="prompt",
                code="suno_prompt_too_long",
                message="Suno non-custom prompt mode supports prompts up to 500 characters.",
                received=len(prompt),
            )
        )

    prompt_limit = 3000 if suno_model == "V4" else 5000
    style_limit = 200 if suno_model == "V4" else 1000
    if custom_mode and prompt and len(prompt) > prompt_limit:
        impossible_inputs.append(
            InvalidInput(
                field="prompt",
                code="suno_custom_prompt_too_long",
                message=f"Suno {suno_model} custom prompt supports {prompt_limit} characters or fewer.",
                received=len(prompt),
            )
        )
    if style and len(style) > style_limit:
        impossible_inputs.append(
            InvalidInput(
                field="style",
                code="suno_style_too_long",
                message=f"Suno {suno_model} style supports {style_limit} characters or fewer.",
                received=len(style),
            )
        )
    if title and len(title) > 80:
        impossible_inputs.append(
            InvalidInput(
                field="title",
                code="suno_title_too_long",
                message="Suno title supports 80 characters or fewer.",
                received=len(title),
            )
        )


def _sum_known_media_durations(media: List[MediaReference]) -> float | None:
    durations: List[float] = []
    for item in media:
        duration_hint = item.duration_seconds
        if duration_hint is None:
            return None
        try:
            durations.append(float(duration_hint))
        except (TypeError, ValueError):
            return None
    return sum(durations)
