import os
import cv2
import numpy as np
from typing import Dict, Any, List, Optional

def validate_metric_consistency(metrics: Dict[str, Any]) -> Dict[str, Any]:
    hierarchy = metrics.get('hierarchy_score', 50)
    clarity = metrics.get('clarity_score', 50)
    clutter = metrics.get('clutter_score', 50)
    
    conflict_detected = False
    explanation = 'Metrics are internally consistent.'
    
    if hierarchy >= 90 and clarity < 50:
        if clutter >= 75:
            explanation = 'Metrics disagree but have supporting evidence: High hierarchy is offset by extremely high visual clutter.'
        else:
            conflict_detected = True
            explanation = f'Metric conflict detected: High hierarchy score ({hierarchy}%) but low clarity score ({clarity}%) without high clutter.'
            
    return {
        'metric_conflict_detected': conflict_detected,
        'explanation': explanation
    }

def compute_spatial_entropy(density_map_path: str, threshold: float = 0.1) -> float:
    """
    Computes spatial Shannon entropy of the visual attention map.
    Returns normalized attention stability (0.0 to 1.0).
    """
    if not density_map_path or not os.path.exists(density_map_path):
        return 0.5
    
    try:
        density = cv2.imread(density_map_path, cv2.IMREAD_GRAYSCALE)
        if density is None or np.sum(density) == 0:
            return 0.5
            
        # Resize to 128x128 for spatial clustering and speed
        density_resized = cv2.resize(density, (128, 128), interpolation=cv2.INTER_LINEAR).astype(np.float32)
        
        # Noise gate: zero out pixels below threshold * max
        max_val = np.max(density_resized)
        if max_val > 0:
            density_resized[density_resized < (threshold * max_val)] = 0.0
            
        sum_val = np.sum(density_resized)
        if sum_val == 0:
            return 0.5
            
        p = density_resized / sum_val
        p_non_zero = p[p > 0]
        entropy = -np.sum(p_non_zero * np.log2(p_non_zero))
        
        # Map entropy from range [8.0, 13.0] to [0.80, 0.30] stability
        stability = 1.60 - 0.10 * entropy
        stability = max(0.10, min(0.95, stability))
        return round(stability, 3)
    except Exception as e:
        print(f"[Entropy] Failed to compute spatial entropy: {e}")
        return 0.5

def calculate_visual_clutter(image_path: str) -> float:
    """
    Computes visual clutter score (0 to 100) using Canny edge density
    and HSV saturation standard deviation.
    """
    try:
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError("Failed to load image")
            
        h, w, _ = img.shape
        if h == 0 or w == 0:
            raise ValueError("Image dimensions cannot be zero.")
        img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # 1. Edge density
        edges = cv2.Canny(img_gray, 50, 150)
        edge_density = np.count_nonzero(edges) / (h * w)
        edge_score = min((edge_density / 0.12) * 100.0, 100.0)
        
        # 2. Color saturation variance
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        sat = hsv[:, :, 1].astype(np.float32) / 255.0
        sat_std = np.std(sat)
        sat_score = min((sat_std / 0.4) * 100.0, 100.0)
        
        clutter = 0.6 * edge_score + 0.4 * sat_score
        return round(max(0.0, min(100.0, clutter)), 1)
    except Exception as e:
        print(f"[Clutter] Failed to compute clutter: {e}")
        return 50.0

