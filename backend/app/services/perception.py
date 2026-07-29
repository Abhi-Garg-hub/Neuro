import json
import os
import cv2
import numpy as np
from typing import Dict, Any
from app.services.vlm_provider import call_vlm
from app.services.vlm_schemas import PerceptionResponse

def analyze_density_map(density_path: str) -> Dict[str, Any]:
    try:
        density = cv2.imread(density_path, cv2.IMREAD_GRAYSCALE)
        if density is None:
            return {}
            
        h, w = density.shape
        total_sum = float(np.sum(density))
        if total_sum <= 0:
            total_sum = 1.0
            
        # Regional pooling (20x20 grid) to find regional hotspots
        grid_h, grid_w = 20, 20
        grid = cv2.resize(density, (grid_w, grid_h), interpolation=cv2.INTER_AREA)
        
        flat_idx = np.argsort(grid.flatten())[::-1]
        hotspots = []
        for idx in flat_idx[:3]:
            gy, gx = divmod(idx, grid_w)
            pct_x = int((gx + 0.5) / grid_w * 100)
            pct_y = int((gy + 0.5) / grid_h * 100)
            val = grid[gy, gx]
            if val > 10:
                hotspots.append((pct_x, pct_y, float(val / 255.0 * 100)))
                
        # Split into quadrants
        q1 = grid[0:10, 10:20] # Top-Right
        q2 = grid[0:10, 0:10]  # Top-Left
        q3 = grid[10:20, 0:10] # Bottom-Left
        q4 = grid[10:20, 10:20] # Bottom-Right
        
        sum_q1 = float(np.sum(q1))
        sum_q2 = float(np.sum(q2))
        sum_q3 = float(np.sum(q3))
        sum_q4 = float(np.sum(q4))
        sum_all = sum_q1 + sum_q2 + sum_q3 + sum_q4
        if sum_all <= 0:
            sum_all = 1.0
            
        quadrants = {
            "top_left_pct": round(sum_q2 / sum_all * 100, 1),
            "top_right_pct": round(sum_q1 / sum_all * 100, 1),
            "bottom_left_pct": round(sum_q3 / sum_all * 100, 1),
            "bottom_right_pct": round(sum_q4 / sum_all * 100, 1)
        }
        
        max_val = np.max(density)
        if max_val > 0:
            active_pixels = np.sum(density > (0.3 * max_val))
            active_ratio = active_pixels / (h * w)
            dispersion = "concentrated" if active_ratio < 0.15 else "dispersed"
        else:
            dispersion = "unknown"
            
        return {
            "hotspots": hotspots,
            "quadrants": quadrants,
            "dispersion": dispersion
        }
    except Exception as e:
        print(f"[Perception] Failed to analyze density map: {e}")
        return {}

