# Copyright 2026 Gateway. Noncommercial use. See repository LICENSE.
"""Synthetic public-catalog contracts; no credentials or generation requests."""
import pytest

from kie_api import RawUserRequest, validate_request
from kie_api.services.pricing import PricingRegistry
from kie_api.services.pricing_refresh import (
    PricingCatalogCapture,
    PricingCatalogRow,
    build_supported_model_snapshot,
)


def row(model, tier, credits, suffix="", usd=None, **overrides):
    name, anchor = {
        "seedance-2.6": ("bytedance/seedance-2-6", "https://kie.ai/seedance-2-6"),
        "happywan": ("HappyWan, video generation", "https://kie.ai/happywan?model=happywan%2Fvideo"),
        "happywan-prime": ("HappyWan Prime, video generation", "https://kie.ai/happywan?model=happywan%2Fvideo-prime"),
    }[model]
    return PricingCatalogRow(**{
        "model_description": f"{name}, {tier} {suffix}".strip(), "interface_type": "video",
        "provider": "test", "credit_price_text": str(credits), "credit_unit": "per second",
        "usd_price_text": str(credits / 200 if usd is None else usd) if isinstance(credits, (float, int)) else None,
        "anchor": anchor, **overrides,
    })


def snapshot(rows):
    return build_supported_model_snapshot(PricingCatalogCapture(page_url="https://kie.ai/pricing", api_base_url="https://api.kie.ai", rows=rows), released_on="2026-12-22")


def estimate(snap, model, resolution, videos=None, **options):
    req = validate_request(RawUserRequest(model_key=model, prompt="Scene", videos=videos or [], options={"resolution": resolution, "duration": 6, **options})).normalized_request
    return PricingRegistry(snap).estimate_request(req)


VIDEO = {"url": "https://example.com/reference.mp4", "role": "reference", "duration_seconds": 5.2}


def test_current_rates_replace_snapshot_and_separate_models():
    rows = [row("seedance-2.6", "720p", 70, "no video"), row("seedance-2.6", "720p", 42, "with video"),
            row("happywan", "720P", 22), row("happywan-prime", "720P", 30, "output video"),
            row("happywan-prime", "720P", 18, "input video")]
    snap = snapshot(rows)
    for model, output, total in [("seedance-2.6", 420, 504), ("happywan", 132, 264), ("happywan-prime", 180, 288)]:
        assert estimate(snap, model, "720p").estimated_credits == output
        cost = estimate(snap, model, "720p", [VIDEO])
        assert cost.estimated_credits == total
        assert cost.estimated_cost_usd == pytest.approx(total / 200)
        rule = PricingRegistry(snap).get_rule(model)
        assert rule.observed_at == "2026-12-22"
        assert rule.source_row_labels
        assert rule.source_anchor_urls
    assert not snap.unmapped_source_rows


def test_prime_hdr_and_sdr_have_distinct_output_and_input_rates():
    rows = [row("happywan-prime", tier, rate, direction + " video") for tier, rate, direction in [
        ("4K", 103, "output"), ("4K HDR", 119, "output"), ("4K", 63, "input"), ("4K HDR", 64, "input")]]
    snap = snapshot(rows)
    assert estimate(snap, "happywan-prime", "4K", [VIDEO]).estimated_credits == 6 * (103 + 63)
    assert estimate(snap, "happywan-prime", "4K", [VIDEO], dynamic_range="hdr").estimated_credits == 6 * (119 + 64)


@pytest.mark.parametrize("bad", [None, "invalid", "nan", "inf", -1, 0])
def test_bad_tier_is_unknown_without_historical_fallback(bad):
    snap = snapshot([row("happywan", "720P", bad), row("happywan", "480P", 11)])
    assert not estimate(snap, "happywan", "720p").has_numeric_estimate
    assert estimate(snap, "happywan", "480p").estimated_credits == 66


def test_missing_input_rate_does_not_return_partial_total():
    snap = snapshot([row("happywan-prime", "720P", 30, "output video")])
    assert estimate(snap, "happywan-prime", "720p").estimated_credits == 180
    assert not estimate(snap, "happywan-prime", "720p", [VIDEO]).has_numeric_estimate
    assert "happywan" in snap.missing_model_keys


@pytest.mark.parametrize("usd", ["", "nan", -1, 0, 7])
def test_missing_or_inconsistent_usd_is_not_invented(usd):
    snap = snapshot([row("happywan", "720P", 22), row("happywan", "480P", 11, usd=usd)])
    cost = estimate(snap, "happywan", "720p")
    assert cost.estimated_credits == 132
    assert cost.estimated_cost_usd is None


def test_conflicting_duplicates_and_wrong_units_remain_unpriced():
    snap = snapshot([row("happywan", "720P", 22), row("happywan", "720P", 23),
                     row("happywan", "1080P", 40, credit_unit="per request")])
    assert not estimate(snap, "happywan", "720p").has_numeric_estimate
    assert not estimate(snap, "happywan", "1080p").has_numeric_estimate


def test_exact_identity_and_shuffled_rows():
    rows = [row("happywan-prime", "720P", 30, "output video"), row("happywan", "720P", 22)]
    rows.append(row("happywan", "720P", 999, anchor="https://kie.ai/happywan?model=happywan%2Fvideo-prime"))
    for sequence in [rows, rows[::-1]]:
        snap = snapshot(sequence)
        assert estimate(snap, "happywan", "720p").estimated_credits == 132
        assert estimate(snap, "happywan-prime", "720p").estimated_credits == 180


def test_unknown_video_duration_budgets_full_input_limit():
    snap = snapshot([row("happywan", "720P", 22)])
    cost = estimate(snap, "happywan", "720p", [{**VIDEO, "duration_seconds": None}], duration=-1)
    assert cost.estimated_credits == 90 * 22
    assert any("Missing video metadata" in note for note in cost.notes)


@pytest.mark.parametrize("duration", [None, False, "nan", "inf", -2, 0])
def test_incomplete_duration_does_not_estimate_single_second(duration):
    prices = PricingRegistry(snapshot([row("happywan", "720P", 22)]))
    assert not prices.estimate("happywan", {"resolution": "720P", "duration": duration}).has_numeric_estimate