def compute_metrics_from_perception(
    perception: Dict[str, Any],
    density_map_path: str, 
    image_path: str,
    log_callback=None
) -> Dict[str, Any]:
    """
    Calculates localized and robust design layout metrics using VLM perception output.
    Phase 3 metrics (Focus Score & Cognitive Demand) are included.
    """
    try:
        msg = "[Metrics] Calculating pixel-level layout metrics..."
        print(msg)
        if log_callback: log_callback(msg)
        
        img = cv2.imread(image_path)
        if density_map_path and os.path.exists(density_map_path):
            density = cv2.imread(density_map_path, cv2.IMREAD_GRAYSCALE)    
        else:
            density = None
        
        if img is None:
            raise ValueError('Failed to load image')
            
        h, w, _ = img.shape
        if h == 0 or w == 0:
            raise ValueError("Image dimensions cannot be zero.")
        img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # 1. Edge & Spatial Clutter
        if log_callback: log_callback("[Metrics] Assessing spatial clutter and cognitive demand...")
        clutter_score = int(calculate_visual_clutter(image_path))
        
        text_elements = perception.get('elements', [])
        if not text_elements and isinstance(perception, dict):
            # Grouped by category
            for cat in ['headline', 'tagline', 'cta', 'brand', 'offer', 'price', 'promotion', 'product_name', 'product_attribute', 'contact', 'body_copy']:
                items = perception.get(cat, [])
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict):
                            item['category'] = cat
                            text_elements.append(item)
                            
        # Cognitive Demand / Cognitive Load
        text_char_count = sum(len(el.get("text", "")) for el in text_elements)
        text_demand = min((text_char_count / 200.0) * 100.0, 100.0)
        cognitive_demand = int(0.6 * clutter_score + 0.4 * text_demand)
        
        intel = perception.get("marketing_intel", {})
        campaign_type = str(intel.get("campaign_type", "")).lower()
        objective = str(intel.get("objective", "")).lower()
        is_awareness = any(x in campaign_type or x in objective for x in ["awareness", "branding", "brand", "consideration"])
        if is_awareness:
            cognitive_demand = max(10, int(cognitive_demand * 0.5))
            
        # Focus Score / Attention Stability
        if density_map_path and os.path.exists(density_map_path):
            focus_score = int(compute_spatial_entropy(density_map_path) * 100.0)
        else:
            focus_score = 50

        # 2. CONTRAST SCORE
        if log_callback: log_callback("[Metrics] Computing contrast and visibility signals...")
        global_contrast = min((np.std(img_gray) / 75.0) * 100, 100)
        local_contrasts = []
        avg_local_contrast = 50.0
        if text_elements:
            for item in text_elements:
                box = item.get('box') or item.get('bbox')
                if box:
                    if isinstance(box, dict):
                        x, y, bw, bh = box.get('x', 0), box.get('y', 0), box.get('w', 0), box.get('h', 0)
                    elif isinstance(box, list) and len(box) >= 4:
                        x, y, bw, bh = box[0], box[1], box[2]-box[0], box[3]-box[1]
                    else: continue

                    x, y = int(max(0, x)), int(max(0, y))
                    bw, bh = int(min(w - x, bw)), int(min(h - y, bh))
                    if bw > 0 and bh > 0:
                        local_contrasts.append(np.std(img_gray[y:y+bh, x:x+bw]))

            avg_local_contrast = min((np.mean(local_contrasts) / 60.0) * 100, 100) if local_contrasts else 50.0
        contrast_score = int(0.3 * global_contrast + 0.7 * avg_local_contrast)


        # 3. CTA Visibility
        ctas = [e for e in text_elements if e.get('category') == 'cta']
        if not ctas or density is None:
            cta_score_data = None
        else:
            max_ratio = 0.0
            global_max_att = float(np.max(density)) if np.max(density) > 0 else 255.0
            
            for cta in ctas:
                box = cta.get('box') or cta.get('bbox')
                if box:
                    if isinstance(box, dict):
                        bx, by, bw, bh = box.get('x', 0), box.get('y', 0), box.get('w', 0), box.get('h', 0)
                    elif isinstance(box, list) and len(box) >= 4:
                        bx, by, bw, bh = box[0], box[1], box[2]-box[0], box[3]-box[1]
                    else:
                        continue
                    
                    bx, by = int(max(0, bx)), int(max(0, by))
                    bw, bh = int(min(w - bx, bw)), int(min(h - by, bh))
                    
                    if bw > 0 and bh > 0:
                        mean_att = np.mean(density[by:by+bh, bx:bx+bw])
                        ratio = mean_att / global_max_att
                        if ratio > max_ratio:
                            max_ratio = ratio
                            
            ratio_pct = max_ratio * 100.0
            if ratio_pct < 30.0:
                cta_score_data = int((ratio_pct / 30.0) * 40.0)
            elif ratio_pct < 60.0:
                cta_score_data = int(40.0 + ((ratio_pct - 30.0) / 30.0) * 30.0)
            else:
                cta_score_data = int(70.0 + ((min(100.0, ratio_pct) - 60.0) / 40.0) * 30.0)
                
            cta_score_data = min(max(cta_score_data, 10), 100)

        # 4. HIERARCHY
        if log_callback: log_callback("[Metrics] Analyzing visual hierarchy and message clarity...")
        hierarchy_score = 50  # Start from 50 (neutral)
        primary_focal = str(perception.get('primary_focal_point', '')).lower()
        
        # Check if primary focal point is a key marketing element
        intel = perception.get("marketing_intel", {})
        marketing_elements = intel.get("marketing_elements", {})
        
        is_key_element = False
        for cat in ['headline', 'product', 'offer', 'cta']:
            items = marketing_elements.get(cat) or []
            if any(str(it).lower() in primary_focal or primary_focal in str(it).lower() for it in items):
                is_key_element = True
                break
                
        if is_key_element:
            hierarchy_score += 40
        elif any(k in primary_focal for k in ['text', 'headline', 'product', 'button', 'offer']):
            hierarchy_score += 20
        else:
            hierarchy_score -= 15
        hierarchy_score = min(max(hierarchy_score, 10), 100)

        # 5. MESSAGE COMPLETENESS
        campaign_type = str(intel.get("campaign_type", "generic")).lower()
        if "lead" in campaign_type or "conversion" in campaign_type:
            expected_categories = ['cta', 'headline', 'brand', 'offer']
        elif "brand" in campaign_type or "awareness" in campaign_type:
            expected_categories = ['brand', 'headline', 'product']
        elif "launch" in campaign_type or "e-commerce" in campaign_type or "promo" in campaign_type or "sale" in campaign_type:
            expected_categories = ['product', 'headline', 'cta', 'offer', 'brand']
        else:
            expected_categories = ['headline', 'cta', 'brand']

        detected_categories = {item.get('category', '').lower() for item in text_elements if item.get('category')}
        matches = [cat for cat in expected_categories if cat in detected_categories]
        message_completeness = int((len(matches) / len(expected_categories)) * 100) if expected_categories else 80
        if not text_elements:
            message_completeness = 50
        message_completeness = min(max(message_completeness, 10), 100)
        
        # Check if CTA is required from the strategy context
        cta_required = intel.get("cta_required", True)
        if cta_score_data is not None and cta_required:
            attention_score = int(0.35 * contrast_score + 0.35 * hierarchy_score + 0.30 * cta_score_data)
        else:
            # If CTA is not detected or not required, do not penalize the attention score
            attention_score = int(0.50 * contrast_score + 0.50 * hierarchy_score)
        
        # Always compute WCAG contrast ratios
        wcag_contrast_details = compute_wcag_contrast_ratios(image_path, text_elements)
            
        if density_map_path and os.path.exists(density_map_path):
            attention_breakdown = compute_element_attention_breakdown(density_map_path, text_elements)
        else:
            attention_breakdown = []

        # Compute brand_salience and cta_strength mathematically
        # CTA Strength
        cta_elements = [e for e in text_elements if e.get('category') == 'cta']
        if cta_elements and attention_breakdown:
            cta_saliencies = []
            cta_contrasts = []
            for el in cta_elements:
                el_text = el.get("text", "")
                s_pct = 0.0
                for s in attention_breakdown:
                    if s.get("text") == el_text:
                        s_pct = s.get("attention_pct", 0.0) / 100.0
                        break
                cta_saliencies.append(s_pct)
                
                c_ratio = 4.5
                for c in wcag_contrast_details:
                    if c.get("text") == el_text:
                        c_ratio = c.get("contrast_ratio", 4.5)
                        break
                cta_contrasts.append(min(1.0, c_ratio / 4.5))
                
            avg_saliency = sum(cta_saliencies) / len(cta_saliencies) if cta_saliencies else 0.1
            avg_contrast = sum(cta_contrasts) / len(cta_contrasts) if cta_contrasts else 0.5
            cta_strength = 0.6 * avg_saliency + 0.4 * avg_contrast
        else:
            cta_strength = 0.5
            ocr_text = " ".join([el.get("text", "") for el in text_elements]).lower()
            cta_keywords = ["shop", "buy", "join", "sign up", "download", "order", "learn more",
                            "get started", "try", "click", "subscribe", "register", "apply"]
            has_cta_word = any(kw in ocr_text for kw in cta_keywords)
            if not has_cta_word and cta_strength > 0.1:
                cta_strength = 0.1

        # Brand Salience
        brand_elements = [e for e in text_elements if e.get('category') == 'brand']
        intel = perception.get("marketing_intel", {})
        brand_name_val = intel.get("brand_name") or intel.get("detected_brand_name") or ""
        brand_presence = 1.0 if (brand_elements or brand_name_val) else 0.0
        
        if brand_presence > 0 and brand_elements and attention_breakdown:
            brand_saliencies = []
            brand_contrasts = []
            for el in brand_elements:
                el_text = el.get("text", "")
                s_pct = 0.0
                for s in attention_breakdown:
                    if s.get("text") == el_text:
                        s_pct = s.get("attention_pct", 0.0) / 100.0
                        break
                brand_saliencies.append(s_pct)
                
                c_ratio = 4.5
                for c in wcag_contrast_details:
                    if c.get("text") == el_text:
                        c_ratio = c.get("contrast_ratio", 4.5)
                        break
                brand_contrasts.append(min(1.0, c_ratio / 4.5))
                
            avg_saliency = sum(brand_saliencies) / len(brand_saliencies) if brand_saliencies else 0.1
            avg_contrast = sum(brand_contrasts) / len(brand_contrasts) if brand_contrasts else 0.5
            brand_salience = 0.6 * avg_saliency + 0.4 * avg_contrast
        else:
            brand_salience = 0.2

        metrics_dict = {
            "clutter_score": clutter_score,
            "cognitive_demand": cognitive_demand,
            "focus_score": focus_score,
            "contrast_score": contrast_score,
            "cta_score": cta_score_data,
            "cta_detected": len(ctas) > 0,
            "hierarchy_score": hierarchy_score,
            "attention_score": attention_score,
            "message_completeness": message_completeness,
            "wcag_contrast_details": wcag_contrast_details,
            "attention_breakdown": attention_breakdown,
            "brand_salience": round(brand_salience, 3),
            "cta_strength": round(cta_strength, 3)
        }
        
        consistency_results = validate_metric_consistency(metrics_dict)
        metrics_dict["metric_consistency"] = consistency_results
        
        if log_callback: log_callback("[Metrics] Computation complete.")
        return metrics_dict
        
    except Exception as e:
        import traceback
        print(f"Metrics engine failed: {str(e)}\n{traceback.format_exc()}")
        return {
            "attention_score": 50, "cta_score": None, "cta_detected": False,
            "hierarchy_score": 50, "clutter_score": 50, "contrast_score": 50,
            "cognitive_demand": 50, "focus_score": 50, "wcag_contrast_details": [],
            "attention_breakdown": []
        }

