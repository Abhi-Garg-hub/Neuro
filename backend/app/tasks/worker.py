import os
import time
import hashlib
import traceback
import datetime
import json
import shutil
from PIL import Image
from concurrent.futures import ThreadPoolExecutor

from app.tasks.celery_app import celery_app
from app.database import SessionLocal
from app.models import Analysis, ComparisonAnalysis
from app.config import settings

# Import AI pipeline services
from app.services.saliency import compute_attention_maps, get_saliency_model
from app.services.ocr import run_ocr
from app.services.memorability import predict_memorability
from app.services.metrics import compute_metrics_from_perception
from app.services.perception import extract_perception_data
from app.services.reasoning import generate_reasoning_insights
from app.services.validation import validate_recommendations, validate_comparative_recommendations
from app.services.vlm_provider import call_vlm
from app.services.generation import generate_creative_variants
from app.services.benchmarks import get_campaign_benchmarks, format_benchmark_comparison
from app.services.platform_rules import evaluate_platform_compliance
from app.services.difference_engine import run_difference_engine
from app.services.comparison_engine import generate_comparative_analysis
from app.services.video_processor import extract_video_frames, classify_video_segments, select_keyframes, aggregate_frame_signatures
from app.services.signature import extract_creative_signature
from app.services.comparative_reasoning import generate_comparative_insights
import cv2


NEUROBRAIN_VERSION = "v3.1.0"

# Perceptual hash support (try import, gracefully degrade if unavailable)
try:
    import imagehash
    HAS_IMAGEHASH = True
except ImportError:
    HAS_IMAGEHASH = False
    print("[Worker] imagehash not installed. Perceptual hash caching disabled.")

PHASH_HAMMING_THRESHOLD = 8

def get_image_hash(file_path: str) -> str:
    hasher = hashlib.md5()
    try:
        with open(file_path, "rb") as f:
            buf = f.read(65536)
            while len(buf) > 0:
                hasher.update(buf)
                buf = f.read(65536)
        return hasher.hexdigest()
    except Exception as e:
        print(f"Failed to calculate file hash: {e}")
        return str(time.time())

def get_image_phash(file_path: str):
    if not HAS_IMAGEHASH:
        return None
    try:
        img = Image.open(file_path)
        return str(imagehash.phash(img))
    except Exception as e:
        print(f"Failed to calculate perceptual hash: {e}")
        return None

def find_similar_phash(db_session, analysis_id: int, phash_str: str, threshold: int = PHASH_HAMMING_THRESHOLD):
    if not phash_str or not HAS_IMAGEHASH:
        return None
    target_hash = imagehash.hex_to_hash(phash_str)
    similar = db_session.query(Analysis).filter(
        Analysis.image_phash.isnot(None),
        Analysis.status == "SUCCESS",
        Analysis.id != analysis_id
    ).all()
    for candidate in similar:
        candidate_hash = imagehash.hex_to_hash(candidate.image_phash)
        hamming = target_hash - candidate_hash
        if hamming < threshold:
            return candidate
    return None

def resize_image_if_needed(file_path: str, max_dim: int = 1600) -> bool:
    try:
        img = Image.open(file_path)
        w, h = img.size
        if w > max_dim or h > max_dim:
            if w > h:
                new_w = max_dim
                new_h = int(h * (max_dim / w))
            else:
                new_h = max_dim
                new_w = int(w * (max_dim / h))
            img_resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            img_resized.save(file_path)
            print(f"Resized image from {w}x{h} to {new_w}x{new_h}")
            return True
    except Exception as e:
        print(f"Failed to resize image: {e}")
    return False

def calculate_signature_confidence(sig: dict, pipeline_signals: dict) -> dict:
    """
    Computes a confidence classification label (Measured, Estimated, AI Opinion, Unknown)
    for each of the 9 dimensions based on signal quality, model status, and fallbacks.
    """
    fallbacks = pipeline_signals.get("fallbacks", [])
    ocr_data = pipeline_signals.get("ocr_data", {})
    ocr_elements = ocr_data.get("elements", []) if isinstance(ocr_data, dict) else []
    
    # Check if VLM detected brand or CTA but OCR found nothing (possible OCR failure/inconsistency)
    vlm_brand = sig.get("metadata", {}).get("detected_brand_name", "") if isinstance(sig, dict) else ""
    vlm_cta = sig.get("metadata", {}).get("detected_cta_text", "") if isinstance(sig, dict) else ""
    has_vlm_text = (vlm_brand and str(vlm_brand).lower() != "none") or (vlm_cta and str(vlm_cta).lower() != "none")
    
    ocr_inconsistent = False
    if not ocr_elements and has_vlm_text:
        ocr_inconsistent = True
        
    # Check fallback statuses
    saliency_fallback = "Saliency->OpenCV" in fallbacks
    ocr_fallback = "PaddleOCR->VLM" in fallbacks
    mem_source = sig.get("metadata", {}).get("memorability_source", "resmem")

    DIMENSION_NAMES = [
        "curiosity", "brand_salience", "value_clarity", "attention_stability",
        "memory_reinforcement", "visual_complexity", "cognitive_load",
        "cta_strength", "emotional_resonance"
    ]
    
    confidence = {}
    for dim in DIMENSION_NAMES:
        if dim in ["curiosity", "emotional_resonance"]:
            # Narrative/subjective dimensions from VLM
            confidence[dim] = "AI Opinion"
            
        elif dim == "memory_reinforcement":
            # Dependent on memorability engine type
            if mem_source == "resmem":
                confidence[dim] = "Measured"
            elif mem_source == "heuristic":
                confidence[dim] = "Estimated"
            else:
                confidence[dim] = "Unknown"
                
        elif dim == "attention_stability":
            if saliency_fallback:
                confidence[dim] = "Estimated"
            else:
                confidence[dim] = "Measured"
                
        elif dim == "visual_complexity":
            # Visual clutter is computed directly on pixels via OpenCV
            confidence[dim] = "Measured"
            
        elif dim == "cognitive_load":
            # Computed from visual complexity and OCR character counts
            if ocr_fallback or ocr_inconsistent:
                confidence[dim] = "Estimated"
            else:
                confidence[dim] = "Measured"
                
        elif dim in ["brand_salience", "cta_strength"]:
            # Measured if OCR was fully operational, AI Opinion if VLM emulated or inconsistent
            if ocr_inconsistent:
                confidence[dim] = "AI Opinion"
            elif ocr_fallback:
                confidence[dim] = "AI Opinion"
            else:
                confidence[dim] = "Measured"
                
        elif dim == "value_clarity":
            # Combination of contrast and hierarchy scores
            if ocr_fallback or saliency_fallback or ocr_inconsistent:
                confidence[dim] = "Estimated"
            else:
                confidence[dim] = "Measured"
                
        else:
            confidence[dim] = "Unknown"
            
    return confidence

def classify_ocr_element(text: str, bbox: list = None, img_h: int = None) -> str:
    text_lower = text.lower().strip()
    
    # 1. CTA keywords
    cta_keywords = {
        "shop", "buy", "join", "sign up", "download", "order", "learn more",
        "get started", "try", "click", "subscribe", "register", "apply", "get now",
        "order now", "shop now", "book now", "find out", "visit", "get", "claim",
        "redeem", "grab", "start"
    }
    if any(kw in text_lower for kw in cta_keywords):
        return "cta"
        
    # 2. Offer / Promotion / Price
    offer_keywords = {"%", "off", "discount", "free", "save", "deal", "promo", "code", "sale"}
    if any(kw in text_lower for kw in offer_keywords) or "$" in text_lower or "€" in text_lower or "£" in text_lower:
        return "offer"
        
    # 3. Body Copy vs Headline / Tagline based on length
    word_count = len(text_lower.split())
    if word_count > 10:
        return "body_copy"
        
    # 4. Position-based headline vs tagline
    # Bounding box coordinates: [x_min, y_min, x_max, y_max]
    if bbox and len(bbox) >= 4 and img_h:
        y_min = bbox[1]
        # Headline is usually in the top half
        if y_min < img_h * 0.45:
            return "headline"
        else:
            return "tagline"
            
    # Default to headline for short texts, tagline for medium
    if word_count <= 4:
        return "headline"
    return "tagline"

