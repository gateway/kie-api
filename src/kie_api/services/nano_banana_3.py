# Copyright 2026 Gateway. Noncommercial use. See repository LICENSE.
"""Cross-field rules for the four Nano Banana 3 market contracts."""

import mimetypes
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from PIL import Image
from pydantic import AnyHttpUrl, ValidationError

from ..enums import TaskMode
from ..models import InvalidInput, MissingInput, NormalizedRequest
from ..registry.models import ModelSpec

BASE = "nano-banana-3"
LAYERS = BASE + "-layer-decomposition"
SEGMENT = BASE + "-segment"
UPSCALE = BASE + "-upscale"
MODELS = {BASE, LAYERS, SEGMENT, UPSCALE}
IMAGE_OPTIONS = {BASE: "mask_url", SEGMENT: "marked_image_url"}


def _unsupported_format(name: str, allowed: set, mime_type: Optional[str] = None) -> bool:
    # Opaque provider URLs often have no extension or a generic content type.
    for hint in (mime_type, mimetypes.guess_type(name)[0]):
        if hint:
            media_type = hint.split(";")[0].strip().lower()
            if media_type not in allowed and media_type != "application/octet-stream":
                return True
    return False


def youtube_reference(request: NormalizedRequest, url: Optional[str]) -> bool:
    if request.model_key != BASE or not url:
        return False
    parsed = urlparse(url)
    if parsed.username is not None or parsed.password is not None:
        return False
    return parsed.scheme in ("http", "https") and parsed.hostname in {
        "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be",
    }


def validate(request: NormalizedRequest, spec: ModelSpec, errors: list, missing: list) -> None:
    options = request.options

    def reject(field, message):
        errors.append(InvalidInput(field=field, code="invalid_nano_banana_3_input", message=message))

    for field in options.keys() - spec.options.keys():
        reject(field, f"Unsupported {spec.label} option '{field}'.")
    if request.provider_model != spec.provider_model:
        reject("provider_model", "Provider model must match the selected card.")
    if spec.key == BASE:
        editing = bool(request.images or request.videos)
        if (request.task_mode == TaskMode.IMAGE_EDIT) != editing:
            reject("task_mode", "Use image_edit with references and text_to_image without them.")
    if request.multi_prompt:
        reject("multi_prompt", "Use a single prompt for Nano Banana 3.")
    prompt = request.final_prompt_used or request.prompt or ""
    if spec.prompt.required and request.prompt and request.prompt.strip() and not prompt.strip():
        reject("prompt", "The final prompt must not be blank.")
    if (prompt != request.prompt or spec.key == UPSCALE) and len(prompt) > (spec.prompt.max_chars or 0):
        reject("prompt", f"{spec.label} accepts at most {spec.prompt.max_chars or 0} prompt characters.")

    auxiliary = IMAGE_OPTIONS.get(spec.key)
    if auxiliary and auxiliary in options:
        try:
            parsed = AnyHttpUrl(options[auxiliary])
        except (ValidationError, TypeError):
            reject(auxiliary, f"{auxiliary} requires an HTTP(S) image URL.")
        else:
            allowed = {"image/png"} if auxiliary == "mask_url" else {"image/jpeg", "image/png"}
            if _unsupported_format(parsed.path or "", allowed):
                reject(auxiliary, f"Unsupported {auxiliary} image format.")

    constraints = spec.input_constraints
    background = options.get("background", "auto")
    allowed_images = {"image/" + fmt for fmt in constraints.image_formats}
    if background != "auto":
        allowed_images.discard("image/webp")
    for image in request.images:
        if image.path and Path(image.path).is_file():
            try:
                if Path(image.path).stat().st_size > constraints.image_max_mb * 1024**2:
                    reject("images", "Reference images must be at most 50 MB each.")
                    continue
                with Image.open(image.path) as source:
                    if source.format.lower() not in constraints.image_formats or (
                        source.format == "WEBP" and background != "auto"
                    ):
                        reject("images", "Unsupported source image format for this operation.")
                    width, height = source.size
                    if spec.key == UPSCALE and (
                        min(width, height) < constraints.image_min_dimension_px
                        or max(width, height) > constraints.image_max_dimension_px or width * height > 8192**2
                        or not constraints.image_aspect_ratio_min <= width / height <= constraints.image_aspect_ratio_max
                    ):
                        reject("images", "Upscale needs sides of 16–16384 px, at most 8192² pixels and up to 8:1.")
            except (OSError, Image.DecompressionBombError):
                reject("images", "Could not read the source image.")
            continue
        name = image.filename or image.path or urlparse(image.url or "").path
        if _unsupported_format(name, allowed_images, image.mime_type):
            reject("images", "Use JPEG or PNG. WebP references require generation with auto background.")

    if spec.key == BASE:
        if options.get("mask_url"):
            if not 1 <= len(request.images) <= 13:
                reject("images", "A mask requires 1–13 images, with the edit target first.")
            if request.videos or background != "auto" or options.get("aspect_ratio") != "auto":
                reject("mask_url", "Masks require auto aspect ratio, auto background and no video.")
        if background == "transparent" and options.get("output_format") in ("jpg", "jpeg"):
            reject("output_format", "Transparent output requires auto, png or webp.")
        for video in request.videos:
            if not youtube_reference(request, video.url):
                name = video.filename or video.path or urlparse(video.url or "").path
                if _unsupported_format(name, {"video/mp4", "video/quicktime", "video/webm"}, video.mime_type):
                    reject("videos", "Use an MP4, MOV or WebM video.")
                if video.path and Path(video.path).is_file():
                    if Path(video.path).stat().st_size > constraints.video_max_mb * 1024**2:
                        reject("videos", "Reference videos must be at most 100 MB.")
            if video.duration_seconds is not None and not 0 < video.duration_seconds <= 600:
                reject("videos", "Reference video duration must be positive and at most 600 seconds.")
    elif spec.key == LAYERS:
        count = options.get("num_layers")
        descriptions = options.get("layer_prompts")
        if count != "auto" and (type(count) is not int or (
            isinstance(descriptions, list) and count != len(descriptions)
        )):
            reject("num_layers", "Use auto or an integer matching the layer descriptions.")
    elif spec.key == SEGMENT and not (options.get("objects") or options.get("marked_image_url")):
        missing.append(MissingInput(field="objects", message="Supply objects, marked_image_url or both."))
