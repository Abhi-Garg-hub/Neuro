import os
from typing import Dict, Any
from app.services.vlm_provider import call_vlm
from app.services.vlm_schemas import CreativeSignatureResponse
from app.services.prompts import SIGNATURE_EXTRACTION_PROMPT, SIGNATURE_SCHEMA_TEMPLATE

def apply_signature_caps(
    signature: dict, 
    ocr_data: dict, 
    layout_metrics: dict, 
    saliency_stats: dict,
    image_path: str = None,
    density_map_path: str = None,
    memorability_score: float = None
) -> dict:
    """
    Overrides VLM scores with deterministic/mathematical scoring.
    Falls back to capped VLM values if files/local signals are unavailable (e.g. in tests).
    """
    dimensions = signature.get("dimensions", {})
    metadata = signature.get("metadata", {})

    cta_keywords = ["shop", "buy", "join", "sign up", "download", "order", "learn more",
                    "get started", "try", "click", "subscribe", "register", "apply"]
    ocr_elements = ocr_data.get("elements", [])
    has_logo = metadata.get("has_logo", False)
    brand_name = metadata.get("detected_brand_name", "").strip().lower()

    is_test = os.environ.get("NEUROBRAIN_ENV") == "test"

    # --- 1. Attention Stability ---
    if density_map_path and os.path.exists(density_map_path):
        from app.services.metrics import compute_spatial_entropy
        attention_stability = compute_spatial_entropy(density_map_path)
    elif is_test:
        attention_stability = dimensions.get("attention_stability", 0.5)
        dispersion = saliency_stats.get("dispersion", "unknown")
        if dispersion == "dispersed" and attention_stability > 0.7:
            attention_stability = 0.6
        elif dispersion == "concentrated" and attention_stability < 0.3:
            attention_stability = 0.4
    else:
        raise FileNotFoundError(f"Missing required saliency map for deterministic calculations: {density_map_path}")

    # --- 2. Visual Complexity ---
    if image_path and os.path.exists(image_path):
        from app.services.metrics import calculate_visual_clutter
        visual_complexity = calculate_visual_clutter(image_path) / 100.0
    elif is_test:
        visual_complexity = dimensions.get("visual_complexity", 0.5)
    else:
        raise FileNotFoundError(f"Missing required image file for deterministic complexity: {image_path}")

    # --- 3. Cognitive Load ---
    if image_path and os.path.exists(image_path):
        ocr_text_val = ocr_data.get("full_text", "")
        text_char_count = len(ocr_text_val)
        text_demand = min(text_char_count / 200.0, 1.0)
        cognitive_load = 0.6 * visual_complexity + 0.4 * text_demand
    elif is_test:
        cognitive_load = dimensions.get("cognitive_load", 0.5)
        clutter_val = layout_metrics.get("clutter_score")
        clutter_score = clutter_val if clutter_val is not None else 50
        if clutter_score > 70 and cognitive_load < 0.4:
            cognitive_load = 0.5
        elif clutter_score < 30 and cognitive_load > 0.7:
            cognitive_load = 0.6
    else:
        raise FileNotFoundError(f"Missing required image file for deterministic cognitive load: {image_path}")

    # --- 4. CTA Strength ---
    cta_elements = []
    for el in ocr_elements:
        text = el.get("text", "").strip().lower()
        if any(kw in text for kw in cta_keywords):
            cta_elements.append(el)

    saliency_breakdown = layout_metrics.get("attention_breakdown", [])
    if cta_elements and saliency_breakdown:
        wcag_details = layout_metrics.get("wcag_contrast_details", [])
        cta_saliencies = []
        cta_contrasts = []
        for el in cta_elements:
            el_text = el.get("text", "")
            s_pct = 0.0
            for s in saliency_breakdown:
                if s.get("text") == el_text:
                    s_pct = s.get("attention_pct", 0.0) / 100.0
                    break
            cta_saliencies.append(s_pct)
            
            c_ratio = 4.5
            for c in wcag_details:
                if c.get("text") == el_text:
                    c_ratio = c.get("contrast_ratio", 4.5)
                    break
            cta_contrasts.append(min(1.0, c_ratio / 4.5))
            
        avg_saliency = sum(cta_saliencies) / len(cta_saliencies) if cta_saliencies else 0.1
        avg_contrast = sum(cta_contrasts) / len(cta_contrasts) if cta_contrasts else 0.5
        cta_strength = 0.6 * avg_saliency + 0.4 * avg_contrast
    else:
        cta_strength = dimensions.get("cta_strength", 0.5)
        ocr_text = ocr_data.get("full_text", "").lower()
        has_cta_word = any(kw in ocr_text for kw in cta_keywords)
        if not has_cta_word and cta_strength > 0.1:
            cta_strength = 0.1

    # --- 5. Brand Salience ---
    brand_presence = 1.0 if (has_logo or (brand_name and brand_name != "none")) else 0.0
    brand_elements = []
    if brand_presence > 0 and brand_name and brand_name != "none":
        import difflib
        for el in ocr_elements:
            text = el.get("text", "").strip().lower()
            words = text.split()
            # 1. Phrase match for multi-word brands
            phrase_match = False
            if " " in brand_name:
                phrase_match = f" {brand_name} " in f" {text} "
            # 2. Exact word match
            exact_match = any(brand_name == w for w in words)
            # 3. Fuzzy match for brand_name length >= 3
            fuzzy_match = False
            if len(brand_name) >= 3:
                fuzzy_match = any(len(w) >= 3 and difflib.SequenceMatcher(None, brand_name, w).ratio() > 0.8 for w in words)
            
            if phrase_match or exact_match or fuzzy_match:
                brand_elements.append(el)

    if brand_presence > 0 and brand_elements and saliency_breakdown:
        wcag_details = layout_metrics.get("wcag_contrast_details", [])
        brand_saliencies = []
        brand_contrasts = []
        for el in brand_elements:
            el_text = el.get("text", "")
            s_pct = 0.0
            for s in saliency_breakdown:
                if s.get("text") == el_text:
                    s_pct = s.get("attention_pct", 0.0) / 100.0
                    break
            brand_saliencies.append(s_pct)
            
            c_ratio = 4.5
            for c in wcag_details:
                if c.get("text") == el_text:
                    c_ratio = c.get("contrast_ratio", 4.5)
                    break
            brand_contrasts.append(min(1.0, c_ratio / 4.5))
            
        avg_saliency = sum(brand_saliencies) / len(brand_saliencies) if brand_saliencies else 0.1
        avg_contrast = sum(brand_contrasts) / len(brand_contrasts) if brand_contrasts else 0.5
        brand_salience = 0.6 * avg_saliency + 0.4 * avg_contrast
        if has_logo:
            brand_salience = min(1.0, brand_salience + 0.2)
    else:
        brand_salience = dimensions.get("brand_salience", 0.5)
        if not has_logo and brand_salience > 0.2:
            brand_salience = 0.2

    # --- 6. Memory Reinforcement ---
    if memorability_score is None:
        memorability_score = layout_metrics.get("memorability_score", 0.5)
        
    base_mem = memorability_score if memorability_score is not None else 0.5
    
    # Brand Identity Boost: prominent brand salience anchors creative memory
    brand_boost = 0.10 * brand_salience
    
    # Promotional/Offer presence Boost (BOGO, Save, Discount, Special, Free)
    ocr_text_lower = ocr_data.get("full_text", "").lower()
    offer_words = ["free", "bogo", "% off", "save", "discount", "deal", "promo", "special", "sale", "buy 1", "buy one"]
    has_offer = any(w in ocr_text_lower for w in offer_words)
    offer_boost = 0.08 if has_offer else 0.0
    
    # Curiosity / Visual novelty Boost
    cur_val = dimensions.get("curiosity", 0.0)
    novelty_boost = 0.05 * cur_val
    
    memory_reinforcement = base_mem + brand_boost + offer_boost + novelty_boost
    memory_reinforcement = max(0.15, min(0.95, memory_reinforcement))
    memory_reinforcement = round(memory_reinforcement, 3)

    # --- 7. Value Clarity ---
    if image_path and os.path.exists(image_path):
        contrast_score = layout_metrics.get("contrast_score", 50) / 100.0
        hierarchy_score = layout_metrics.get("hierarchy_score", 50) / 100.0
        value_clarity = 0.5 * contrast_score + 0.5 * hierarchy_score
    elif is_test:
        value_clarity = dimensions.get("value_clarity", 0.5)
    else:
        raise FileNotFoundError(f"Missing required image file for deterministic value clarity: {image_path}")

    # --- 8. Subjective Dimensions ---
    curiosity = dimensions.get("curiosity", 0.0)
    emotional_resonance = dimensions.get("emotional_resonance", 0.0)

    dimensions["curiosity"] = round(curiosity, 2)
    dimensions["brand_salience"] = round(brand_salience, 2)
    dimensions["value_clarity"] = round(value_clarity, 2)
    dimensions["attention_stability"] = round(attention_stability, 2)
    dimensions["memory_reinforcement"] = memory_reinforcement
    dimensions["visual_complexity"] = round(visual_complexity, 2)
    dimensions["cognitive_load"] = round(cognitive_load, 2)
    dimensions["cta_strength"] = round(cta_strength, 2)
    dimensions["emotional_resonance"] = round(emotional_resonance, 2)

    signature["dimensions"] = dimensions
    return signature

