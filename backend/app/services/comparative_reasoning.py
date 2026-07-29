import os
import json
from typing import Dict, Any
from app.services.vlm_provider import call_vlm
from app.services.prompts import COMPARATIVE_REASONING_PROMPT, COMPARATIVE_REASONING_SCHEMA

def generate_comparative_insights(
    user_signature: dict,
    benchmark_signature: dict,
    difference_result: dict,    # Output of run_difference_engine
    user_signals: dict,         # Output of run_single_asset_pipeline
    benchmark_signals: dict,
    user_image_path: str,
    benchmark_image_path: str,
    log_callback=None,
    is_cross_funnel: bool = False
) -> dict:
    if log_callback:
        if is_cross_funnel:
            log_callback("Generating educational cross-funnel insights via VLM...")
        else:
            log_callback("Generating comparative strategic insights via VLM...")

    if is_cross_funnel:
        from app.services.prompts import CROSS_FUNNEL_REASONING_PROMPT, CROSS_FUNNEL_REASONING_SCHEMA
        prompt = CROSS_FUNNEL_REASONING_PROMPT.format(
            user_signature_json=json.dumps(user_signature, indent=2),
            benchmark_signature_json=json.dumps(benchmark_signature, indent=2),
            schema_placeholder=CROSS_FUNNEL_REASONING_SCHEMA
        )
    else:
        user_ocr_text = user_signals.get("ocr_data", {}).get("full_text", "none")
        user_dispersion = user_signals.get("saliency_stats", {}).get("dispersion", "unknown")
        user_memorability = user_signals.get("memorability_score", 0.5)
        user_clutter = user_signals.get("layout_metrics", {}).get("clutter_score", 50)

        benchmark_ocr_text = benchmark_signals.get("ocr_data", {}).get("full_text", "none")
        benchmark_dispersion = benchmark_signals.get("saliency_stats", {}).get("dispersion", "unknown")
        benchmark_memorability = benchmark_signals.get("memorability_score", 0.5)
        benchmark_clutter = benchmark_signals.get("layout_metrics", {}).get("clutter_score", 50)

        prompt = COMPARATIVE_REASONING_PROMPT.format(
            user_signature_json=json.dumps(user_signature, indent=2),
            benchmark_signature_json=json.dumps(benchmark_signature, indent=2),
            deltas_json=json.dumps(difference_result.get("dimensions", {}), indent=2),
            gaps_json=json.dumps(difference_result.get("detected_gaps", []), indent=2),
            user_ocr_text=user_ocr_text,
            user_dispersion=user_dispersion,
            user_memorability=round(user_memorability, 4),
            user_clutter=user_clutter,
            benchmark_ocr_text=benchmark_ocr_text,
            benchmark_dispersion=benchmark_dispersion,
            benchmark_memorability=round(benchmark_memorability, 4),
            benchmark_clutter=benchmark_clutter,
            schema_placeholder=COMPARATIVE_REASONING_SCHEMA
        )

    image_paths = []
    if os.path.exists(user_image_path):
        image_paths.append(user_image_path)
    if os.path.exists(benchmark_image_path):
        image_paths.append(benchmark_image_path)

    raw_result = call_vlm(
        prompt,
        image_paths=image_paths,
        model_name="gemini-2.5-flash-lite",
        log_callback=log_callback,
        temperature=0.2,
        top_p=0.9,
        timeout=90
    )

    if not isinstance(raw_result, dict) or "error" in raw_result:
        raise RuntimeError(f"VLM comparative insights failed: {raw_result.get('error', 'Invalid output format') if isinstance(raw_result, dict) else 'Non-dict response'}")

    return raw_result