def run_single_asset_pipeline(
    image_path: str,
    analysis_id: int,
    asset_label: str,
    heatmap_dir: str,
    log_callback=None
) -> dict:
    if log_callback is None:
        def log_callback(msg):
            print(f">>> [NB-{asset_label.upper()} #{analysis_id}] {msg}")
            
    log_callback(f"Starting {asset_label} asset pipeline...")
    
    # Resize if needed
    resize_image_if_needed(image_path, max_dim=1600)
    
    orig_filename = os.path.basename(image_path)
    base_name, _ = os.path.splitext(orig_filename)
    
    heatmap_name = f"heatmap_{analysis_id}_{asset_label}_{base_name}.png"
    density_name = f"density_{analysis_id}_{asset_label}_{base_name}.png"
    heatmap_path = os.path.join(heatmap_dir, heatmap_name)
    density_path = os.path.join(heatmap_dir, density_name)
    
    fallbacks = []
    t_start = time.time()
    
    log_callback("Phase 1: Parallel signal extraction (High Throughput)...")
    t_parallel_start = time.time()
    
    with ThreadPoolExecutor(max_workers=3) as executor:
        def run_saliency():
            try:
                log_callback(" -> Starting Saliency (NeuroBrain Saliency Engine)...")
                compute_attention_maps(image_path, heatmap_path, density_path, log_callback=log_callback)
                return True
            except Exception as e:
                fallbacks.append("Saliency->OpenCV")
                log_callback(f" -> ERROR: Saliency Engine failed: {e}")
                return False

        def run_text_mining():
            try:
                log_callback(" -> Starting Text Mining (PaddleOCR)...")
                return run_ocr(image_path, log_callback=log_callback)
            except Exception as e:
                fallbacks.append("PaddleOCR->VLM")
                log_callback(f" -> ERROR: PaddleOCR failed: {e}")
                return {"elements": [], "full_text": ""}

        def run_mem_score():
            try:
                log_callback(" -> Starting Memorability (ResMem)...")
                return predict_memorability(image_path, log_callback=log_callback)
            except Exception as e:
                fallbacks.append("ResMem->Heuristic")
                log_callback(f" -> ERROR: ResMem failed: {e}")
                return 0.5

        future_saliency = executor.submit(run_saliency)
        future_ocr = executor.submit(run_text_mining)
        future_mem = executor.submit(run_mem_score)

        future_saliency.result()
        raw_ocr = future_ocr.result()
        memorability_score = future_mem.result()
        
    t_parallel = time.time() - t_parallel_start
    
    log_callback("Phase 2: Executing local Perception extraction...")
    t_perception_start = time.time()
    perception = extract_perception_data(
        image_path=image_path,
        heatmap_path=heatmap_path,
        log_callback=log_callback,
        run_vlm=False
    )
    if "error" in perception:
        raise RuntimeError(f"Local Perception failed: {perception['error']}")
        
    t_perception = time.time() - t_perception_start
    
    # Enrich perception with elements for metrics
    ocr_elements = raw_ocr.get("elements", [])
    synthetic_elements = []
    if ocr_elements:
        img_h = None
        try:
            from PIL import Image
            with Image.open(image_path) as img:
                _, img_h = img.size
        except Exception:
            pass

        for ocr_el in ocr_elements:
            text_val = ocr_el.get("text", "")
            bbox_val = ocr_el.get("bbox")
            category_val = classify_ocr_element(text_val, bbox_val, img_h)
            synthetic_elements.append({
                "text": text_val,
                "category": category_val,
                "bbox": bbox_val,
                "confidence": ocr_el.get("confidence")
            })
    perception["elements"] = synthetic_elements
    
    log_callback("Phase 4: Calculating pixel-level layout metrics...")
    t_metrics_start = time.time()
    d_path = density_path if os.path.exists(density_path) else None
    metrics = compute_metrics_from_perception(perception, d_path, image_path)
    t_metrics = time.time() - t_metrics_start
    
    saliency_stats = {
        "dispersion": perception.get("dispersion", "unknown"),
        "quadrants": perception.get("quadrants", {}),
        "hotspots": perception.get("hotspots", [])
    }
    
    return {
        "heatmap_path": heatmap_path,
        "heatmap_url": f"/media/heatmaps/{heatmap_name}",
        "density_map_path": density_path,
        "density_map_url": f"/media/heatmaps/{density_name}",
        "ocr_data": raw_ocr,
        "memorability_score": memorability_score,
        "saliency_stats": saliency_stats,
        "perception_data": perception,
        "layout_metrics": metrics,
        "fallbacks": fallbacks,
        "timing": {
            "parallel_signals": round(t_parallel, 2),
            "perception": round(t_perception, 2),
            "metrics": round(t_metrics, 2),
            "total": round(time.time() - t_start, 2)
        }
    }

