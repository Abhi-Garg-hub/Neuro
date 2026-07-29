import os
import json
from typing import Dict, Any, List
from app.services.vlm_provider import call_vlm
from app.services.vlm_schemas import UnifiedComparisonResponse
from app.services.prompts import UNIFIED_COMPARATIVE_PROMPT, UNIFIED_COMPARATIVE_SCHEMA
from app.services.difference_engine import run_difference_engine

def _build_comparative_prompt(
    user_signals: Dict[str, Any],
    bench_signals: Dict[str, Any],
    user_objective: str,
    bench_objective: str
) -> str:
    user_ocr = user_signals.get("ocr_data", {}).get("full_text", "")
    user_saliency = json.dumps(user_signals.get("saliency_stats", {}), indent=2)
    user_memorability = user_signals.get("memorability_score", 0.5)
    user_layout = json.dumps(user_signals.get("layout_metrics", {}), indent=2)

    bench_ocr = bench_signals.get("ocr_data", {}).get("full_text", "")
    bench_saliency = json.dumps(bench_signals.get("saliency_stats", {}), indent=2)
    bench_memorability = bench_signals.get("memorability_score", 0.5)
    bench_layout = json.dumps(bench_signals.get("layout_metrics", {}), indent=2)

    return UNIFIED_COMPARATIVE_PROMPT.format(
        user_objective=user_objective or "unknown",
        user_ocr=user_ocr or "none",
        user_saliency=user_saliency,
        user_memorability=user_memorability,
        user_layout=user_layout,
        bench_objective=bench_objective or "unknown",
        bench_ocr=bench_ocr or "none",
        bench_saliency=bench_saliency,
        bench_memorability=bench_memorability,
        bench_layout=bench_layout,
        schema_placeholder=UNIFIED_COMPARATIVE_SCHEMA
    )

from app.services.signature import apply_signature_caps

def generate_comparative_analysis(
    user_image_path: str,
    user_heatmap_path: str,
    user_signals: Dict[str, Any],
    bench_image_path: str,
    bench_heatmap_path: str,
    bench_signals: Dict[str, Any],
    user_objective: str = None,
    bench_objective: str = None,
    log_callback=None
) -> Dict[str, Any]:
    """
    Executes a single unified comparative VLM call side-by-side.
    """
    if log_callback:
        log_callback("Preparing side-by-side comparative analysis prompt...")

    prompt = _build_comparative_prompt(
        user_signals=user_signals,
        bench_signals=bench_signals,
        user_objective=user_objective,
        bench_objective=bench_objective
    )

    image_paths = []
    if os.path.exists(user_image_path):
        image_paths.append(user_image_path)
    if user_heatmap_path and os.path.exists(user_heatmap_path):
        image_paths.append(user_heatmap_path)
    if os.path.exists(bench_image_path):
        image_paths.append(bench_image_path)
    if bench_heatmap_path and os.path.exists(bench_heatmap_path):
        image_paths.append(bench_heatmap_path)

    if log_callback:
        log_callback(f"Dispatching side-by-side VLM call with {len(image_paths)} images...")

    raw_result = call_vlm(
        prompt,
        image_paths=image_paths,
        model_name="gemini-2.5-flash-lite",
        log_callback=log_callback,
        temperature=0.2,
        top_p=0.9,
        timeout=90
    )

    if not isinstance(raw_result, dict):
        return {"error": "Invalid comparative VLM response format."}
    if "error" in raw_result:
        return raw_result

    # Validate against Pydantic schema
    try:
        validated = UnifiedComparisonResponse(**raw_result)
        validated_dict = validated.model_dump()
    except Exception as e:
        if log_callback:
            log_callback(f"[ComparisonEngine] Schema validation failed: {e}. Processing raw result.")
        validated_dict = raw_result

    # Apply deterministic signature caps
    user_sig = validated_dict.get("user_signature", {})
    bench_sig = validated_dict.get("benchmark_signature", {})

    user_sig = apply_signature_caps(
        user_sig,
        ocr_data=user_signals.get("ocr_data", {}),
        layout_metrics=user_signals.get("layout_metrics", {}),
        saliency_stats=user_signals.get("saliency_stats", {}),
        image_path=user_image_path,
        density_map_path=user_heatmap_path.replace("heatmap_", "density_") if user_heatmap_path else None,
        memorability_score=user_signals.get("memorability_score")
    )

    bench_sig = apply_signature_caps(
        bench_sig,
        ocr_data=bench_signals.get("ocr_data", {}),
        layout_metrics=bench_signals.get("layout_metrics", {}),
        saliency_stats=bench_signals.get("saliency_stats", {}),
        image_path=bench_image_path,
        density_map_path=bench_heatmap_path.replace("heatmap_", "density_") if bench_heatmap_path else None,
        memorability_score=bench_signals.get("memorability_score")
    )

    validated_dict["user_signature"] = user_sig
    validated_dict["benchmark_signature"] = bench_sig

    return validated_dict