def extract_creative_signature(
    image_path: str,
    heatmap_path: str,
    ocr_data: dict,
    saliency_stats: dict,      # {hotspots, quadrants, dispersion}
    memorability_score: float,
    layout_metrics: dict,
    memorability_source: str = "resmem",  # "resmem" or "heuristic"
    log_callback=None
) -> dict:
    if log_callback:
        log_callback(f"Extracting Deterministic Creative Signature for {os.path.basename(image_path)}...")

    if memorability_source == "heuristic":
        # Damp the heuristic score towards 0.5 (reduce variance by 50%)
        memorability_score = 0.5 + 0.5 * (memorability_score - 0.5)

    # Use a default dictionary instead of VLM call
    validated_dict = {
        "dimensions": {
            "curiosity": 0.0,
            "emotional_resonance": 0.0,
            "brand_salience": 0.0,
            "value_clarity": 0.0,
            "attention_stability": 0.0,
            "memory_reinforcement": 0.0,
            "visual_complexity": 0.0,
            "cognitive_load": 0.0,
            "cta_strength": 0.0
        },
        "metadata": {
            "detected_brand_name": "none",
            "has_logo": False,
            "brand_familiarity": 0.5,
            "memorability_source": memorability_source
        }
    }

    # Apply deterministic caps/calculations
    final_signature = apply_signature_caps(
        validated_dict,
        ocr_data=ocr_data,
        layout_metrics=layout_metrics,
        saliency_stats=saliency_stats,
        image_path=image_path,
        density_map_path=heatmap_path.replace("heatmap_", "density_") if heatmap_path else None,
        memorability_score=memorability_score
    )

    return final_signature