@celery_app.task(name="app.tasks.worker.process_analysis_task")
def process_analysis_task(analysis_id: int):
    print(f"Starting optimized v3 analysis task for ID: {analysis_id}")
    db = SessionLocal()
    log_db = SessionLocal()
    t_start = time.time()
    fallbacks = []
    
    try:
        analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
        if not analysis:
            print(f"Error: Analysis record {analysis_id} not found.")
            log_db.close()
            return False

        logs = []
        _log_db_batch = []
        log_lock = __import__('threading').Lock()
        
        def _flush_log_batch():
            """Write accumulated logs to DB in a single batch."""
            from sqlalchemy.orm.attributes import flag_modified
            batch_to_write = []
            current_logs = []
            
            with log_lock:
                if not _log_db_batch:
                    return
                batch_to_write = list(_log_db_batch)
                _log_db_batch.clear()
                current_logs = list(logs)
                
            if not batch_to_write:
                return
                
            try:
                current_analysis = log_db.query(Analysis).filter(Analysis.id == analysis_id).first()
                if not current_analysis:
                    return
                n_status = "SUCCESS" if current_analysis.neurobrain_review else "PROCESSING"
                latest_msg = batch_to_write[-1] if batch_to_write else ""
                n_step = "Processing..."
                if current_analysis.progress and isinstance(current_analysis.progress, dict):
                    n_step = current_analysis.progress.get("neurobrain", {}).get("step", "Processing...")
                    
                if "Initializing" in latest_msg: n_step = "Initializing V3 Pipeline..."
                elif "Optimizing" in latest_msg: n_step = "Resizing & Optimizing Asset..."
                elif "fingerprint" in latest_msg: n_step = "Generating asset identity..."
                elif "cache" in latest_msg: n_step = "Scanning intelligence cache..."
                elif "Phase 1" in latest_msg: n_step = "Extracting parallel AI signals..."
                elif "Attention" in latest_msg or "Saliency" in latest_msg: n_step = "NeuroBrain Saliency Engine..."
                elif "OCR" in latest_msg: n_step = "PaddleOCR Text Mining..."
                elif "Memorability" in latest_msg: n_step = "ResMem Memory Prediction..."
                elif "Aesthetic" in latest_msg: n_step = "VLM Aesthetic Estimation..."
                elif "Phase 2" in latest_msg: n_step = "VLM Perception Engine..."
                elif "Phase 3" in latest_msg: n_step = "Marketing Intelligence Layer..."
                elif "Phase 4" in latest_msg: n_step = "Layout Metrics Calculation..."
                elif "Phase 5" in latest_msg: n_step = "Reasoning & Recommendation Engine..."
                elif "Phase 6" in latest_msg or "Audit Validation" in latest_msg: n_step = "Audit Validation..."
                elif "completed" in latest_msg: n_step = "Audit Complete"
                current_analysis.progress = {
                    "logs": current_logs,
                    "neurobrain": {"status": n_status, "step": n_step}
                }
                flag_modified(current_analysis, "progress")
                log_db.commit()
            except Exception as log_err:
                log_db.rollback()
                print(f"[log_step] Failed to write log batch to DB: {log_err}")
        
        def log_step(msg: str):
            from sqlalchemy.orm.attributes import flag_modified
            timestamp = datetime.datetime.now().strftime("%H:%M:%S")
            log_line = f"[{timestamp}] {msg}"
            
            should_flush = False
            with log_lock:
                logs.append(log_line)
                _log_db_batch.append(msg)
                if len(_log_db_batch) >= 5:
                    should_flush = True
            
            if should_flush:
                _flush_log_batch()
            
            print(f">>> [NB-WORKER #{analysis_id}] {log_line}")
            
            # Broadcast update via Redis Pub/Sub in real time
            try:
                import redis
                r_client = redis.Redis.from_url(settings.REDIS_URL)
                n_status = "PROCESSING"
                if "completed" in msg or "complete" in msg.lower():
                    n_status = "SUCCESS"
                
                n_step = "Processing..."
                if "Initializing" in msg: n_step = "Initializing V3 Pipeline..."
                elif "Optimizing" in msg: n_step = "Resizing & Optimizing Asset..."
                elif "fingerprint" in msg: n_step = "Generating asset identity..."
                elif "cache" in msg: n_step = "Scanning intelligence cache..."
                elif "Phase 1" in msg: n_step = "Extracting parallel AI signals..."
                elif "Attention" in msg or "Saliency" in msg: n_step = "NeuroBrain Saliency Engine..."
                elif "OCR" in msg: n_step = "PaddleOCR Text Mining..."
                elif "Memorability" in msg: n_step = "ResMem Memory Prediction..."
                elif "Aesthetic" in msg: n_step = "VLM Aesthetic Estimation..."
                elif "Phase 2" in msg: n_step = "VLM Perception Engine..."
                elif "Phase 3" in msg: n_step = "Marketing Intelligence Layer..."
                elif "Phase 4" in msg: n_step = "Layout Metrics Calculation..."
                elif "Phase 5" in msg: n_step = "Reasoning & Recommendation Engine..."
                elif "Phase 6" in msg or "Audit Validation" in msg: n_step = "Audit Validation..."
                elif "completed" in msg: n_step = "Audit Complete"
                
                payload = {
                    "status": n_status,
                    "progress": {
                        "logs": list(logs),
                        "neurobrain": {"status": n_status, "step": n_step}
                    },
                    "error_message": None
                }
                r_client.publish(f"analysis:progress:{analysis_id}", json.dumps(payload))
            except Exception:
                pass

        log_step("Initializing NeuroBrain V3 pipelines...")
        analysis.status = "PROCESSING"
        db.commit()

        log_step("Optimizing creative dimensions (max 1600px)...")
        t_resize_start = time.time()
        resized = resize_image_if_needed(analysis.original_path, max_dim=1600)
        t_resize = time.time() - t_resize_start

        log_step("Calculating unique image fingerprint (MD5)...")
        img_hash = get_image_hash(analysis.original_path)
        analysis.image_hash = img_hash
        analysis.neurobrain_version = NEUROBRAIN_VERSION
        db.commit()
        
        log_step("Computing perceptual hash for similar-image matching...")
        img_phash = get_image_phash(analysis.original_path)
        analysis.image_phash = img_phash
        db.commit()
        
        log_step("Checking intelligence cache for identical creative...")
        cached = db.query(Analysis).filter(
            Analysis.image_hash == img_hash,
            Analysis.status == "SUCCESS",
            Analysis.id != analysis.id
        ).order_by(Analysis.created_at.desc()).first()
        


        cache_source = None
        re_run_vlm = False

        if cached:
            cache_source = cached.id
            cached_version = getattr(cached, 'neurobrain_version', None)
            version_stale = cached_version != NEUROBRAIN_VERSION
            
            if version_stale:
                log_step(f"MD5 CACHE HIT but version changed ({cached_version} -> {NEUROBRAIN_VERSION}). Re-using Phase 1 signals, re-running VLM stages...")
                re_run_vlm = True
            else:
                log_step("MATCH FOUND (MD5): Loading intelligence from cache...")
                t_cache_start = time.time()
                
                # Copy all cached fields
                analysis.ocr_content = cached.ocr_content
                analysis.layout_metrics = cached.layout_metrics
                analysis.attention_score = cached.attention_score
                analysis.cta_score = cached.cta_score
                analysis.hierarchy_score = cached.hierarchy_score
                analysis.clutter_score = cached.clutter_score
                analysis.ocr_text = cached.ocr_text
                analysis.neurobrain_review = cached.neurobrain_review
                analysis.memorability_score = cached.memorability_score
                analysis.aesthetic_score = cached.aesthetic_score
                analysis.perception_data = cached.perception_data
                analysis.benchmark_comparison = cached.benchmark_comparison
                analysis.platform_compliance = cached.platform_compliance
                analysis.cache_source_id = cached.id
                
                orig_filename = os.path.basename(analysis.original_path)
                base_name, _ = os.path.splitext(orig_filename)
                heatmap_name = f"heatmap_{analysis_id}_{base_name}.png"
                density_name = f"density_{analysis_id}_{base_name}.png"
                heatmap_path = os.path.join(settings.HEATMAP_DIR, heatmap_name)
                density_path = os.path.join(settings.HEATMAP_DIR, density_name)
                
                if cached.heatmap_path and os.path.exists(cached.heatmap_path):
                    shutil.copy2(cached.heatmap_path, heatmap_path)
                    analysis.heatmap_path = heatmap_path
                    analysis.heatmap_url = f"/media/heatmaps/{heatmap_name}"
                    
                if cached.density_map_path and os.path.exists(cached.density_map_path):
                    shutil.copy2(cached.density_map_path, density_path)
                    analysis.density_map_path = density_path
                    analysis.density_map_url = f"/media/heatmaps/{density_name}"
                
                analysis.status = "SUCCESS"
                analysis.timing_breakdown = {"cache_load": round(time.time() - t_cache_start, 2)}
                log_step("Cache load complete. Dashboard ready.")
                _flush_log_batch()
                db.commit()
                return True

        if not cached and img_phash:
            log_step("No MD5 match. Checking perceptual hash for similar creative...")
            phash_cached = find_similar_phash(db, analysis.id, img_phash)

            if phash_cached:
                cache_source = phash_cached.id
                log_step(f"PHASH CACHE HIT (hamming distance < {PHASH_HAMMING_THRESHOLD}). Re-using Phase 1 signals, re-running VLM stages for new dimensions...")
                analysis.cache_source_id = phash_cached.id
                
                # Copy Phase 1 signals from similar cache
                analysis.memorability_score = phash_cached.memorability_score
                analysis.aesthetic_score = phash_cached.aesthetic_score
                
                if phash_cached.ocr_content:
                    analysis.ocr_content = phash_cached.ocr_content
                    analysis.ocr_text = phash_cached.ocr_text
                    raw_ocr = phash_cached.ocr_content
                else:
                    raw_ocr = {"elements": [], "full_text": ""}
                
                re_run_vlm = True
        
        if cache_source:
            log_step(f"Using cached data from analysis #{cache_source}. Re-running VLM stages only...")
        else:
            log_step("Fresh analysis required. Proceeding with full V3 pipeline...")

        orig_filename = os.path.basename(analysis.original_path)
        base_name, _ = os.path.splitext(orig_filename)
        
        heatmap_name = f"heatmap_{analysis_id}_{base_name}.png"
        density_name = f"density_{analysis_id}_{base_name}.png"
        heatmap_path = os.path.join(settings.HEATMAP_DIR, heatmap_name)
        density_path = os.path.join(settings.HEATMAP_DIR, density_name)

        if re_run_vlm and cache_source:
            log_step("Cache hit: copying Phase 1 signal files from cached analysis...")
            phash_cached_obj = db.query(Analysis).filter(Analysis.id == cache_source).first()
            if phash_cached_obj and phash_cached_obj.heatmap_path and os.path.exists(phash_cached_obj.heatmap_path):
                shutil.copy2(phash_cached_obj.heatmap_path, heatmap_path)
                analysis.heatmap_path = heatmap_path
                analysis.heatmap_url = f"/media/heatmaps/{heatmap_name}"
            if phash_cached_obj and phash_cached_obj.density_map_path and os.path.exists(phash_cached_obj.density_map_path):
                shutil.copy2(phash_cached_obj.density_map_path, density_path)
                analysis.density_map_path = density_path
                analysis.density_map_url = f"/media/heatmaps/{density_name}"
            
            if not analysis.ocr_content:
                raw_ocr = {"elements": [], "full_text": ""}
                analysis.ocr_content = raw_ocr
                analysis.ocr_text = ""
            else:
                raw_ocr = analysis.ocr_content
            
            memorability_score = analysis.memorability_score or 0.5
            aesthetic_score = analysis.aesthetic_score or "Acceptable"
            t_parallel = 0
            
            log_step("Skipping Phase 1 (signals from cache). Proceeding to VLM stages...")
        else:
            # Extract values BEFORE thread dispatch to avoid cross-thread ORM access
            _original_path = analysis.original_path
            
            log_step("Phase 1: Parallel signal extraction (High Throughput)...")
            t_parallel_start = time.time()
            
            with ThreadPoolExecutor(max_workers=3) as executor:
                # 1. Saliency (NeuroBrain Saliency Engine)
                def run_saliency():
                    try:
                        log_step(" -> Starting Saliency (NeuroBrain Saliency Engine)...")
                        compute_attention_maps(_original_path, heatmap_path, density_path, log_callback=log_step)
                        return True
                    except Exception as e:
                        fallbacks.append("Saliency->OpenCV")
                        log_step(f" -> ERROR: Saliency Engine failed: {e}")
                        return False

                # 2. Text Mining (PaddleOCR)
                def run_text_mining():
                    try:
                        log_step(" -> Starting Text Mining (PaddleOCR)...")
                        return run_ocr(_original_path, log_callback=log_step)
                    except Exception as e:
                        fallbacks.append("PaddleOCR->VLM")
                        log_step(f" -> ERROR: PaddleOCR failed: {e}")
                        return {"elements": [], "full_text": ""}

                # 3. Memorability (ResMem)
                def run_mem_score():
                    try:
                        log_step(" -> Starting Memorability (ResMem)...")
                        return predict_memorability(_original_path, log_callback=log_step)
                    except Exception as e:
                        fallbacks.append("ResMem->Heuristic")
                        log_step(f" -> ERROR: ResMem failed: {e}")
                        return 0.5

                # Dispatch threads
                future_saliency = executor.submit(run_saliency)
                future_ocr = executor.submit(run_text_mining)
                future_mem = executor.submit(run_mem_score)

                # Wait for results
                future_saliency.result()
                raw_ocr = future_ocr.result()
                memorability_score = future_mem.result()

            # Initialize default aesthetic score before VLM override in Phase 2
            aesthetic_score = "Acceptable"
                        
            t_parallel = time.time() - t_parallel_start

            # Defensive: ensure main db session is still healthy after parallel execution
            try:
                db.expire_all()
                # Re-fetch the analysis to ensure it's fresh
                analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
            except Exception:
                # If session is broken, create a fresh one
                db.close()
                db = SessionLocal()
                analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
                if not analysis:
                    print(f"Error: Analysis record {analysis_id} lost after parallel phase.")
                    return False

            
            log_step("Writing Phase 1 signals to database...")
            analysis.heatmap_path = heatmap_path
            analysis.heatmap_url = f"/media/heatmaps/{heatmap_name}"
            analysis.density_map_path = density_path
            analysis.density_map_url = f"/media/heatmaps/{density_name}"
            analysis.ocr_content = raw_ocr
            analysis.ocr_text = raw_ocr.get("full_text", "")
            analysis.memorability_score = memorability_score
            analysis.aesthetic_score = aesthetic_score
            db.commit()
        
        # Check if heatmap and density maps were generated
        if not os.path.exists(heatmap_path) or not os.path.exists(density_path):
            log_step("WARNING: Heatmap/density files not generated. Pipeline will produce degraded results.")
        
        log_step("Phase 2: Executing local Perception extraction...")
        t_perception_start = time.time()
        perception = extract_perception_data(
            image_path=analysis.original_path,
            heatmap_path=heatmap_path,
            log_callback=log_step,
            run_vlm=False
        )
        if "error" in perception:
            raise RuntimeError(f"Local Perception failed: {perception['error']}")
            
        t_perception = time.time() - t_perception_start
        # Extract aesthetic score from perception (initially Acceptable before VLM run in reasoning insights)
        aesthetic_score = perception.get("aesthetic_score", "Acceptable")
        log_step(f" -> Local Perception data extracted. Aesthetics initialized as: {aesthetic_score}")


        log_step("Phase 3: Executing Strategic Reasoning Layer (Merged Intelligence)...")
        t_reasoning_start = time.time()
        
        # NeuroBrain Strategic Audit (Two-Stage VLM)
        log_step(" -> Generating Evidence-Backed Strategic Audit...")
        raw_audit_data = generate_reasoning_insights(
            image_path=analysis.original_path,
            ocr_data=raw_ocr,
            perception_data=perception,
            log_callback=log_step
        )
        
        if "error" in raw_audit_data:
            raise RuntimeError(f"VLM Strategic Audit failed: {raw_audit_data['error']}")

        strategy_intel = raw_audit_data.get("strategy", {})
        log_step(f" -> Reasoning complete. Campaign: {strategy_intel.get('campaign_type', 'unknown')}. Synthesizing recommendations...")
        
        perception["marketing_intel"] = strategy_intel
        synthetic_elements = []
        intel_elements = strategy_intel.get("marketing_elements", {})
        ocr_elements = raw_ocr.get("elements", [])
        
        # If the model didn't return marketing_elements (as it's optional in some schemas), use heuristics or skip
        if intel_elements:
            for cat, texts in intel_elements.items():
                if not isinstance(texts, list): continue
                for t in texts:
                    for ocr_el in ocr_elements:
                        text_str = ocr_el.get("text", "")
                        # Normalize text comparison to avoid mismatching casing/whitespace
                        t_norm = t.strip().lower()
                        text_norm = text_str.strip().lower()
                        if t_norm in text_norm or text_norm in t_norm:
                            synthetic_elements.append({
                                "text": ocr_el.get("text"),
                                "category": cat,
                                "bbox": ocr_el.get("bbox"),
                                "confidence": ocr_el.get("confidence")
                            })
                            
        # Safety net: if synthetic_elements is empty, fall back to OCR elements directly
        if not synthetic_elements and ocr_elements:
            log_step(" -> Synthetic elements matching produced no results. Falling back to raw OCR elements directly...")
            img_h = None
            try:
                from PIL import Image
                with Image.open(analysis.original_path) as img:
                    _, img_h = img.size
            except Exception:
                pass
            for ocr_el in ocr_elements:
                text_val = ocr_el.get("text", "")
                bbox_val = ocr_el.get("bbox")
                category_val = classify_ocr_element(text_val, bbox_val, img_h)
                synthetic_elements.append({
                    "text": text_val,
                    "category": category_val,
                    "bbox": bbox_val,
                    "confidence": ocr_el.get("confidence")
                })
        perception["elements"] = synthetic_elements

        analysis.perception_data = perception
        db.commit()

        log_step("Phase 4: Calculating pixel-level layout metrics...")
        t_metrics_start = time.time()
        # Verify density path exists before calling layout metrics
        d_path = density_path if os.path.exists(density_path) else None
        metrics = compute_metrics_from_perception(perception, d_path, analysis.original_path)
        
        analysis.layout_metrics = metrics
        analysis.attention_score = metrics.get("attention_score", 50)
        
        cta_val = metrics.get("cta_score", None)
        if isinstance(cta_val, dict):
            cta_val = cta_val.get("score", None)
        if cta_val is not None:
            analysis.cta_score = int(max(0, min(100, cta_val)))
        else:
            analysis.cta_score = None
        analysis.hierarchy_score = metrics.get("hierarchy_score", 50)
        analysis.clutter_score = metrics.get("clutter_score", 50)
        t_metrics = time.time() - t_metrics_start
        log_step(" -> Layout metrics calculated (Attention, CTA, Clutter).")

        # Calculate benchmarks comparison
        campaign_type = analysis.campaign_objective
        if campaign_type:
            try:
                log_step(f"Calculating campaign benchmarks for objective: {campaign_type}...")
                benchmarks = get_campaign_benchmarks(campaign_type, db)
                if benchmarks:
                    current_metrics = {
                        "attention_score": analysis.attention_score,
                        "cta_score": analysis.cta_score,
                        "hierarchy_score": analysis.hierarchy_score,
                        "clutter_score": analysis.clutter_score,
                        "memorability_score": analysis.memorability_score,
                        "layout_metrics": metrics
                    }
                    comparison = format_benchmark_comparison(current_metrics, benchmarks)
                    analysis.benchmark_comparison = comparison
                    log_step(" -> Benchmark comparison computed and stored.")
                else:
                    log_step(" -> Benchmarks skipped: less than 5 records exist for this objective.")
            except Exception as e:
                log_step(f" -> ERROR: Benchmark calculation failed: {e}")

        # Calculate platform compliance
        target_platform = analysis.target_platform
        if target_platform:
            try:
                log_step(f"Evaluating design compliance for platform: {target_platform}...")
                with Image.open(analysis.original_path) as img:
                    dimensions = img.size
                compliance = evaluate_platform_compliance(
                    platform=target_platform,
                    image_dimensions=dimensions,
                    ocr_data=raw_ocr,
                    perception_data=perception,
                    metrics=metrics
                )
                analysis.platform_compliance = compliance
                log_step(" -> Platform compliance evaluation complete.")
            except Exception as e:
                log_step(f" -> ERROR: Platform compliance check failed: {e}")

        log_step("Phase 5: Validation Layer execution (Final Pruning)...")
        perception["memorability_score"] = memorability_score
        perception["attention_score"] = analysis.attention_score
        perception["layout_metrics"] = metrics
        final_review = validate_recommendations(
            reasoning_data=raw_audit_data,
            perception_data=perception
        )
        
        # Store as dict directly in the JSON column
        analysis.neurobrain_review = final_review
        t_reasoning = time.time() - t_reasoning_start
        log_step(" -> Recommendations validated against deterministic rules.")
        
        if fallbacks:
            analysis.fallbacks = fallbacks
            log_step(f" -> Fallbacks recorded: {', '.join(fallbacks)}")
        
        analysis.timing_breakdown = {
            "resize": round(t_resize, 2),
            "parallel_signals": round(t_parallel, 2),
            "perception": round(t_perception, 2),
            "reasoning": round(t_reasoning, 2),
            "metrics": round(t_metrics, 2),
            "total": round(time.time() - t_start, 2)
        }
        
        analysis.aesthetic_score = perception.get("aesthetic_score", "Acceptable")
        analysis.neurobrain_version = NEUROBRAIN_VERSION

        
        analysis.status = "SUCCESS"
        log_step("NeuroBrain pipeline execution completed successfully!")
        _flush_log_batch()
        db.commit()
        return True

    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass  # Session may be too corrupt to rollback
        
        error_msg = f"Pipeline execution failed: {str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        
        # Flush any remaining logs before writing failure
        try:
            _flush_log_batch()
        except Exception:
            pass
        
        # Use a completely fresh session to write failure status
        fail_db = SessionLocal()
        try:
            analysis_failed = fail_db.query(Analysis).filter(Analysis.id == analysis_id).first()
            if analysis_failed:
                analysis_failed.status = "FAILURE"
                analysis_failed.error_message = str(e)
                fail_db.commit()
                
                # Broadcast failure to Redis Pub/Sub
                try:
                    import redis
                    r_client = redis.Redis.from_url(settings.REDIS_URL)
                    payload = {
                        "status": "FAILURE",
                        "progress": {
                            "logs": list(logs),
                            "neurobrain": {"status": "FAILURE", "step": "Failed"}
                        },
                        "error_message": str(e)
                    }
                    r_client.publish(f"analysis:progress:{analysis_id}", json.dumps(payload))
                except Exception:
                    pass
        except Exception as db_err:
            fail_db.rollback()
            print(f"Failed to write failure status to DB: {db_err}")
        finally:
            fail_db.close()
        return False
    finally:
        try:
            db.close()
        except Exception:
            pass
        try:
            log_db.close()
        except Exception:
            pass

