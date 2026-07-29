import os
import cv2
import math

def extract_video_frames(
    video_path: str,
    output_dir: str,
    fps: float = 1.0,       # Extract 1 frame per second
    max_frames: int = 30,   # Cap at 30 frames for cost control
    log_callback=None
) -> list[dict]:
    if log_callback:
        log_callback(f"Extracting frames from {video_path}...")
    
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Could not open video file: {video_path}")
        
    video_fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = total_frames / video_fps if video_fps > 0 else 0
    
    if log_callback:
        log_callback(f"Video specs: FPS={video_fps}, Total Frames={total_frames}, Duration={duration:.2f}s")
        
    os.makedirs(output_dir, exist_ok=True)
    
    # Calculate step interval in frames
    frame_interval = max(1, int(round(video_fps / fps)))
    
    extracted_frames = []
    
    # First, let's identify frame indices to extract
    frame_indices = []
    curr_frame = 0
    while curr_frame < total_frames:
        frame_indices.append(curr_frame)
        curr_frame += frame_interval
        
    # If the list is larger than max_frames, downsample evenly
    if len(frame_indices) > max_frames:
        indices_selected = []
        for i in range(max_frames):
            idx = int(round(i * (len(frame_indices) - 1) / (max_frames - 1)))
            indices_selected.append(frame_indices[idx])
        frame_indices = indices_selected
        
    # Read and save those frames
    for idx in frame_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if not ret:
            continue
            
        timestamp_sec = idx / video_fps if video_fps > 0 else 0
        frame_name = f"frame_{idx:04d}.png"
        frame_path = os.path.join(output_dir, frame_name)
        
        cv2.imwrite(frame_path, frame)
        extracted_frames.append({
            "frame_index": idx,
            "timestamp_sec": round(timestamp_sec, 2),
            "frame_path": frame_path
        })
        
    cap.release()
    
    if log_callback:
        log_callback(f"Successfully extracted {len(extracted_frames)} frames.")
        
    return extracted_frames

def classify_video_segments(
    frames: list[dict],
    total_duration: float
) -> dict:
    """
    Heuristic temporal segmentation:
    - Hook: first 3 seconds
    - Body: 3s to (duration - 3s)
    - CTA: last 3 seconds
    """
    hook_indices = []
    body_indices = []
    cta_indices = []
    
    for i, frame in enumerate(frames):
        t = frame["timestamp_sec"]
        if t <= 3.0:
            hook_indices.append(i)
        elif t >= max(3.0, total_duration - 3.0):
            cta_indices.append(i)
        else:
            body_indices.append(i)
            
    # Handle edge case: very short video where body might be empty or all falls in hook/cta
    if not body_indices and len(frames) > 2:
        n = len(frames)
        hook_indices = list(range(0, n // 3))
        body_indices = list(range(n // 3, 2 * (n // 3)))
        cta_indices = list(range(2 * (n // 3), n))
        
    return {
        "hook": hook_indices,
        "body": body_indices,
        "cta": cta_indices,
        "total_duration": total_duration,
        "total_frames": len(frames)
    }

def select_keyframes(
    frames: list[dict],
    segments: dict,
    per_segment: int = 3
) -> list[dict]:
    """
    Selects representative keyframes per segment for analysis:
    - Hook: first frame + middle frame
    - Body: 3 evenly spaced frames
    - CTA: last frame + middle frame
    
    Returns subset of frames list (max per_segment * 3 = 9 frames)
    """
    selected_indices = set()
    
    # 1. Hook segment
    hook_idx = segments.get("hook", [])
    if hook_idx:
        selected_indices.add(hook_idx[0])
        if len(hook_idx) > 1:
            selected_indices.add(hook_idx[len(hook_idx) // 2])
        if len(hook_idx) > 2:
            selected_indices.add(hook_idx[-1])
            
    # 2. Body segment
    body_idx = segments.get("body", [])
    if body_idx:
        n = len(body_idx)
        if n <= per_segment:
            selected_indices.update(body_idx)
        else:
            for i in range(per_segment):
                idx = int(round(i * (n - 1) / (per_segment - 1)))
                selected_indices.add(body_idx[idx])
                
    # 3. CTA segment
    cta_idx = segments.get("cta", [])
    if cta_idx:
        if len(cta_idx) > 1:
            selected_indices.add(cta_idx[len(cta_idx) // 2])
        selected_indices.add(cta_idx[-1])
        if len(cta_idx) > 2:
            selected_indices.add(cta_idx[0])
            
    # Convert back to sorted list of frame objects
    sorted_selected = [frames[i] for i in sorted(list(selected_indices))]
    return sorted_selected

def aggregate_frame_signatures(
    frame_signatures: list[dict],  # List of CreativeSignature dicts
    segments: dict                  # From classify_video_segments
) -> dict:
    if not frame_signatures:
        return {}
        
    # Build a list of weights for each frame
    weights = []
    for i in range(len(frame_signatures)):
        if i in segments.get("hook", []):
            w = 0.4 / max(1, len(segments["hook"]))
        elif i in segments.get("body", []):
            w = 0.3 / max(1, len(segments["body"]))
        elif i in segments.get("cta", []):
            w = 0.3 / max(1, len(segments["cta"]))
        else:
            w = 0.1
        weights.append(w)
        
    # Normalize weights so they sum to 1.0
    sum_w = sum(weights)
    if sum_w > 0:
        weights = [w / sum_w for w in weights]
    else:
        weights = [1.0 / len(frame_signatures)] * len(frame_signatures)
        
    dimensions = ["curiosity", "brand_salience", "value_clarity", "attention_stability",
                  "memory_reinforcement", "visual_complexity", "cognitive_load",
                  "cta_strength", "emotional_resonance"]
                  
    agg_dimensions = {}
    agg_evidence = {}
    
    for dim in dimensions:
        weighted_sum = 0.0
        evidence_parts = []
        for i, sig in enumerate(frame_signatures):
            val = sig.get("dimensions", {}).get(dim, 0.5)
            weighted_sum += val * weights[i]
            
            ev = sig.get("evidence", {}).get(dim, "")
            if ev:
                evidence_parts.append(f"[Frame {i}]: {ev}")
                
        agg_dimensions[dim] = round(weighted_sum, 2)
        agg_evidence[dim] = " | ".join(evidence_parts[:3])
        
    hook_frames = segments.get("hook", [])
    primary_idx = hook_frames[0] if hook_frames else 0
    primary_meta = frame_signatures[primary_idx].get("metadata", {})
    
    all_cta_texts = []
    has_logo_any = False
    for sig in frame_signatures:
        meta = sig.get("metadata", {})
        cta_text = meta.get("detected_cta_text", "none")
        if cta_text and cta_text.lower() != "none" and cta_text not in all_cta_texts:
            all_cta_texts.append(cta_text)
        if meta.get("has_logo", False):
            has_logo_any = True
            
    detected_cta = ", ".join(all_cta_texts) if all_cta_texts else "none"
    
    agg_metadata = {
        "campaign_objective": primary_meta.get("campaign_objective", ""),
        "detected_cta_text": detected_cta,
        "has_logo": has_logo_any
    }
    
    return {
        "dimensions": agg_dimensions,
        "evidence": agg_evidence,
        "metadata": agg_metadata
    }
