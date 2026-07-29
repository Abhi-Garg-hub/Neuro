from typing import List, Dict, Any, Tuple
import os

PLATFORM_RULES = {
    "instagram_story": {
        "aspect_ratio": "9:16",
        "safe_zone_top_pct": 0.13,  # ~250px on 1920px height
        "safe_zone_bottom_pct": 0.10,  # ~200px on 1920px height
        "max_text_coverage_pct": 20,
        "recommended_cta_position": "bottom_third",
    },
    "facebook_feed": {
        "aspect_ratio": "1:1 or 4:5",
        "primary_text_chars": 125,
        "recommended_headline_chars": 40,
        "cta_required": True,
    },
    "google_display": {
        "cta_required": True,
        "brand_logo_required": True,
        "min_contrast_ratio": 4.5,
    },
    "linkedin_feed": {
        "aspect_ratio": "1.91:1 or 1:1",
        "max_text_overlay_pct": 25,
        "professional_tone_required": True,
    },
    "tiktok_ad": {
        "aspect_ratio": "9:16",
        "safe_zone_top_pct": 0.08,  # ~150px on 1920px height
        "safe_zone_bottom_pct": 0.14,  # ~270px on 1920px height
        "hook_first_3s_required": True,
    }
}

def evaluate_platform_compliance(
    platform: str,
    image_dimensions: Tuple[int, int],
    ocr_data: Dict[str, Any],
    perception_data: Dict[str, Any],
    metrics: Dict[str, Any]
) -> List[Dict[str, Any]]:
    """
    Evaluates an asset's compliance with platform-specific design guidelines.
    Returns: List of {rule, status: pass|fail|warn, detail: str}
    """
    if platform not in PLATFORM_RULES:
        return [{"rule": "Platform Support", "status": "warn", "detail": f"Platform '{platform}' is not explicitly supported."}]

    rules = PLATFORM_RULES[platform]
    compliance = []
    w, h = image_dimensions
    aspect_ratio = w / h if h > 0 else 1.0

    # 1. Aspect Ratio Check
    if platform in ["instagram_story", "tiktok_ad"]:
        # Expected: ~9:16 (0.5625)
        if 0.50 <= aspect_ratio <= 0.62:
            compliance.append({
                "rule": "Aspect Ratio (9:16)",
                "status": "pass",
                "detail": f"Correct portrait ratio detected ({w}x{h}, {aspect_ratio:.2f})."
            })
        else:
            compliance.append({
                "rule": "Aspect Ratio (9:16)",
                "status": "fail",
                "detail": f"Invalid aspect ratio ({w}x{h}, {aspect_ratio:.2f}). Portrait 9:16 is recommended."
            })
    elif platform == "facebook_feed":
        # Expected: 1:1 or 4:5 (0.8 to 1.0)
        if 0.75 <= aspect_ratio <= 1.1:
            compliance.append({
                "rule": "Aspect Ratio (1:1 or 4:5)",
                "status": "pass",
                "detail": f"Correct feed ratio detected ({w}x{h}, {aspect_ratio:.2f})."
            })
        else:
            compliance.append({
                "rule": "Aspect Ratio (1:1 or 4:5)",
                "status": "warn",
                "detail": f"Non-standard feed ratio ({w}x{h}, {aspect_ratio:.2f}). Square (1:1) or vertical (4:5) is recommended."
            })
    elif platform == "linkedin_feed":
        # Expected: 1.91:1 or 1:1 (1.91 or 1.0)
        if 0.9 <= aspect_ratio <= 2.1:
            compliance.append({
                "rule": "Aspect Ratio (1.91:1 or 1:1)",
                "status": "pass",
                "detail": f"Correct LinkedIn ratio detected ({w}x{h}, {aspect_ratio:.2f})."
            })
        else:
            compliance.append({
                "rule": "Aspect Ratio (1.91:1 or 1:1)",
                "status": "warn",
                "detail": f"Non-standard aspect ratio ({w}x{h}, {aspect_ratio:.2f}). 1.91:1 landscape or 1:1 square is recommended."
            })

    # 2. Safe Zone Check (Instagram Story / TikTok Ad)
    if "safe_zone_top_pct" in rules or "safe_zone_bottom_pct" in rules:
        top_pct = rules.get("safe_zone_top_pct", 0)
        bot_pct = rules.get("safe_zone_bottom_pct", 0)
        
        top_boundary = top_pct * h
        bottom_boundary = (1.0 - bot_pct) * h
        
        elements_in_unsafe_zone = []
        ocr_elements = ocr_data.get("elements", [])
        for el in ocr_elements:
            bbox = el.get("bbox")  # [x1, y1, x2, y2] relative to image dimensions
            if bbox and len(bbox) >= 4:
                _, y1, _, y2 = bbox
                # Check if text lies inside top or bottom unsafe zones
                if y1 < top_boundary:
                    elements_in_unsafe_zone.append(f"'{el.get('text')}' (header zone)")
                elif y2 > bottom_boundary:
                    elements_in_unsafe_zone.append(f"'{el.get('text')}' (footer zone)")
                    
        if elements_in_unsafe_zone:
            compliance.append({
                "rule": "Safe Zone Coverage",
                "status": "fail",
                "detail": f"Critical text elements found in unsafe overlay areas: {', '.join(elements_in_unsafe_zone[:3])}."
            })
        else:
            compliance.append({
                "rule": "Safe Zone Coverage",
                "status": "pass",
                "detail": "All detected text is within safe viewing boundaries."
            })

    # 3. Text Overlay Check
    # Estimate total bounding box area
    ocr_elements = ocr_data.get("elements", [])
    total_text_area = 0
    for el in ocr_elements:
        bbox = el.get("bbox")
        if bbox and len(bbox) >= 4:
            x1, y1, x2, y2 = bbox
            total_text_area += (x2 - x1) * (y2 - y1)
            
    img_area = w * h
    text_coverage = (total_text_area / img_area * 100) if img_area > 0 else 0
    max_text_cov = rules.get("max_text_coverage_pct") or rules.get("max_text_overlay_pct")
    
    if max_text_cov:
        if text_coverage <= max_text_cov:
            compliance.append({
                "rule": f"Text Density (Max {max_text_cov}%)",
                "status": "pass",
                "detail": f"Text covers only {text_coverage:.1f}% of layout."
            })
        else:
            compliance.append({
                "rule": f"Text Density (Max {max_text_cov}%)",
                "status": "fail",
                "detail": f"Excessive text density detected: covers {text_coverage:.1f}% of layout (limit: {max_text_cov}%)."
            })

    # 4. CTA Requirement Check
    cta_detected = False
    cta_y = 0.5
    
    # Check VLM perception elements
    vlm_elements = perception_data.get("elements", [])
    for el in vlm_elements:
        if el.get("category", "").lower() in ["cta", "call to action"]:
            cta_detected = True
            bbox = el.get("bbox")
            if bbox and len(bbox) >= 4:
                cta_y = (bbox[1] + bbox[3]) / (2 * h) if h > 0 else 0.5
            break
            
    if not cta_detected:
        # Check OCR fallback
        ocr_text_lower = ocr_data.get("full_text", "").lower()
        cta_keywords = ["shop", "buy", "learn", "get", "sign up", "download", "join", "visit", "order", "try", "click"]
        if any(kw in ocr_text_lower for kw in cta_keywords):
            cta_detected = True

    if rules.get("cta_required"):
        if cta_detected:
            compliance.append({
                "rule": "Call To Action Present",
                "status": "pass",
                "detail": "Clear Call to Action button or text found."
            })
        else:
            compliance.append({
                "rule": "Call To Action Present",
                "status": "fail",
                "detail": "No explicit Call to Action button or text detected. Feed ads require a clear action path."
            })

    # 5. Recommended CTA Position (e.g. bottom third for stories)
    if cta_detected and rules.get("recommended_cta_position") == "bottom_third":
        if cta_y >= 0.60:
            compliance.append({
                "rule": "CTA Placement (Bottom Third)",
                "status": "pass",
                "detail": f"CTA is correctly positioned in the bottom third of the screen (vertical center: {cta_y:.2f})."
            })
        else:
            compliance.append({
                "rule": "CTA Placement (Bottom Third)",
                "status": "warn",
                "detail": f"CTA is high on the screen (vertical center: {cta_y:.2f}). Place it in the bottom third to align with swipe/tap actions."
            })

    # 6. Google Display Brand Logo Check
    if platform == "google_display" and rules.get("brand_logo_required"):
        logo_detected = False
        for el in vlm_elements:
            if el.get("category", "").lower() in ["logo", "brand logo", "brand"]:
                logo_detected = True
                break
        if logo_detected:
            compliance.append({
                "rule": "Brand Logo Present",
                "status": "pass",
                "detail": "Brand logo elements detected in layout."
            })
        else:
            compliance.append({
                "rule": "Brand Logo Present",
                "status": "warn",
                "detail": "Google Display requires a visible brand logo. None detected."
            })

    # 7. Text Length Check
    if platform == "facebook_feed":
        # Check text length against limits
        text_length = len(ocr_data.get("full_text", ""))
        max_chars = rules.get("primary_text_chars", 125)
        if text_length <= max_chars:
            compliance.append({
                "rule": f"Ad Copy Length (Max {max_chars} chars)",
                "status": "pass",
                "detail": f"Overlay text length is {text_length} characters (no truncation)."
            })
        else:
            compliance.append({
                "rule": f"Ad Copy Length (Max {max_chars} chars)",
                "status": "warn",
                "detail": f"Overlay text length ({text_length} chars) exceeds primary limit of {max_chars}. Long texts will truncate in feed view."
            })

    return compliance