@celery_app.task(name="app.tasks.worker.process_optimization_task")
def process_optimization_task(analysis_id: int):
    print(f"Starting optimization task for ID: {analysis_id}")
    db = SessionLocal()
    try:
        analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
        if not analysis:
            print(f"Error: Analysis record {analysis_id} not found.")
            return False

        analysis.status = "PROCESSING"
        db.commit()

        if not analysis.ocr_content or not analysis.layout_metrics:
            raise ValueError("Original analysis results (OCR, metrics) are missing. Run original analysis first.")

        orig_metrics = analysis.layout_metrics
        ocr_content = analysis.ocr_content

        print(f"[{analysis_id}] Optim Step 1: Querying VLM for structured recommendations...")
        prompt = f"""You are a conversion rate optimization expert. 
Based on these detected text elements and layout metrics, suggest 3 specific visual optimizations.
OCR Content: {json.dumps(ocr_content, indent=2)}
Layout Metrics: {json.dumps(orig_metrics, indent=2)}
Provide suggestions for boosting CTA visibility, headline clarity, and reducing clutter.
Output ONLY valid JSON as a list of objects exactly like this schema:
[
  {{
    "recommendation": "...",
    "priority": "high|medium|low",
    "expected_impact": "..."
  }}
]
"""
        recommendations_resp = call_vlm(prompt, image_paths=[analysis.original_path], temperature=0.3, top_p=0.9, timeout=60)
        recommendations = []
        if isinstance(recommendations_resp, list):
            recommendations = recommendations_resp
        elif isinstance(recommendations_resp, dict):
            # Robust key extraction
            for key in ["recommendations", "suggestions", "optimizations", "visual_optimizations"]:
                if key in recommendations_resp and isinstance(recommendations_resp[key], list):
                    recommendations = recommendations_resp[key]
                    break
            else:
                # Scan values to find any list of dicts/objects
                for val in recommendations_resp.values():
                    if isinstance(val, list) and (len(val) == 0 or isinstance(val[0], (dict, str))):
                        recommendations = val
                        break
                else:
                    # Fallback: if dict itself is a single recommendation
                    if any(k in recommendations_resp for k in ["recommendation", "priority"]):
                        recommendations = [recommendations_resp]
            
        metrics_copy = dict(orig_metrics)
        metrics_copy["recommendations"] = recommendations
        analysis.layout_metrics = metrics_copy
        db.commit()

        print(f"[{analysis_id}] Optim Step 2: Generating visual variants...")
        
        mapped_ocr = {"headlines": [], "ctas": []}
        perception = analysis.perception_data or {}
        intel = perception.get("marketing_intel", {})
        marketing_elements = intel.get("marketing_elements", {})
        
        headlines_text = [str(t).lower() for t in (marketing_elements.get("headline") or [])]
        ctas_text = [str(t).lower() for t in (marketing_elements.get("cta") or [])]
        
        ocr_elements = ocr_content.get("elements", [])
        
        for el in ocr_elements:
            text = el.get("text", "").lower()
            bbox = el.get("bbox")
            if not bbox or not isinstance(bbox, list) or len(bbox) < 4:
                continue
                
            box_dict = {"x": bbox[0], "y": bbox[1], "w": bbox[2] - bbox[0], "h": bbox[3] - bbox[1]}
            
            if any(h in text or text in h for h in headlines_text):
                mapped_ocr["headlines"].append({"text": text, "box": box_dict})
            elif any(c in text or text in c for c in ctas_text):
                mapped_ocr["ctas"].append({"text": text, "box": box_dict})

        variant_outputs = generate_creative_variants(
            analysis.original_path, 
            mapped_ocr, 
            settings.HEATMAP_DIR, 
            analysis_id
        )

        variants_result_list = []
        for key, info in variant_outputs.items():
            variant_name = info["name"]
            variant_path = info["file_path"]
            variant_url = info["file_url"]
            
            v_base = f"{key}_{analysis_id}"
            v_heatmap_name = f"heatmap_{v_base}.png"
            v_density_name = f"density_{v_base}.png"
            
            v_heatmap_path = os.path.join(settings.HEATMAP_DIR, v_heatmap_name)
            v_density_path = os.path.join(settings.HEATMAP_DIR, v_density_name)
            
            print(f"[{analysis_id}] Running saliency on {variant_name}...")
            compute_attention_maps(variant_path, v_heatmap_path, v_density_path)
            
            print(f"[{analysis_id}] Estimating metrics for {variant_name}...")
            var_d_path = v_density_path if os.path.exists(v_density_path) else None
            variant_metrics = compute_metrics_from_perception(perception, var_d_path, variant_path)
            
            deltas = {}
            for metric_key in ["attention_score", "cta_score", "hierarchy_score", "clutter_score", "contrast_score"]:
                orig_val = orig_metrics.get(metric_key, 50) or 0
                var_val = variant_metrics.get(metric_key, 50) or 0
                diff = var_val - orig_val
                sign = "+" if diff > 0 else ""
                deltas[f"{metric_key}_delta"] = f"{sign}{diff}"
                
            variants_result_list.append({
                "type": key,
                "name": variant_name,
                "image_path": variant_path,
                "image_url": variant_url,
                "heatmap_path": v_heatmap_path,
                "heatmap_url": f"/media/heatmaps/{v_heatmap_name}",
                "density_map_path": v_density_path,
                "density_map_url": f"/media/heatmaps/{v_density_name}",
                "layout_metrics": variant_metrics,
                "deltas": deltas
            })

        analysis.variants = variants_result_list
        analysis.status = "SUCCESS"
        db.commit()
        
        print(f"Successfully completed optimization task for ID: {analysis_id}")
        return True

    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        tb_str = traceback.format_exc()  # Capture traceback before any further operations
        print(f"Error processing optimization {analysis_id}: {str(e)}")
        print(tb_str)
        
        try:
            analysis_failed = db.query(Analysis).filter(Analysis.id == analysis_id).first()
            if analysis_failed:
                analysis_failed.status = "FAILURE"
                analysis_failed.error_message = f"Optimization Engine Crashed: {str(e)}\n\n{tb_str}"
                db.commit()
        except Exception as db_err:
            print(f"Failed to write optimization failure status: {db_err}")
            
        return False
    finally:
        db.close()


