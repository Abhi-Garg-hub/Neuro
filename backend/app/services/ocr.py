import os
import numpy as np
import tempfile
from PIL import Image
from typing import Dict, Any, List
from paddleocr import PaddleOCR
from app.config import settings

# Global variable for lazy singleton loading
_ocr_instance = None
_ocr_disabled = False

def get_ocr_model(log_callback=None):
    """
    Lazily initializes and returns the PaddleOCR instance.
    Checks that models are pre-downloaded to prevent runtime downloads.
    """
    global _ocr_instance, _ocr_disabled
    
    if _ocr_disabled:
        return None
        
    if _ocr_instance is None:
        # Define paths for local models
        home_dir = os.path.expanduser("~")
        
        # v4 models
        v4_det_dir = os.path.join(home_dir, ".paddleocr", "whl", "det", "ch", "ch_PP-OCRv4_det_infer")
        v4_rec_dir = os.path.join(home_dir, ".paddleocr", "whl", "rec", "en", "en_PP-OCRv4_rec_infer")
        v2_cls_dir = os.path.join(home_dir, ".paddleocr", "whl", "cls", "ch_ppocr_mobile_v2.0_cls_infer")
        
        # v3 fallbacks
        v3_det_dir = os.path.join(home_dir, ".paddleocr", "whl", "det", "en", "en_PP-OCRv3_det_infer")
        v3_rec_dir = os.path.join(home_dir, ".paddleocr", "whl", "rec", "en", "en_PP-OCRv3_rec_infer")

        # Determine consistent OCR model paths based on local availability.
        # Note: PaddleOCR v4 with lang='en' uses the v3 English detector (en_PP-OCRv3_det_infer)
        # by default, so we prioritize v3_det_dir when it exists to prevent offline download attempts.
        if os.path.exists(v3_det_dir):
            det_dir = v3_det_dir
        elif os.path.exists(v4_det_dir):
            det_dir = v4_det_dir
        else:
            det_dir = None

        if os.path.exists(v4_rec_dir):
            rec_dir = v4_rec_dir
            version = 'PP-OCRv4'
        elif os.path.exists(v3_rec_dir):
            rec_dir = v3_rec_dir
            version = 'PP-OCRv3'
        else:
            rec_dir = None
            version = 'PP-OCRv4'

        if os.path.exists(v2_cls_dir):
            cls_dir = v2_cls_dir
        else:
            cls_dir = None

        msg = f"[PaddleOCR] Initializing PaddleOCR singleton on CPU using version {version}..."
        print(msg)
        if log_callback: log_callback(msg)
        
        # Pre-check validation: if required model directories are missing, log warnings
        if not det_dir or not rec_dir or not os.path.exists(det_dir) or not os.path.exists(rec_dir):
            msg = "[PaddleOCR] WARNING: Required local model directories are missing. OCR may attempt runtime downloads or fail."
            print(msg)
            if log_callback: log_callback(msg)

        # Force CPU usage as requested to avoid CUDA library issues (e.g. missing cudnn64_8.dll)
        use_gpu = False
        msg = f"[PaddleOCR] Configured use_gpu={use_gpu}"
        print(msg)
        if log_callback: log_callback(msg)
        
        try:
            # We explicitly point to the local directories to avoid runtime downloads
            # We also tune thresholds for better sensitivity on stylized packaging
            _ocr_instance = PaddleOCR(
                use_angle_cls=True, 
                lang='en', 
                show_log=False, 
                use_gpu=use_gpu,
                rec_model_dir=rec_dir,
                det_model_dir=det_dir,
                cls_model_dir=cls_dir,
                ocr_version=version,
                det_db_thresh=0.2, # Lowered from 0.3 to catch fainter text
                det_db_box_thresh=0.5, # Lowered from 0.6
                max_batch_size=10
            )
            # Warmup the model with a blank dummy image to compile kernels
            msg = "[PaddleOCR] Warming up PaddleOCR v4/v3 hybrid model..."
            print(msg)
            if log_callback: log_callback(msg)
            dummy_img = np.zeros((100, 100, 3), dtype=np.uint8)
            _ocr_instance.ocr(dummy_img, cls=True)
            msg = "[PaddleOCR] Warmup complete."
            print(msg)
            if log_callback: log_callback(msg)
        except Exception as err:
            msg = f"[PaddleOCR] CRITICAL: OCR initialization failed: {err}"
            print(msg)
            if log_callback: log_callback(msg)
            msg = "[PaddleOCR] OCR service will be disabled for this session."
            print(msg)
            if log_callback: log_callback(msg)
            _ocr_instance = None
            _ocr_disabled = True

    return _ocr_instance

