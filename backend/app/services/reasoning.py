import json
import os
from typing import Dict, Any, List
from app.services.vlm_provider import call_vlm
from app.services.vlm_schemas import UnifiedAnalysisResponse
from app.services.prompts import UNIFIED_AUDIT_PROMPT, UNIFIED_SCHEMA_TEMPLATE

def _build_unified_prompt(ocr_data: Dict[str, Any], local_saliency: Dict[str, Any]) -> str:
    return UNIFIED_AUDIT_PROMPT.format(
        ocr_data=json.dumps(ocr_data, indent=2),
        local_saliency=json.dumps(local_saliency, indent=2),
        schema_placeholder=UNIFIED_SCHEMA_TEMPLATE
    )

def generate_reasoning_insights(
    image_path: str,
    ocr_data: Dict[str, Any],
    perception_data: Dict[str, Any],
    log_callback=None
) -> Dict[str, Any]:
    """
    Consolidated Reasoning & Perception Layer.
    Executes a single unified VLM call to get visual perception, campaign strategy,
    and CRO recommendations. Updates the input perception_data in-place for backward
    compatibility.
    """
    if log_callback:
        log_callback(" -> Running Unified Visual & Strategic Audit (Consolidated VLM Call)...")

    # Compile local saliency data from perception_data if available
    local_saliency = {}
    if isinstance(perception_data, dict):
        local_saliency = {
            "hotspots": perception_data.get("hotspots", []),
            "quadrants": perception_data.get("quadrants", {}),
            "dispersion": perception_data.get("dispersion", "unknown")
        }

    # Find heatmap path if available in perception_data or local paths
    heatmap_path = None
    if isinstance(perception_data, dict) and "heatmap_path" in perception_data:
        heatmap_path = perception_data["heatmap_path"]
        
    image_paths = [image_path]
    if heatmap_path and os.path.exists(heatmap_path):
        image_paths.append(heatmap_path)

    prompt = _build_unified_prompt(ocr_data, local_saliency)

    raw_result = call_vlm(
        prompt,
        image_paths=image_paths,
        model_name="gemini-2.5-flash-lite",
        log_callback=log_callback,
        temperature=0.2,
        top_p=0.9,
        timeout=75
    )

    if not isinstance(raw_result, dict):
        return {"error": "Invalid VLM response format."}
    if "error" in raw_result:
        return raw_result

    # Validate schema
    try:
        validated = UnifiedAnalysisResponse(**raw_result)
        validated_dict = validated.model_dump()
    except Exception as e:
        if log_callback:
            log_callback(f"[Reasoning] Pydantic validation failed: {e}. Falling back to raw response.")
        print(f"[Reasoning] Validation failed: {e}")
        validated_dict = raw_result

    # In-place update of perception_data for caller reference compatibility (regression tests/worker)
    if isinstance(perception_data, dict):
        perception_data["first_noticed_elements"] = validated_dict.get("first_noticed_elements", [])
        perception_data["second_noticed_elements"] = validated_dict.get("second_noticed_elements", [])
        perception_data["ignored_elements"] = validated_dict.get("ignored_elements", [])
        perception_data["visual_hierarchy"] = validated_dict.get("visual_hierarchy", "unknown")
        perception_data["readability_score"] = validated_dict.get("readability_score", "medium")
        perception_data["clutter_assessment"] = validated_dict.get("clutter_assessment", "medium")
        perception_data["memorability_candidates"] = validated_dict.get("memorability_candidates", [])
        perception_data["aesthetic_score"] = validated_dict.get("aesthetic_score", "Acceptable")
        perception_data["aesthetic_explanation"] = validated_dict.get("aesthetic_explanation", "")
        perception_data["primary_focal_point"] = validated_dict.get("primary_focal_point", "unknown")
        perception_data["marketing_intel"] = validated_dict.get("strategy", {})

    # Construct the final reasoning return structure
    final_reasoning = {
        "strategy": validated_dict.get("strategy", {}),
        "emotional_drivers": validated_dict.get("emotional_drivers", []),
        "why_this_works": validated_dict.get("why_this_works", []),
        "friction_analysis": validated_dict.get("friction_analysis", {}),
        "tradeoff_analysis": validated_dict.get("tradeoff_analysis", []),
        "ignored_elements_importance": validated_dict.get("ignored_elements_importance", []),
        "perception": validated_dict.get("perception", {}),
        "recommendations": validated_dict.get("recommendations", [])
    }

    return final_reasoning
