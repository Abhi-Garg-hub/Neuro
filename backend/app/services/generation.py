import os
import cv2
import numpy as np
from typing import Dict, Any, Tuple

def get_fallback_button_contour(img: np.ndarray) -> Tuple[int, int, int, int]:
    """Finds the most button-like contour in the image using heuristics."""
    h, w, _ = img.shape
    total_area = h * w
    img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(img_gray, 50, 150)
    
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    best_box = None
    max_score = -1
    
    for cnt in contours:
        x, y, bw, bh = cv2.boundingRect(cnt)
        aspect_ratio = float(bw) / bh if bh > 0 else 0
        area_pct = (bw * bh) / total_area
        
        # Heuristic: Buttons are wide rectangles, representing between 0.5% and 8% of layout area
        if 1.5 < aspect_ratio < 6.0 and 0.003 < area_pct < 0.08:
            score = area_pct * (1.0 / (abs(aspect_ratio - 3.0) + 1.0)) # prefer aspect ratio near 3.0
            if score > max_score:
                max_score = score
                best_box = (x, y, bw, bh)
                
    # If no contours match, return default box in the lower third
    if best_box is None:
        best_box = (int(w * 0.3), int(h * 0.75), int(w * 0.4), int(h * 0.12))
        
    return best_box

def generate_creative_variants(
    image_path: str, 
    ocr_content: Dict[str, Any], 
    output_dir: str, 
    analysis_id: int
) -> Dict[str, str]:
    """
    Generates 3 physical variants using OpenCV visual adjustments:
      1. Variant A: CTA Saliency Boost (Highlighting button color/border)
      2. Variant B: Headline Contrast Boost (Underlay dark backplates beneath headers)
      3. Variant C: Declutter Focus (Vignette/blur non-focal areas)
    """
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not load image for variant generation: {image_path}")
        
    h, w, _ = img.shape
    base_name = os.path.basename(image_path)
    filename_no_ext, ext = os.path.splitext(base_name)
    
    # -------------------------------------------------------------
    # VARIANT A: CTA Saliency Boost
    # -------------------------------------------------------------
    img_a = img.copy()
    ctas = ocr_content.get("ctas", [])
    
    cta_boxes = []
    if ctas:
        for cta in ctas:
            box = cta.get("box")
            if box:
                # Safeguard coords
                cx, cy = max(0, int(box["x"])), max(0, int(box["y"]))
                cw, ch = min(w - cx, int(box["w"])), min(h - cy, int(box["h"]))
                if cw > 0 and ch > 0:
                    cta_boxes.append((cx, cy, cw, ch))
                    
    # Fallback to contour detector if no CTAs found via OCR
    if not cta_boxes:
        cta_boxes.append(get_fallback_button_contour(img))
        
    for cx, cy, cw, ch in cta_boxes:
        # Boost saturation and brightness of the CTA patch
        # Convert CTA patch to HSV
        patch = img_a[cy:cy+ch, cx:cx+cw]
        patch_hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV).astype(np.float32)
        
        # Increase Saturation (+35%) and Value (+30%)
        patch_hsv[:, :, 1] = np.clip(patch_hsv[:, :, 1] * 1.35, 0, 255)
        patch_hsv[:, :, 2] = np.clip(patch_hsv[:, :, 2] * 1.30, 0, 255)
        
        # Convert back to BGR
        img_a[cy:cy+ch, cx:cx+cw] = cv2.cvtColor(patch_hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
        
        # Draw a high-contrast glowing neon green border around the CTA
        cv2.rectangle(img_a, (cx - 2, cy - 2), (cx + cw + 2, cy + ch + 2), (74, 222, 128), 3)
        
    # -------------------------------------------------------------
    # VARIANT B: Headline Contrast Boost
    # -------------------------------------------------------------
    img_b = img.copy()
    headlines = ocr_content.get("headlines", [])
    
    headline_boxes = []
    if headlines:
        for hline in headlines:
            box = hline.get("box")
            if box:
                hx, hy = max(0, int(box["x"])), max(0, int(box["y"]))
                hw, hh = min(w - hx, int(box["w"])), min(h - hy, int(box["h"]))
                if hw > 0 and hh > 0:
                    headline_boxes.append((hx, hy, hw, hh))
                    
    # Fallback to upper third headline box if no headlines detected
    if not headline_boxes:
        headline_boxes.append((int(w * 0.1), int(h * 0.1), int(w * 0.8), int(h * 0.2)))
        
    for hx, hy, hw, hh in headline_boxes:
        # Overlay a semi-transparent dark backplate beneath the headline text to make it pop
        # Define backplate area with padding
        px = max(0, hx - 10)
        py = max(0, hy - 8)
        pw = min(w - px, hw + 20)
        ph = min(h - py, hh + 16)
        
        overlay = img_b.copy()
        cv2.rectangle(overlay, (px, py), (px + pw, py + ph), (0, 0, 0), -1) # dark black block
        # Alpha blend: 40% opacity backplate
        cv2.addWeighted(overlay, 0.45, img_b, 0.55, 0, dst=img_b)
        
        # Sharpen/Local contrast adjustment to headline text
        text_patch = img_b[py:py+ph, px:px+pw]
        kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]]) # sharpening kernel
        img_b[py:py+ph, px:px+pw] = cv2.filter2D(text_patch, -1, kernel)

    # -------------------------------------------------------------
    # VARIANT C: Declutter Focus (Blur/Dim Non-Essential Coordinates)
    # -------------------------------------------------------------
    img_c = img.copy()
    
    # Create mask of focal points (CTA + Headlines)
    focal_mask = np.zeros((h, w), dtype=np.uint8)
    
    all_focal_boxes = cta_boxes + headline_boxes
    for fx, fy, fw, fh in all_focal_boxes:
        # Add padding to focal masks
        f_px = max(0, fx - 15)
        f_py = max(0, fy - 15)
        f_pw = min(w - f_px, fw + 30)
        f_ph = min(h - f_py, fh + 30)
        cv2.rectangle(focal_mask, (f_px, f_py), (f_px + f_pw, f_py + f_ph), 255, -1)
        
    # Create a blurred and darkened version of the image
    blurred_img = cv2.GaussianBlur(img, (25, 25), 0)
    # Dim by 40%
    dimmed_img = (blurred_img * 0.6).astype(np.uint8)
    
    # Blending: Use the focal_mask to preserve original image at focal points,
    # and use dimmed_img elsewhere.
    # Where mask is 255, keep original; where mask is 0, keep dimmed_img
    mask_inv = cv2.bitwise_not(focal_mask)
    focal_areas = cv2.bitwise_and(img, img, mask=focal_mask)
    background_areas = cv2.bitwise_and(dimmed_img, dimmed_img, mask=mask_inv)
    img_c = cv2.add(focal_areas, background_areas)

    # Save all variants to output directory
    variant_a_name = f"variant_a_{analysis_id}_{filename_no_ext}.png"
    variant_b_name = f"variant_b_{analysis_id}_{filename_no_ext}.png"
    variant_c_name = f"variant_c_{analysis_id}_{filename_no_ext}.png"
    
    variant_a_path = os.path.join(output_dir, variant_a_name)
    variant_b_path = os.path.join(output_dir, variant_b_name)
    variant_c_path = os.path.join(output_dir, variant_c_name)
    
    cv2.imwrite(variant_a_path, img_a)
    cv2.imwrite(variant_b_path, img_b)
    cv2.imwrite(variant_c_path, img_c)
    
    return {
        "variant_a": {
            "name": "Variant A: CTA Saliency Boost",
            "file_path": variant_a_path,
            "file_url": f"/media/heatmaps/{variant_a_name}"
        },
        "variant_b": {
            "name": "Variant B: Headline Contrast Boost",
            "file_path": variant_b_path,
            "file_url": f"/media/heatmaps/{variant_b_name}"
        },
        "variant_c": {
            "name": "Variant C: Declutter Focus",
            "file_path": variant_c_path,
            "file_url": f"/media/heatmaps/{variant_c_name}"
        }
    }
