from kie_api.services.pricing_refresh import (
    PricingCatalogCapture,
    PricingCatalogRow,
    PricingPageCount,
    build_supported_model_snapshot,
    extract_next_data_labels,
    extract_pricing_hints,
)


def test_extract_pricing_hints_finds_public_price_and_credit_lines() -> None:
    html = """
    <div>Starter plan: $12 / month</div>
    <div>Video generation costs 25 credits</div>
    <div>No pricing here</div>
    """

    hints = extract_pricing_hints(html)

    assert "Starter plan: $12 / month" in hints
    assert "Video generation costs 25 credits" in hints


def test_extract_next_data_labels_reads_next_data_pricing_text() -> None:
    html = """
    <script id="__NEXT_DATA__" type="application/json">
    {"props":{"pageProps":{"__namespaces":{"dashboard":{"modelsPricing":{"title":"Pricing","description":"Desc","creditsUnit":"Credits","noteDescription":"Public note","columns":{"creditsPerGenerationInfo":"1 credit ≈ $0.005 USD"}}}}}}}
    </script>
    """

    labels = extract_next_data_labels(html)

    assert labels["title"] == "Pricing"
    assert labels["credits_info"] == "1 credit ≈ $0.005 USD"


def test_build_supported_model_snapshot_maps_live_pricing_rows() -> None:
    count = PricingPageCount.model_validate(
        {"all": 24, "image": 12, "video": 12, "music": 0, "chat": 0}
    )
    row_payloads = [
        {
            "modelDescription": "Google nano banana 2, 4K",
            "interfaceType": "image",
            "provider": "Google",
            "creditPrice": "18",
            "creditUnit": "per image",
            "usdPrice": "0.09",
            "falPrice": "0.16",
            "discountRate": 43.75,
            "anchor": "https://kie.ai/nano-banana-2",
        },
        {
            "modelDescription": "Google nano banana 2, 2K",
            "interfaceType": "image",
            "provider": "Google",
            "creditPrice": "12",
            "creditUnit": "per image",
            "usdPrice": "0.06",
            "falPrice": "0.08",
            "discountRate": 25.0,
            "anchor": "https://kie.ai/nano-banana-2",
        },
        {
            "modelDescription": "Google nano banana 2, 1K",
            "interfaceType": "image",
            "provider": "Google",
            "creditPrice": "8",
            "creditUnit": "per image",
            "usdPrice": "0.04",
            "falPrice": "0.04",
            "discountRate": 0.0,
            "anchor": "https://kie.ai/nano-banana-2",
        },
        {
            "modelDescription": "Google nano banana pro, 1/2K",
            "interfaceType": "image",
            "provider": "Google",
            "creditPrice": "18.0",
            "creditUnit": "per image",
            "usdPrice": "0.09",
            "falPrice": "0.12",
            "discountRate": 25.0,
            "anchor": "https://kie.ai/nano-banana-pro",
        },
        {
            "modelDescription": "Google nano banana pro, 4K",
            "interfaceType": "image",
            "provider": "Google",
            "creditPrice": "24.0",
            "creditUnit": "per image",
            "usdPrice": "0.12",
            "falPrice": "0.16",
            "discountRate": 25.0,
            "anchor": "https://kie.ai/nano-banana-pro",
        },
        {
            "modelDescription": "gpt image 2, image-to-image, 4k",
            "interfaceType": "image",
            "provider": "OpenAI",
            "creditPrice": "16",
            "creditUnit": "per image",
            "usdPrice": "0.08",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/gpt-image-2?model=gpt-image-2-image-to-image",
        },
        {
            "modelDescription": "gpt image 2, image-to-image, 2k",
            "interfaceType": "image",
            "provider": "OpenAI",
            "creditPrice": "10",
            "creditUnit": "per image",
            "usdPrice": "0.05",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/gpt-image-2?model=gpt-image-2-image-to-image",
        },
        {
            "modelDescription": "gpt image 2, image-to-image, 1k",
            "interfaceType": "image",
            "provider": "OpenAI",
            "creditPrice": "6",
            "creditUnit": "per image",
            "usdPrice": "0.03",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/gpt-image-2?model=gpt-image-2-image-to-image",
        },
        {
            "modelDescription": "gpt image 2, text-to-image, 4k",
            "interfaceType": "image",
            "provider": "OpenAI",
            "creditPrice": "16",
            "creditUnit": "per image",
            "usdPrice": "0.08",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/gpt-image-2?model=gpt-image-2-text-to-image",
        },
        {
            "modelDescription": "gpt image 2, text-to-image, 2k",
            "interfaceType": "image",
            "provider": "OpenAI",
            "creditPrice": "10",
            "creditUnit": "per image",
            "usdPrice": "0.05",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/gpt-image-2?model=gpt-image-2-text-to-image",
        },
        {
            "modelDescription": "gpt image 2, text-to-image, 1k",
            "interfaceType": "image",
            "provider": "OpenAI",
            "creditPrice": "6",
            "creditUnit": "per image",
            "usdPrice": "0.03",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/gpt-image-2?model=gpt-image-2-text-to-image",
        },
        {
            "modelDescription": "gpt image 2, text-to-image, experimental tier",
            "interfaceType": "image",
            "provider": "OpenAI",
            "creditPrice": "99",
            "creditUnit": "per image",
            "usdPrice": "0.495",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/gpt-image-2?model=gpt-image-2-text-to-image",
        },
        {
            "modelDescription": "kling 2.6, text-to-video, without audio-5.0s",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "55.0",
            "creditUnit": "per video",
            "usdPrice": "0.275",
            "falPrice": "0.3",
            "discountRate": 8.33,
            "anchor": "https://kie.ai/kling-2-6?model=kling-2.6%2Ftext-to-video",
        },
        {
            "modelDescription": "kling 2.6, text-to-video, with audio-5.0s",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "110.0",
            "creditUnit": "per video",
            "usdPrice": "0.55",
            "falPrice": "0.6",
            "discountRate": 8.33,
            "anchor": "https://kie.ai/kling-2-6?model=kling-2.6%2Ftext-to-video",
        },
        {
            "modelDescription": "kling 2.6, text-to-video, without audio-10.0s",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "110.0",
            "creditUnit": "per video",
            "usdPrice": "0.55",
            "falPrice": "0.6",
            "discountRate": 8.33,
            "anchor": "https://kie.ai/kling-2-6?model=kling-2.6%2Ftext-to-video",
        },
        {
            "modelDescription": "kling 2.6, image-to-video, without audio-5.0s",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "55.0",
            "creditUnit": "per video",
            "usdPrice": "0.275",
            "falPrice": "0.3",
            "discountRate": 8.33,
            "anchor": "https://kie.ai/kling-2-6?model=kling-2.6%2Fimage-to-video",
        },
        {
            "modelDescription": "kling 2.6, image-to-video, with audio-5.0s",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "110.0",
            "creditUnit": "per video",
            "usdPrice": "0.55",
            "falPrice": "0.6",
            "discountRate": 8.33,
            "anchor": "https://kie.ai/kling-2-6?model=kling-2.6%2Fimage-to-video",
        },
        {
            "modelDescription": "kling 2.6, image-to-video, without audio-10.0s",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "110.0",
            "creditUnit": "per video",
            "usdPrice": "0.55",
            "falPrice": "0.6",
            "discountRate": 8.33,
            "anchor": "https://kie.ai/kling-2-6?model=kling-2.6%2Fimage-to-video",
        },
        {
            "modelDescription": "kling 3.0, video, with audio-4K",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "67",
            "creditUnit": "per second",
            "usdPrice": "0.335",
            "falPrice": "0.37",
            "discountRate": 9.46,
            "anchor": "https://kie.ai/kling-3-0",
        },
        {
            "modelDescription": "kling 3.0, video, without audio-4K",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "67",
            "creditUnit": "per second",
            "usdPrice": "0.335",
            "falPrice": "0.37",
            "discountRate": 9.46,
            "anchor": "https://kie.ai/kling-3-0",
        },
        {
            "modelDescription": "kling 3.0, video, with audio-1080P",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "27",
            "creditUnit": "per second",
            "usdPrice": "0.135",
            "falPrice": "0.15",
            "discountRate": 10.0,
            "anchor": "https://kie.ai/kling-3-0",
        },
        {
            "modelDescription": "kling 3.0, video, without audio-1080P",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "18",
            "creditUnit": "per second",
            "usdPrice": "0.09",
            "falPrice": "0.1",
            "discountRate": 10.0,
            "anchor": "https://kie.ai/kling-3-0",
        },
        {
            "modelDescription": "kling 3.0, video, with audio-720P",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "20",
            "creditUnit": "per second",
            "usdPrice": "0.1",
            "falPrice": "0.11",
            "discountRate": 9.09,
            "anchor": "https://kie.ai/kling-3-0",
        },
        {
            "modelDescription": "kling 3.0, video, without audio-720P",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "14",
            "creditUnit": "per second",
            "usdPrice": "0.07",
            "falPrice": "0.08",
            "discountRate": 12.5,
            "anchor": "https://kie.ai/kling-3-0",
        },
        {
            "modelDescription": "kling 3.0 turbo, image-to-video, 1080P",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "22.5",
            "creditUnit": "per second",
            "usdPrice": "0.1125",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": None,
        },
        {
            "modelDescription": "kling 3.0 turbo, image-to-video, 720P",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "18",
            "creditUnit": "per second",
            "usdPrice": "0.09",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": None,
        },
        {
            "modelDescription": "kling 3.0 motion control, video-to-video, 1080P",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "27",
            "creditUnit": "per second",
            "usdPrice": "0.135",
            "falPrice": "0.15",
            "discountRate": 10.0,
            "anchor": "https://kie.ai/kling-3-motion-control",
        },
        {
            "modelDescription": "kling 3.0 motion control, video-to-video, 720P",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "20",
            "creditUnit": "per second",
            "usdPrice": "0.1",
            "falPrice": "0.11",
            "discountRate": 9.09,
            "anchor": "https://kie.ai/kling-3-motion-control",
        },
        {
            "modelDescription": "kling 2.6 motion control, video to video, 1080P",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "18",
            "creditUnit": "per second",
            "usdPrice": "0.09",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/kling-2.6-motion-control",
        },
        {
            "modelDescription": "kling 2.6 motion control, video-to-video, 720P",
            "interfaceType": "video",
            "provider": "Kling",
            "creditPrice": "11",
            "creditUnit": "per second",
            "usdPrice": "0.055",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/kling-2.6-motion-control",
        },
        {
            "modelDescription": "bytedance/seedance-2, 4K no video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "208",
            "creditUnit": "per second",
            "usdPrice": "1.04",
            "falPrice": "1.56",
            "discountRate": 33.33,
            "anchor": None,
        },
        {
            "modelDescription": "bytedance/seedance-2, 4K with video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "128",
            "creditUnit": "per second",
            "usdPrice": "0.64",
            "falPrice": "0.93",
            "discountRate": 31.18,
            "anchor": None,
        },
        {
            "modelDescription": "bytedance/seedance-2, 1080p no video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "102",
            "creditUnit": "per second",
            "usdPrice": "0.51",
            "falPrice": "0.62",
            "discountRate": 17.74,
            "anchor": None,
        },
        {
            "modelDescription": "bytedance/seedance-2, 1080p with video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "62",
            "creditUnit": "per second",
            "usdPrice": "0.31",
            "falPrice": "0.38",
            "discountRate": 18.42,
            "anchor": None,
        },
        {
            "modelDescription": "bytedance/seedance-2, 720p no video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "41",
            "creditUnit": "per second",
            "usdPrice": "0.205",
            "falPrice": "0.25",
            "discountRate": 18.0,
            "anchor": None,
        },
        {
            "modelDescription": "bytedance/seedance-2, 720p with video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "25",
            "creditUnit": "per second",
            "usdPrice": "0.125",
            "falPrice": "0.18",
            "discountRate": 30.0,
            "anchor": None,
        },
        {
            "modelDescription": "bytedance/seedance-2, 480p no video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "19",
            "creditUnit": "per second",
            "usdPrice": "0.095",
            "falPrice": "0.12",
            "discountRate": 20.0,
            "anchor": None,
        },
        {
            "modelDescription": "bytedance/seedance-2, 480p with video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "11.5",
            "creditUnit": "per second",
            "usdPrice": "0.057",
            "falPrice": "0.09",
            "discountRate": 36.0,
            "anchor": None,
        },
        {
            "modelDescription": "bytedance/seedance-2 fast, 720p no video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "33",
            "creditUnit": "per second",
            "usdPrice": "0.165",
            "falPrice": "0.2419",
            "discountRate": 31.79,
            "anchor": "https://kie.ai/seedance-2-0?model=bytedance%2Fseedance-2-fast",
        },
        {
            "modelDescription": "bytedance/seedance-2 fast, 720p with video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "20",
            "creditUnit": "per second",
            "usdPrice": "0.10",
            "falPrice": "0.1451",
            "discountRate": 31.08,
            "anchor": "https://kie.ai/seedance-2-0?model=bytedance%2Fseedance-2-fast",
        },
        {
            "modelDescription": "bytedance/seedance-2 fast, 480p no video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "15.5",
            "creditUnit": "per second",
            "usdPrice": "0.0775",
            "falPrice": "0.1125",
            "discountRate": 31.11,
            "anchor": "https://kie.ai/seedance-2-0?model=bytedance%2Fseedance-2-fast",
        },
        {
            "modelDescription": "bytedance/seedance-2 fast, 480p with video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "9",
            "creditUnit": "per second",
            "usdPrice": "0.045",
            "falPrice": "0.0675",
            "discountRate": 33.33,
            "anchor": "https://kie.ai/seedance-2-0?model=bytedance%2Fseedance-2-fast",
        },
        {
            "modelDescription": "bytedance/seedance-2-mini, 720P no video",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "20.5",
            "creditUnit": "per second",
            "usdPrice": "0.1025",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": None,
        },
        {
            "modelDescription": "bytedance/seedance-2-mini, 720P with video",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "12.5",
            "creditUnit": "per second",
            "usdPrice": "0.0625",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": None,
        },
        {
            "modelDescription": "bytedance/seedance-2-mini, 480P no video",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "9.5",
            "creditUnit": "per second",
            "usdPrice": "0.0475",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": None,
        },
        {
            "modelDescription": "bytedance/seedance-2-mini, 480P with video",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "6",
            "creditUnit": "per second",
            "usdPrice": "0.03",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": None,
        },
        {
            "modelDescription": "bytedance/seedance-2-5, 720p no video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "63",
            "creditUnit": "per second",
            "usdPrice": "0.315",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/seedance-2-5",
        },
        {
            "modelDescription": "bytedance/seedance-2-5, 720p with video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "38",
            "creditUnit": "per second",
            "usdPrice": "0.19",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/seedance-2-5",
        },
        {
            "modelDescription": "bytedance/seedance-2-5, 480p no video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "28",
            "creditUnit": "per second",
            "usdPrice": "0.14",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/seedance-2-5",
        },
        {
            "modelDescription": "bytedance/seedance-2-5, 480p with video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "17",
            "creditUnit": "per second",
            "usdPrice": "0.085",
            "falPrice": None,
            "discountRate": 0.0,
            "anchor": "https://kie.ai/seedance-2-5",
        },
        {
            "modelDescription": "bytedance/seedance-2-5, 1080p no video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "114",
            "creditUnit": "per second",
            "usdPrice": "0.570",
            "falPrice": None,
            "discountRate": 28.0,
            "anchor": "https://kie.ai/seedance-2-5",
        },
        {
            "modelDescription": "bytedance/seedance-2-5, 1080p with video input",
            "interfaceType": "video",
            "provider": "ByteDance",
            "creditPrice": "68.5",
            "creditUnit": "per second",
            "usdPrice": "0.3425",
            "falPrice": None,
            "discountRate": 28.0,
            "anchor": "https://kie.ai/seedance-2-5",
        },
    ]

    rows = [
        PricingCatalogRow(
            model_description=item["modelDescription"],
            interface_type=item["interfaceType"],
            provider=item.get("provider"),
            credit_price_text=item.get("creditPrice"),
            credit_unit=item.get("creditUnit"),
            usd_price_text=item.get("usdPrice"),
            fal_price_text=item.get("falPrice"),
            discount_rate=item.get("discountRate"),
            anchor=item.get("anchor"),
            raw_record=item,
        )
        for item in row_payloads
    ]
    for suffix in ("", "-layer-decomposition", "-segment", "-upscale"):
        for tier, credits in (("8K", 18), ("4K", 9), ("2K", 6), ("1K", 4)):
            if suffix == "-upscale" and tier == "1K":
                continue
            rows.append(PricingCatalogRow(
                model_description=f"nano-banana-3{suffix}, {tier}",
                interface_type="image", credit_price_text=str(credits),
                usd_price_text=str(credits * 0.005), anchor="https://kie.ai/nano-banana-3",
            ))
    capture = PricingCatalogCapture(
        page_url="https://kie.ai/pricing",
        api_base_url="https://api.kie.ai",
        count=count,
        rows=rows,
        ui_labels={"credits_info": "1 credit ≈ $0.005 USD"},
        notes=["live observed"],
    )

    snapshot = build_supported_model_snapshot(capture, released_on="2026-03-26")
    rules = {rule.model_key: rule for rule in snapshot.rules}

    assert snapshot.source_kind == "site_pricing_page_api"
    assert rules["nano-banana-2"].base_credits == 8.0
    assert rules["nano-banana-2"].multipliers["resolution"]["4k"] == 2.25
    assert rules["gpt-image-2-text-to-image"].base_credits == 6.0
    assert rules["gpt-image-2-text-to-image"].base_cost_usd == 0.03
    assert rules["gpt-image-2-text-to-image"].multipliers["resolution"]["2k"] == 10.0 / 6.0
    assert rules["gpt-image-2-text-to-image"].multipliers["resolution"]["4k"] == 16.0 / 6.0
    assert rules["gpt-image-2-image-to-image"].base_credits == 6.0
    assert rules["gpt-image-2-image-to-image"].source_anchor_urls == [
        "https://kie.ai/gpt-image-2?model=gpt-image-2-image-to-image"
    ]
    assert rules["kling-2.6-t2v"].billing_unit == "video"
    assert rules["kling-3.0-t2v"].billing_unit == "second"
    assert rules["kling-3.0-t2v"].multipliers["duration"]["3"] == 3.0
    assert rules["kling-3.0-t2v"].multipliers["duration"]["7"] == 7.0
    assert rules["kling-3.0-t2v"].multipliers["duration"]["15"] == 15.0
    assert rules["kling-3.0-t2v"].multipliers["pricing_variant"]["4k_true"] == 67.0 / 14.0
    assert rules["kling-3.0-t2v"].multipliers["pricing_variant"]["1080p_true"] == 27.0 / 14.0
    assert rules["kling-3.0-turbo-i2v"].billing_unit == "second"
    assert rules["kling-3.0-turbo-i2v"].base_credits == 18.0
    assert rules["kling-3.0-turbo-i2v"].multipliers["resolution"]["1080p"] == 22.5 / 18.0
    assert rules["kling-2.6-motion"].base_credits == 11.0
    assert rules["kling-2.6-motion"].billing_unit == "second"
    assert rules["kling-2.6-motion"].multipliers["mode"]["1080p"] == 18.0 / 11.0
    assert rules["kling-3.0-motion"].multipliers["mode"]["1080p"] == 1.35
    assert rules["seedance-2.0"].billing_unit == "second"
    assert rules["seedance-2.0"].multipliers["pricing_variant"]["720p_with_video_input"] == 25.0 / 19.0
    assert rules["seedance-2.0"].multipliers["pricing_variant"]["1080p_with_video_input"] == 62.0 / 19.0
    assert rules["seedance-2.0"].multipliers["pricing_variant"]["4k_no_video_input"] == 208.0 / 19.0
    assert rules["seedance-2.0"].multipliers["pricing_variant"]["4k_with_video_input"] == 128.0 / 19.0
    assert rules["seedance-2.0-fast"].billing_unit == "second"
    assert rules["seedance-2.0-fast"].base_credits == 15.5
    assert rules["seedance-2.0-fast"].multipliers["pricing_variant"]["720p_with_video_input"] == 20.0 / 15.5
    assert "1080p_no_video_input" not in rules["seedance-2.0-fast"].multipliers["pricing_variant"]
    assert rules["seedance-2.0-mini"].billing_unit == "second"
    assert rules["seedance-2.0-mini"].base_credits == 9.5
    assert rules["seedance-2.0-mini"].multipliers["pricing_variant"]["720p_no_video_input"] == 20.5 / 9.5
    assert rules["seedance-2.0-mini"].multipliers["pricing_variant"]["720p_with_video_input"] == 12.5 / 9.5
    assert "1080p_no_video_input" not in rules["seedance-2.0-mini"].multipliers["pricing_variant"]
    assert rules["seedance-2.5"].billing_unit == "second"
    assert rules["seedance-2.5"].base_credits == 28.0
    assert rules["seedance-2.5"].multipliers["duration"]["30"] == 30.0
    assert rules["seedance-2.5"].multipliers["duration"]["-1"] == 30.0
    assert rules["seedance-2.5"].multipliers["pricing_variant"]["720p_with_video_input"] == 38.0 / 28.0
    assert rules["seedance-2.5"].multipliers["pricing_variant"]["1080p_no_video_input"] == 114.0 / 28.0
    assert rules["seedance-2.5"].multipliers["pricing_variant"]["1080p_with_video_input"] == 68.5 / 28.0
    assert any("2026-09-17 06:00 UTC" in note for note in rules["seedance-2.5"].notes)
    assert rules["suno-generate-music"].pricing_status == "unknown"
    assert rules["suno-generate-music"].interface_type == "music"
    # This historical fixture predates GPT Image 2.5/2.6, HappyWan and Seedance 2.6.
    assert snapshot.missing_model_keys == sorted(
        f"gpt-image-2-{minor}-{flavor}-{mode}"
        for minor in (5, 6)
        for flavor in ("flare", "sunburst")
        for mode in ("text-to-image", "image-to-image")
    ) + ["happywan", "happywan-prime", "seedance-2.6"]
    assert rules["nano-banana-3-upscale"].base_credits == 6
    assert rules["nano-banana-3-layer-decomposition"].multipliers["resolution"]["8k"] == 4.5
    assert len(rules["nano-banana-3"].source_row_labels) == 4
    assert "gpt-image-2-text-to-image" in snapshot.priced_model_keys
    assert any(
        row["model_description"] == "gpt image 2, text-to-image, experimental tier"
        for row in snapshot.unmapped_source_rows
    )


def test_nano_banana_refresh_requires_all_tiers():
    from kie_api.registry.loader import load_registry
    from kie_api.services.pricing_refresh import _build_generic_image_resolution_rule

    registry = load_registry()
    for key in ("nano-banana-3", "nano-banana-3-layer-decomposition",
                "nano-banana-3-upscale", "nano-banana-3-segment"):
        spec = registry.get_model(key)
        rates = {"1K": 4, "2K": 6, "4K": 9, "8K": 18}
        if key.endswith("-upscale"):
            del rates["1K"]
        rows = [
            PricingCatalogRow(model_description=f"{key}, {tier}", interface_type="image",
                              credit_price_text=str(rate), usd_price_text=str(rate * .005))
            for tier, rate in rates.items()
        ]
        assert _build_generic_image_resolution_rule(spec, rows[:-1], observed_at="2026-12-13") is None
        rule = _build_generic_image_resolution_rule(spec, rows, observed_at="2026-12-13")
        for tier, rate in rates.items():
            assert rule.base_credits * rule.multipliers["resolution"][tier.lower()] == rate