@celery_app.task(name="app.tasks.worker.process_comparison_task")
def process_comparison_task(comparison_id: int):
    print(f"Starting pairwise comparison task for ID: {comparison_id}")
    db = SessionLocal()
    log_db = SessionLocal()
    t_start = time.time()
    
    try:
        comparison = db.query(ComparisonAnalysis).filter(ComparisonAnalysis.id == comparison_id).first()
        if not comparison:
            print(f"Error: Comparison record {comparison_id} not found.")
            log_db.close()
            return False

        logs = []
        _log_db_batch = []
        log_lock = __import__('threading').Lock()
        
        def _flush_log_batch():
            from sqlalchemy.orm.attributes import flag_modified
            batch_to_write = []
            current_logs = []
            
            with log_lock:
                if not _log_db_batch:
                    return
                batch_to_write = list(_log_db_batch)
                _log_db_batch.clear()
                current_logs = list(logs)
                
            local_log_db = SessionLocal()
            try:
                current_comparison = local_log_db.query(ComparisonAnalysis).filter(ComparisonAnalysis.id == comparison_id).first()
                if not current_comparison:
                    return
                c_status = current_comparison.status
                latest_msg = batch_to_write[-1] if batch_to_write else ""
                n_step = "Processing..."
                if "Initializing" in latest_msg: n_step = "Initializing comparison..."
                elif "user creative" in latest_msg: n_step = "Processing user creative..."
                elif "benchmark creative" in latest_msg: n_step = "Processing benchmark creative..."
                elif "VLM side-by-side" in latest_msg: n_step = "Executing comparative reasoning..."
                elif "Difference Engine" in latest_msg: n_step = "Running difference engine..."
                elif "Validation" in latest_msg: n_step = "Validating recommendations..."
                elif "completed" in latest_msg: n_step = "Comparison Complete"
                
                current_comparison.progress = {
                    "logs": current_logs,
                    "neurobrain": {"status": c_status, "step": n_step}
                }
                flag_modified(current_comparison, "progress")
                local_log_db.commit()
            except Exception as log_err:
                local_log_db.rollback()
                print(f"[log_step_comp] Failed to write log batch to DB: {log_err}")
            finally:
                local_log_db.close()

                
        def log_step(msg: str):
            timestamp = datetime.datetime.now().strftime("%H:%M:%S")
            log_line = f"[{timestamp}] {msg}"
            with log_lock:
                logs.append(log_line)
                _log_db_batch.append(msg)
            _flush_log_batch()
            print(f">>> [NB-COMPARE #{comparison_id}] {log_line}")

        log_step("Initializing pairwise difference engine comparison...")
        comparison.status = "PROCESSING"
        db.commit()

        user_path = comparison.user_original_path
        bench_path = comparison.benchmark_original_path

        # --- FIX 9: Comparison Cache Check ---
        log_step("Calculating unique image fingerprints (MD5) for caching...")
        user_hash = get_image_hash(user_path)
        bench_hash = get_image_hash(bench_path)
        
        cached = db.query(ComparisonAnalysis).filter(
            ComparisonAnalysis.user_hash == user_hash,
            ComparisonAnalysis.benchmark_hash == bench_hash,
            ComparisonAnalysis.neurobrain_version == NEUROBRAIN_VERSION,
            ComparisonAnalysis.status == "SUCCESS",
            ComparisonAnalysis.id != comparison.id
        ).order_by(ComparisonAnalysis.created_at.desc()).first()

        if cached:
            log_step("MATCH FOUND: Loading pairwise comparison intelligence from cache...")
            t_cache_start = time.time()
            comparison.user_heatmap_url = cached.user_heatmap_url
            comparison.user_density_map_url = cached.user_density_map_url
            comparison.benchmark_heatmap_url = cached.benchmark_heatmap_url
            comparison.benchmark_density_map_url = cached.benchmark_density_map_url
            comparison.user_signature = cached.user_signature
            comparison.benchmark_signature = cached.benchmark_signature
            comparison.compatibility_status = cached.compatibility_status
            comparison.compatibility_reason = cached.compatibility_reason
            comparison.dimension_deltas = cached.dimension_deltas
            comparison.detected_gaps = cached.detected_gaps
            comparison.comparative_reasoning = cached.comparative_reasoning
            comparison.user_pipeline_signals = cached.user_pipeline_signals
            comparison.benchmark_pipeline_signals = cached.benchmark_pipeline_signals
            comparison.cache_source_id = cached.id
            
            comparison.status = "SUCCESS"
            comparison.timing_breakdown = {"cache_load": round(time.time() - t_cache_start, 2)}
            comparison.neurobrain_version = NEUROBRAIN_VERSION
            
            log_step("Comparison cache load complete. Dashboard ready.")
            _flush_log_batch()
            db.commit()
            return True
            
        # Store hashes for future caching
        comparison.user_hash = user_hash
        comparison.benchmark_hash = bench_hash
        comparison.neurobrain_version = NEUROBRAIN_VERSION
        db.commit()
        # --- END FIX 9 ---

        def is_video_file(path: str) -> bool:
            ext = os.path.splitext(path)[1].lower()
            return ext in [".mp4", ".mov", ".avi", ".webm"]

        is_user_video = is_video_file(user_path)
        is_bench_video = is_video_file(bench_path)

        t_user_elapsed = 0.0
        t_bench_elapsed = 0.0
        t_vlm_elapsed = 0.0

        if is_user_video or is_bench_video:
            log_step("At least one input is a video. Running video processing pipeline...")

            # --- USER ASSET ---
            t_user_start = time.time()
            if is_user_video:
                log_step("User asset is a video. Extracting frames...")
                user_frames_dir = os.path.join(settings.UPLOAD_DIR, f"frames_user_{comparison_id}")
                user_frames = extract_video_frames(user_path, user_frames_dir, log_callback=log_step)
                
                # Get video duration
                cap = cv2.VideoCapture(user_path)
                fps = cap.get(cv2.CAP_PROP_FPS)
                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                user_duration = total_frames / fps if fps > 0 else 0.0
                cap.release()
                
                user_segments = classify_video_segments(user_frames, user_duration)
                user_keyframes = select_keyframes(user_frames, user_segments)
                log_step(f"Selected {len(user_keyframes)} keyframes for analysis.")
                
                user_frame_sigs = []
                user_signals_list = []
                
                from app.services.memorability import check_torch_availability, _mem_disabled
                mem_source = "heuristic" if (_mem_disabled or not check_torch_availability()) else "resmem"
                
                for idx, frame in enumerate(user_keyframes):
                    log_step(f"Analyzing user keyframe {idx+1}/{len(user_keyframes)} (timestamp: {frame['timestamp_sec']}s)...")
                    frame_sig_label = f"user_frame_{frame['frame_index']}"
                    frame_signals = run_single_asset_pipeline(
                        image_path=frame["frame_path"],
                        analysis_id=comparison_id,
                        asset_label=frame_sig_label,
                        heatmap_dir=settings.HEATMAP_DIR,
                        log_callback=log_step
                    )
                    
                    frame_sig = extract_creative_signature(
                        image_path=frame["frame_path"],
                        heatmap_path=frame_signals["heatmap_path"],
                        ocr_data=frame_signals["ocr_data"],
                        saliency_stats=frame_signals["saliency_stats"],
                        memorability_score=frame_signals["memorability_score"],
                        memorability_source=mem_source,
                        layout_metrics=frame_signals["layout_metrics"],
                        log_callback=log_step
                    )
                    user_frame_sigs.append(frame_sig)
                    user_signals_list.append(frame_signals)
                    
                user_sig = aggregate_frame_signatures(user_frame_sigs, user_segments)
                # Use primary/hero frame (first frame/hook frame) as representative signals
                user_signals = user_signals_list[0] if user_signals_list else {}
                user_hero_path = user_keyframes[0]["frame_path"] if user_keyframes else user_path
            else:
                log_step("User asset is an image. Running local pipeline...")
                user_signals = run_single_asset_pipeline(
                    image_path=user_path,
                    analysis_id=comparison_id,
                    asset_label="user",
                    heatmap_dir=settings.HEATMAP_DIR,
                    log_callback=log_step
                )
                from app.services.memorability import check_torch_availability, _mem_disabled
                mem_source = "heuristic" if (_mem_disabled or not check_torch_availability()) else "resmem"
                user_sig = extract_creative_signature(
                    image_path=user_path,
                    heatmap_path=user_signals["heatmap_path"],
                    ocr_data=user_signals["ocr_data"],
                    saliency_stats=user_signals["saliency_stats"],
                    memorability_score=user_signals["memorability_score"],
                    memorability_source=mem_source,
                    layout_metrics=user_signals["layout_metrics"],
                    log_callback=log_step
                )
                user_hero_path = user_path
            t_user_elapsed = time.time() - t_user_start
            
            # --- BENCHMARK ASSET ---
            t_bench_start = time.time()
            if is_bench_video:
                log_step("Benchmark asset is a video. Extracting frames...")
                bench_frames_dir = os.path.join(settings.UPLOAD_DIR, f"frames_bench_{comparison_id}")
                bench_frames = extract_video_frames(bench_path, bench_frames_dir, log_callback=log_step)
                
                # Get video duration
                cap = cv2.VideoCapture(bench_path)
                fps = cap.get(cv2.CAP_PROP_FPS)
                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                bench_duration = total_frames / fps if fps > 0 else 0.0
                cap.release()
                
                bench_segments = classify_video_segments(bench_frames, bench_duration)
                bench_keyframes = select_keyframes(bench_frames, bench_segments)
                log_step(f"Selected {len(bench_keyframes)} keyframes for analysis.")
                
                bench_frame_sigs = []
                bench_signals_list = []
                
                for idx, frame in enumerate(bench_keyframes):
                    log_step(f"Analyzing benchmark keyframe {idx+1}/{len(bench_keyframes)} (timestamp: {frame['timestamp_sec']}s)...")
                    frame_sig_label = f"bench_frame_{frame['frame_index']}"
                    frame_signals = run_single_asset_pipeline(
                        image_path=frame["frame_path"],
                        analysis_id=comparison_id,
                        asset_label=frame_sig_label,
                        heatmap_dir=settings.HEATMAP_DIR,
                        log_callback=log_step
                    )
                    
                    frame_sig = extract_creative_signature(
                        image_path=frame["frame_path"],
                        heatmap_path=frame_signals["heatmap_path"],
                        ocr_data=frame_signals["ocr_data"],
                        saliency_stats=frame_signals["saliency_stats"],
                        memorability_score=frame_signals["memorability_score"],
                        memorability_source=mem_source,
                        layout_metrics=frame_signals["layout_metrics"],
                        log_callback=log_step
                    )
                    bench_frame_sigs.append(frame_sig)
                    bench_signals_list.append(frame_signals)
                    
                bench_sig = aggregate_frame_signatures(bench_frame_sigs, bench_segments)
                bench_signals = bench_signals_list[0] if bench_signals_list else {}
                bench_hero_path = bench_keyframes[0]["frame_path"] if bench_keyframes else bench_path
            else:
                log_step("Benchmark asset is an image. Running local pipeline...")
                bench_signals = run_single_asset_pipeline(
                    image_path=bench_path,
                    analysis_id=comparison_id,
                    asset_label="benchmark",
                    heatmap_dir=settings.HEATMAP_DIR,
                    log_callback=log_step
                )
                from app.services.memorability import check_torch_availability, _mem_disabled
                mem_source = "heuristic" if (_mem_disabled or not check_torch_availability()) else "resmem"
                bench_sig = extract_creative_signature(
                    image_path=bench_path,
                    heatmap_path=bench_signals["heatmap_path"],
                    ocr_data=bench_signals["ocr_data"],
                    saliency_stats=bench_signals["saliency_stats"],
                    memorability_score=bench_signals["memorability_score"],
                    memorability_source=mem_source,
                    layout_metrics=bench_signals["layout_metrics"],
                    log_callback=log_step
                )
                bench_hero_path = bench_path
            t_bench_elapsed = time.time() - t_bench_start

            # --- Compute Confidence Scores ---
            log_step("Calculating signature confidence scores...")
            user_sig["confidence"] = calculate_signature_confidence(user_sig, user_signals)
            bench_sig["confidence"] = calculate_signature_confidence(bench_sig, bench_signals)

            # --- Difference Engine ---
            log_step("Running Difference Engine delta computations...")
            deltas = run_difference_engine(user_sig, bench_sig)
            log_step(f"Difference Engine completed. Status: {deltas['compatibility_status']}.")

            # --- Comparative Reasoning VLM Call (Now outputs subjective dimensions) ---
            t_vlm_start = time.time()
            if deltas["compatibility_status"] == "COMPATIBLE" or deltas["compatibility_status"] == "CROSS_FUNNEL":
                is_cf = deltas["compatibility_status"] == "CROSS_FUNNEL"
                log_step("Strategic objectives compatible. Generating comparative reasoning insights via unified VLM...")
                reasoning_data = generate_comparative_insights(
                    user_signature=user_sig,
                    benchmark_signature=bench_sig,
                    difference_result=deltas,
                    user_signals=user_signals,
                    benchmark_signals=bench_signals,
                    user_image_path=user_hero_path,
                    benchmark_image_path=bench_hero_path,
                    log_callback=log_step,
                    is_cross_funnel=is_cf
                )

                # Inject the newly extracted subjective dimensions back into the local signatures
                u_sub = reasoning_data.get("user_subjective_dimensions", {})
                b_sub = reasoning_data.get("benchmark_subjective_dimensions", {})
                if u_sub:
                    user_sig["dimensions"]["curiosity"] = u_sub.get("curiosity", 0.0)
                    user_sig["dimensions"]["emotional_resonance"] = u_sub.get("emotional_resonance", 0.0)
                if b_sub:
                    bench_sig["dimensions"]["curiosity"] = b_sub.get("curiosity", 0.0)
                    bench_sig["dimensions"]["emotional_resonance"] = b_sub.get("emotional_resonance", 0.0)
                
                # Re-run difference engine with the completed 9-dimension signatures
                log_step("Re-running Difference Engine with complete 9-dimension signatures...")
                deltas = run_difference_engine(user_sig, bench_sig)

            else:
                log_step("Strategic objectives incompatible. Skipping comparative reasoning VLM call.")
                reasoning_data = {
                    "overall_score": 50,
                    "launch_recommendation": "Not Comparable",
                    "executive_verdict": f"Comparative recommendations suspended: {deltas.get('compatibility_reason', 'Strategic misalignment.')}",
                    "top_3_actions": [],
                    "what_to_preserve": [],
                    "is_cross_funnel": True,
                    "cross_funnel_explanation": deltas.get("compatibility_reason", "Objective missing for one or both creatives."),
                    "cross_funnel_insights": ["Objectives must be defined to evaluate cross-funnel trade-offs."],
                    "overall_assessment": f"Comparative analysis suspended: {deltas.get('compatibility_reason', 'Strategic misalignment.')}",
                    "recommendations": [],
                    "benchmark_strengths": ["Incompatible objectives."],
                    "user_strengths": ["Incompatible objectives."]
                }
            t_vlm_elapsed = time.time() - t_vlm_start
            log_step("Comparative VLM reasoning call complete.")
            
            # --- Validation ---
            if deltas["compatibility_status"] == "COMPATIBLE":
                log_step("Running Comparative Validation Layer...")
                validated_reasoning = validate_comparative_recommendations(
                    reasoning_data=reasoning_data,
                    difference_result=deltas,
                    user_signature=user_sig,
                    benchmark_signature=bench_sig
                )
            else:
                validated_reasoning = reasoning_data

        else:
            # --- BOTH IMAGES (Parallel Phase 1 + Consolidated VLM Phase) ---
            t_parallel_start = time.time()
            log_step("Running local pipelines on user and benchmark creatives concurrently...")
            
            with ThreadPoolExecutor(max_workers=2) as executor:
                future_user = executor.submit(
                    run_single_asset_pipeline,
                    image_path=user_path,
                    analysis_id=comparison_id,
                    asset_label="user",
                    heatmap_dir=settings.HEATMAP_DIR,
                    log_callback=log_step
                )
                future_bench = executor.submit(
                    run_single_asset_pipeline,
                    image_path=bench_path,
                    analysis_id=comparison_id,
                    asset_label="benchmark",
                    heatmap_dir=settings.HEATMAP_DIR,
                    log_callback=log_step
                )
                
                user_signals = future_user.result()
                bench_signals = future_bench.result()

            t_parallel_elapsed = time.time() - t_parallel_start
            t_user_elapsed = t_parallel_elapsed
            t_bench_elapsed = t_parallel_elapsed
            log_step(f"Concurrent asset pipelines completed in {round(t_parallel_elapsed, 2)}s.")

            # Extract Signatures (Deterministic only, VLM is bypassed here)
            log_step("Extracting Deterministic Creative Signatures...")
            from app.services.memorability import check_torch_availability, _mem_disabled
            user_mem_source = "heuristic" if (_mem_disabled or not check_torch_availability()) else "resmem"
            bench_mem_source = "heuristic" if (_mem_disabled or not check_torch_availability()) else "resmem"
            
            user_sig = extract_creative_signature(
                image_path=user_path,
                heatmap_path=user_signals["heatmap_path"],
                ocr_data=user_signals["ocr_data"],
                saliency_stats=user_signals["saliency_stats"],
                memorability_score=user_signals["memorability_score"],
                memorability_source=user_mem_source,
                layout_metrics=user_signals["layout_metrics"],
                log_callback=log_step
            )

            bench_sig = extract_creative_signature(
                image_path=bench_path,
                heatmap_path=bench_signals["heatmap_path"],
                ocr_data=bench_signals["ocr_data"],
                saliency_stats=bench_signals["saliency_stats"],
                memorability_score=bench_signals["memorability_score"],
                memorability_source=bench_mem_source,
                layout_metrics=bench_signals["layout_metrics"],
                log_callback=log_step
            )

            # Calculate Confidence Scores
            log_step("Calculating signature confidence scores...")
            user_sig["confidence"] = calculate_signature_confidence(user_sig, user_signals)
            bench_sig["confidence"] = calculate_signature_confidence(bench_sig, bench_signals)

            # Difference Engine (Initial 7-dimension deltas for VLM context)
            log_step("Running Difference Engine initial delta computations...")
            t_vlm_start = time.time()
            deltas = run_difference_engine(user_sig, bench_sig)

            # Comparative Reasoning VLM Call (Now outputs subjective dimensions)
            if deltas["compatibility_status"] == "COMPATIBLE" or deltas["compatibility_status"] == "CROSS_FUNNEL":
                is_cf = deltas["compatibility_status"] == "CROSS_FUNNEL"
                log_step("Strategic objectives compatible. Generating comparative reasoning insights via unified VLM...")
                reasoning_data = generate_comparative_insights(
                    user_signature=user_sig,
                    benchmark_signature=bench_sig,
                    difference_result=deltas,
                    user_signals=user_signals,
                    benchmark_signals=bench_signals,
                    user_image_path=user_path,
                    benchmark_image_path=bench_path,
                    log_callback=log_step,
                    is_cross_funnel=is_cf
                )
                
                # Inject the newly extracted subjective dimensions back into the local signatures
                u_sub = reasoning_data.get("user_subjective_dimensions", {})
                b_sub = reasoning_data.get("benchmark_subjective_dimensions", {})
                if u_sub:
                    user_sig["dimensions"]["curiosity"] = u_sub.get("curiosity", 0.0)
                    user_sig["dimensions"]["emotional_resonance"] = u_sub.get("emotional_resonance", 0.0)
                if b_sub:
                    bench_sig["dimensions"]["curiosity"] = b_sub.get("curiosity", 0.0)
                    bench_sig["dimensions"]["emotional_resonance"] = b_sub.get("emotional_resonance", 0.0)
                
                # Re-run difference engine with the completed 9-dimension signatures
                log_step("Re-running Difference Engine with complete 9-dimension signatures...")
                deltas = run_difference_engine(user_sig, bench_sig)
                
            else:
                log_step("Strategic objectives incompatible. Skipping comparative reasoning VLM call.")
                reasoning_data = {
                    "overall_score": 50,
                    "launch_recommendation": "Not Comparable",
                    "executive_verdict": f"Comparative recommendations suspended: {deltas.get('compatibility_reason', 'Strategic misalignment.')}",
                    "top_3_actions": [],
                    "what_to_preserve": [],
                    "is_cross_funnel": True,
                    "cross_funnel_explanation": deltas.get("compatibility_reason", "Objective missing for one or both creatives."),
                    "cross_funnel_insights": ["Objectives must be defined to evaluate cross-funnel trade-offs."],
                    "overall_assessment": f"Comparative analysis suspended: {deltas.get('compatibility_reason', 'Strategic misalignment.')}",
                    "recommendations": [],
                    "benchmark_strengths": ["Incompatible objectives."],
                    "user_strengths": ["Incompatible objectives."]
                }
            
            t_vlm_elapsed = time.time() - t_vlm_start
            log_step("Comparative VLM reasoning call complete.")

            # Comparative Validation
            if deltas["compatibility_status"] == "COMPATIBLE":
                log_step("Running Comparative Validation Layer...")
                validated_reasoning = validate_comparative_recommendations(
                    reasoning_data=reasoning_data,
                    difference_result=deltas,
                    user_signature=user_sig,
                    benchmark_signature=bench_sig
                )
            else:
                validated_reasoning = reasoning_data

        # Step 6: Save results
        comparison.user_heatmap_url = user_signals["heatmap_url"]
        comparison.user_density_map_url = user_signals["density_map_url"]
        comparison.benchmark_heatmap_url = bench_signals["heatmap_url"]
        comparison.benchmark_density_map_url = bench_signals["density_map_url"]

        comparison.user_signature = user_sig
        comparison.benchmark_signature = bench_sig

        comparison.compatibility_status = deltas["compatibility_status"]
        comparison.compatibility_reason = deltas["compatibility_reason"]
        comparison.dimension_deltas = deltas["dimensions"]
        comparison.detected_gaps = deltas["detected_gaps"]
        
        # Hidden Developer Audit Mode
        if os.environ.get("NEUROBRAIN_DEV_AUDIT") == "1" and deltas["compatibility_status"] == "COMPATIBLE":
            try:
                log_step("[Audit] Running developer audit mode (Gemini direct comparison)...")
                audit_prompt = f"""You are a Senior Marketing Strategist performing a sanity audit.
Compare these two creative assets directly:
- User/Candidate asset: {user_path}
- Control/Benchmark asset: {bench_path}

Provide your evaluation of which creative is more effective, and estimate:
1. The overall effectiveness score (0 to 100) of the User/Candidate creative.
2. The launch recommendation (exactly one of: 'Launch Immediately', 'Launch with Minor Improvements', 'Revise Before Launch', 'Major Redesign Recommended').
3. A brief strategic verdict explaining your choice.

Respond ONLY with valid JSON matching this schema:
{{
  "overall_score": 75,
  "launch_recommendation": "Launch with Minor Improvements",
  "verdict": "Your strategic assessment..."
}}"""
                audit_images = []
                if os.path.exists(user_path):
                    audit_images.append(user_path)
                if os.path.exists(bench_path):
                    audit_images.append(bench_path)
                    
                from app.services.vlm_provider import call_vlm
                raw_audit = call_vlm(
                    audit_prompt,
                    image_paths=audit_images,
                    model_name="gemini-2.5-flash-lite",
                    log_callback=log_step,
                    temperature=0.1
                )
                
                if isinstance(raw_audit, dict) and "error" not in raw_audit:
                    gemini_score = raw_audit.get("overall_score", 70)
                    gemini_rec = raw_audit.get("launch_recommendation", "Launch with Minor Improvements")
                    nb_score = validated_reasoning.get("overall_score", 70)
                    
                    score_diff = abs(nb_score - gemini_score)
                    agreement = 1.0 - (score_diff / 100.0)
                    
                    audit_entry = {
                        "neurobrain_verdict": {
                            "overall_score": nb_score,
                            "launch_recommendation": validated_reasoning.get("launch_recommendation")
                        },
                        "gemini_only_verdict": {
                            "overall_score": gemini_score,
                            "launch_recommendation": gemini_rec,
                            "verdict": raw_audit.get("verdict", "")
                        },
                        "agreement_score": round(agreement, 3)
                    }
                    
                    if score_diff > 15:
                        audit_entry["warning"] = "Human Alignment Warning"
                        log_step(f"[Audit] WARNING: Human Alignment Warning! Score divergence is {score_diff} points (NeuroBrain: {nb_score}, Gemini: {gemini_score}).")
                    else:
                        log_step(f"[Audit] Sanity check passed. Score divergence is {score_diff} points.")
                        
                    validated_reasoning["developer_audit"] = audit_entry
            except Exception as audit_err:
                log_step(f"[Audit] Failed to execute developer audit mode: {audit_err}")

        comparison.comparative_reasoning = validated_reasoning
        comparison.user_pipeline_signals = {
            "ocr": user_signals["ocr_data"],
            "layout_metrics": user_signals["layout_metrics"],
            "memorability": user_signals["memorability_score"],
            "saliency_stats": user_signals["saliency_stats"]
        }
        comparison.benchmark_pipeline_signals = {
            "ocr": bench_signals["ocr_data"],
            "layout_metrics": bench_signals["layout_metrics"],
            "memorability": bench_signals["memorability_score"],
            "saliency_stats": bench_signals["saliency_stats"]
        }

        comparison.status = "SUCCESS"
        comparison.timing_breakdown = {
            "user_pipeline": round(t_user_elapsed, 2),
            "benchmark_pipeline": round(t_bench_elapsed, 2),
            "comparative_vlm": round(t_vlm_elapsed, 2),
            "total": round(time.time() - t_start, 2)
        }
        comparison.neurobrain_version = NEUROBRAIN_VERSION
        
        log_step("Pairwise comparison completed successfully!")
        db.commit()
        
        _flush_log_batch()
        return True

    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        
        error_msg = f"Comparison pipeline failed: {str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        
        try:
            _flush_log_batch()
        except Exception:
            pass
            
        fail_db = SessionLocal()
        try:
            comp_failed = fail_db.query(ComparisonAnalysis).filter(ComparisonAnalysis.id == comparison_id).first()
            if comp_failed:
                comp_failed.status = "FAILURE"
                comp_failed.error_message = str(e)
                comp_failed.progress = {
                    "logs": logs + [f"[ERROR] {str(e)}"],
                    "neurobrain": {"status": "FAILURE", "step": "Comparison Failed"}
                }
                fail_db.commit()
        except Exception as db_err:
            fail_db.rollback()
            print(f"Failed to write failure status to DB: {db_err}")
        finally:
            fail_db.close()
            
        return False
    finally:
        try:
            db.close()
        except Exception:
            pass
        try:
            log_db.close()
        except Exception:
            pass