def extract_perception_data(image_path: str, heatmap_path: str, log_callback=None, run_vlm: bool = False) -> Dict[str, Any]:
    """
    Perception Layer: Determines visual properties.
    By default (run_vlm=False), calculates density map properties locally
    without making a VLM call to save latency and token costs.
    """
    # Derive density map path
    dir_name, file_name = os.path.split(heatmap_path)
    density_file = file_name.replace("heatmap_", "density_")
    density_path = os.path.join(dir_name, density_file)
    
    # Run deterministic density map signals locally
    analysis_data = analyze_density_map(density_path) if os.path.exists(density_path) else {}
    
    if not run_vlm:
        if log_callback: log_callback("[Perception] Skipping VLM perception extraction for local speed. Deterministic signals only.")
        return {
            "first_noticed_elements": None,
            "second_noticed_elements": None,
            "ignored_elements": None,
            "visual_hierarchy": None,
            "readability_score": None,
            "clutter_assessment": None,
            "memorability_candidates": None,
            "aesthetic_score": None,
            "aesthetic_explanation": None,
            "primary_focal_point": None,
            "hotspots": analysis_data.get("hotspots", []),
            "quadrants": analysis_data.get("quadrants", {}),
            "dispersion": analysis_data.get("dispersion", "unknown"),
            "heatmap_path": heatmap_path
        }

    intel_str = ""
    if analysis_data:
        hotspot_strings = [f"Hotspot {idx+1}: x={x}%, y={y}% (intensity {val:.1f}%)" for idx, (x, y, val) in enumerate(analysis_data["hotspots"])]
        intel_str = f"""
### DETERMINISTIC HEATMAP NUMERIC SIGNALS:
- Top Attention Hotspots (coordinates from top-left):
  {chr(10).join(hotspot_strings)}
- Attention distribution across layout quadrants:
  * Top-Left: {analysis_data["quadrants"]["top_left_pct"]}%
  * Top-Right: {analysis_data["quadrants"]["top_right_pct"]}%
  * Bottom-Left: {analysis_data["quadrants"]["bottom_left_pct"]}%
  * Bottom-Right: {analysis_data["quadrants"]["bottom_right_pct"]}%
- Saliency dispersion style: {analysis_data["dispersion"]} (suggesting eye focus is {analysis_data["dispersion"]})
"""

    prompt = f"""You are a Visual Perception Engine.
Analyze the original image and its attention heatmap.
Your goal is to extract raw visual perception data.
Do NOT classify elements by marketing terminology (e.g., do not use words like CTA, brand, headline). Describe them by what they physically are (e.g., 'large text at top', 'green button in corner', 'face in center').
Do NOT provide any recommendations.
{intel_str}
Identify:
1. First noticed elements (what draws the eye immediately based on the heatmap)
2. Second noticed elements
3. Ignored elements (areas with no heatmap attention but contain content)
4. Visual hierarchy (the flow of the eye)
5. Readability score (high/medium/low)
6. Clutter assessment (high/medium/low)
7. Memorability candidates (distinctive visual elements likely to stick in memory)
8. Aesthetic score (Must be exactly one of: 'Professional', 'Good', 'Acceptable', 'Needs refinement'. Ground this assessment in campaign-specific design standards rather than generic visual beauty.)
9. Aesthetic explanation (Explain why you chose this ranking using campaign-specific standards rather than general visual beauty.)
10. Primary focal point (The single most prominent physical element)

Respond ONLY with a JSON object matching this schema:
{{
  "first_noticed_elements": ["string"],
  "second_noticed_elements": ["string"],
  "ignored_elements": ["string"],
  "visual_hierarchy": "string (describe the flow)",
  "readability_score": "high|medium|low",
  "clutter_assessment": "high|medium|low",
  "memorability_candidates": ["string"],
  "aesthetic_score": "Professional|Good|Acceptable|Needs refinement",
  "aesthetic_explanation": "string explaining why based on campaign standards",
  "primary_focal_point": "string"
}}
"""
    images_to_send = [image_path]
    adjusted_prompt = prompt
    if os.path.exists(heatmap_path):
        images_to_send.append(heatmap_path)
    else:
        adjusted_prompt = prompt + "\n\nNote: The attention heatmap file was not generated and is not available. Please extract raw visual perception data based on the original image only, without attention/saliency maps."

    raw_result = call_vlm(adjusted_prompt, image_paths=images_to_send, log_callback=log_callback, temperature=0.1, top_p=0.9, timeout=60)
    if not isinstance(raw_result, dict):
        return {"error": "Invalid VLM response format."}
    if "error" in raw_result:
        return raw_result
        
    try:
        validated = PerceptionResponse(**raw_result)
        result_dict = validated.model_dump()
    except Exception as e:
        if log_callback: log_callback(f"[Perception] Validation failed: {e}. Falling back to raw response.")
        print(f"[Perception] Validation failed: {e}")
        
        # Remap common variants
        key_map = {
            "first_noticed": "first_noticed_elements",
            "second_noticed": "second_noticed_elements",
            "first_noticed_element": "first_noticed_elements",
            "second_noticed_element": "second_noticed_elements"
        }
        for old_key, new_key in key_map.items():
            if old_key in raw_result and new_key not in raw_result:
                raw_result[new_key] = raw_result.pop(old_key)
        result_dict = raw_result

    result_dict["hotspots"] = analysis_data.get("hotspots", [])
    result_dict["quadrants"] = analysis_data.get("quadrants", {})
    result_dict["dispersion"] = analysis_data.get("dispersion", "unknown")
    result_dict["heatmap_path"] = heatmap_path
    return result_dict