def run_ocr(image_path: str, log_callback=None) -> Dict[str, Any]:
    """
    Runs PaddleOCR on the target image.
    Applies light preprocessing to enhance text contrast before detection.
    
    Returns:
        List of dicts: [{"text": text, "confidence": float, "bbox": [x_min, y_min, x_max, y_max]}]
    """
    try:
        ocr = get_ocr_model(log_callback)
        
        # --- VLM FALLBACK IF LOCAL OCR FAILS ---
        if ocr is None:
            if log_callback: log_callback("[PaddleOCR] Local OCR unavailable. Falling back to VLM (Gemini)...")
            try:
                from app.services.vlm_provider import call_vlm
                prompt = (
                    "Extract all text from this image including their bounding boxes if possible. "
                    "Return a JSON object with a key 'elements' which is a list of objects. "
                    "Each object should have 'text' (string), 'confidence' (float, estimate rating between 0.70 and 0.95 reflecting legibility and visual clarity), and 'bbox' (list [x_min, y_min, x_max, y_max]). "
                    "Also include a 'full_text' string combining all detected text."
                )
                result = call_vlm(prompt, image_paths=[image_path], log_callback=log_callback)
                if result and 'elements' in result:
                    if log_callback: log_callback(f"[PaddleOCR] VLM Extraction complete: {len(result['elements'])} elements found.")
                    return result
            except Exception as vlm_e:
                if log_callback: log_callback(f"[PaddleOCR] VLM Fallback failed: {vlm_e}")
            
            return {"elements": [], "full_text": ""}
            
        # Optional: Light contrast enhancement for stylized packaging text
        temp_dir = None
        target_path = image_path
        try:
            import cv2
            img = cv2.imread(image_path)
            # Convert to LAB space to equalize luminance without shifting colors too much
            lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
            cl = clahe.apply(l)
            limg = cv2.merge((cl,a,b))
            enhanced_img = cv2.cvtColor(limg, cv2.COLOR_LAB2BGR)
            
            # Use tempfile to avoid leaks
            fd, temp_path = tempfile.mkstemp(suffix=".jpg", prefix="ocr_")
            os.close(fd)
            cv2.imwrite(temp_path, enhanced_img)
            target_path = temp_path
        except Exception as preprocess_err:
            msg = f"[PaddleOCR] Preprocessing failed, using original image: {preprocess_err}"
            print(msg)
            if log_callback: log_callback(msg)
            
        try:
            if log_callback: log_callback("[PaddleOCR] Running extraction...")
            result = ocr.ocr(target_path, cls=True)
        finally:
            # Cleanup temp file
            if target_path != image_path and os.path.exists(target_path):
                try:
                    os.remove(target_path)
                except:
                    pass
        
        ocr_elements = []
        full_text_lines = []
        
        if not result or not result[0]:
            msg = "[PaddleOCR] No text detected."
            print(msg)
            if log_callback: log_callback(msg)
            return {"elements": [], "full_text": ""}
            
        for line in result[0]:
            box = line[0]  # List of 4 points: [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
            text, confidence = line[1]
            
            # Convert 4 points to standard flat bounding box [x_min, y_min, x_max, y_max]
            x_min = int(min(pt[0] for pt in box))
            y_min = int(min(pt[1] for pt in box))
            x_max = int(max(pt[0] for pt in box))
            y_max = int(max(pt[1] for pt in box))
            
            clean_text = text.strip()
            ocr_elements.append({
                "text": clean_text,
                "confidence": float(confidence),
                "bbox": [x_min, y_min, x_max, y_max]
            })
            full_text_lines.append(clean_text)
            
        full_text = " ".join(full_text_lines)
        msg = f"[PaddleOCR] Successfully extracted {len(ocr_elements)} text lines."
        print(msg)
        if log_callback: log_callback(msg)
        return {
            "elements": ocr_elements,
            "full_text": full_text
        }
    except Exception as e:
        msg = f"[PaddleOCR] Failed to run PaddleOCR: {e}"
        print(msg)
        if log_callback: log_callback(msg)
        return {"elements": [], "full_text": ""}