def calculate_relative_luminance(rgb) -> float:
    srgb = []
    for val in rgb:
        c = val / 255.0
        if c <= 0.03928:
            srgb.append(c / 12.92)
        else:
            srgb.append(((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * srgb[0] + 0.7152 * srgb[1] + 0.0722 * srgb[2]

def compute_wcag_contrast_ratios(image_path: str, text_elements: list) -> list:
    """
    For each text element with a bounding box:
    1. Extract the text region from the image
    2. Determine the dominant text color (foreground)
    3. Determine the dominant background color
    4. Calculate WCAG 2.0 contrast ratio: (L1 + 0.05) / (L2 + 0.05)
    5. Return pass/fail against AA (4.5:1) and AAA (7:1) standards
    
    Returns: [{"text": str, "contrast_ratio": float, "wcag_aa": bool, "wcag_aaa": bool}]
    """
    img = cv2.imread(image_path)
    if img is None:
        return []
        
    h, w, _ = img.shape
    results = []
    
    for item in text_elements:
        box = item.get('box') or item.get('bbox')
        text_str = item.get('text', 'text')
        
        if not box:
            continue
            
        if isinstance(box, dict):
            x, y, bw, bh = box.get('x', 0), box.get('y', 0), box.get('w', 0), box.get('h', 0)
        elif isinstance(box, list) and len(box) >= 4:
            x, y, bw, bh = box[0], box[1], box[2]-box[0], box[3]-box[1]
        else:
            continue
            
        x, y = int(max(0, x)), int(max(0, y))
        bw, bh = int(min(w - x, bw)), int(min(h - y, bh))
        
        if bw <= 0 or bh <= 0:
            continue
            
        crop = img[y:y+bh, x:x+bw]
        
        try:
            # Segment text vs background
            gray_crop = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
            # Use Otsu's thresholding to separate text from background
            _, thresh = cv2.threshold(gray_crop, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            white_pixels = np.sum(thresh == 255)
            black_pixels = np.sum(thresh == 0)
            
            if white_pixels > black_pixels:
                # White is background (majority), black is foreground (text)
                bg_mask = (thresh == 255)
                fg_mask = (thresh == 0)
            else:
                # Black is background, white is foreground
                bg_mask = (thresh == 0)
                fg_mask = (thresh == 255)
                
            crop_rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
            
            if np.any(fg_mask):
                fg_color = np.mean(crop_rgb[fg_mask], axis=0)
            else:
                fg_color = np.array([0.0, 0.0, 0.0])
                
            if np.any(bg_mask):
                bg_color = np.mean(crop_rgb[bg_mask], axis=0)
            else:
                bg_color = np.array([255.0, 255.0, 255.0])
                
            l_fg = calculate_relative_luminance(fg_color)
            l_bg = calculate_relative_luminance(bg_color)
            
            l1 = max(l_fg, l_bg)
            l2 = min(l_fg, l_bg)
            
            contrast_ratio = (l1 + 0.05) / (l2 + 0.05)
            wcag_aa = contrast_ratio >= 4.5
            wcag_aaa = contrast_ratio >= 7.0
            
            results.append({
                "text": text_str,
                "contrast_ratio": round(contrast_ratio, 2),
                "wcag_aa": bool(wcag_aa),
                "wcag_aaa": bool(wcag_aaa)
            })
        except Exception as e:
            print(f"[Contrast] Error calculating contrast for '{text_str}': {e}")
            
    return results

def compute_element_attention_breakdown(density_map_path: str, text_elements: list) -> list:
    """
    For each text element with a bbox:
    1. Load the density map
    2. Sum attention values within the bbox
    3. Calculate percentage of total attention: sum(bbox) / sum(total) * 100
    4. Rank elements by attention received
    
    Returns: [{"text": str, "category": str, "attention_pct": float, "rank": int}]
    """
    density = cv2.imread(density_map_path, cv2.IMREAD_GRAYSCALE)
    if density is None:
        return []
        
    total_sum = float(np.sum(density))
    if total_sum <= 0:
        total_sum = 1.0
        
    h, w = density.shape
    results = []
    
    for item in text_elements:
        box = item.get('box') or item.get('bbox')
        text_str = item.get('text', 'text')
        category = item.get('category', 'unknown')
        
        if not box:
            continue
            
        if isinstance(box, dict):
            bx, by, bw, bh = box.get('x', 0), box.get('y', 0), box.get('w', 0), box.get('h', 0)
        elif isinstance(box, list) and len(box) >= 4:
            bx, by, bw, bh = box[0], box[1], box[2]-box[0], box[3]-box[1]
        else:
            continue
            
        bx, by = int(max(0, bx)), int(max(0, by))
        bw, bh = int(min(w - bx, bw)), int(min(h - by, bh))
        
        if bw <= 0 or bh <= 0:
            continue
            
        region_sum = float(np.sum(density[by:by+bh, bx:bx+bw]))
        attention_pct = (region_sum / total_sum) * 100.0
        
        results.append({
            "text": text_str,
            "category": category,
            "attention_pct": round(attention_pct, 2)
        })
        
    # Sort descending by attention_pct
    results.sort(key=lambda x: x["attention_pct"], reverse=True)
    
    # Assign ranks
    for idx, item in enumerate(results):
        item["rank"] = idx + 1
        
    return results
