# Deterministic Difference Engine for NeuroBrain Pairwise Comparison

DIMENSION_NAMES = [
    "curiosity", "brand_salience", "value_clarity", "attention_stability",
    "memory_reinforcement", "visual_complexity", "cognitive_load",
    "cta_strength", "emotional_resonance"
]

HIGHER_IS_BETTER = {
    "curiosity", "brand_salience", "value_clarity", "attention_stability",
    "memory_reinforcement", "cta_strength", "emotional_resonance"
}

LOWER_IS_BETTER = {
    "cognitive_load"
}

CONTEXTUAL = {
    "visual_complexity"
}

SIGNIFICANCE_THRESHOLD = 0.15

def safe_float(val, default=0.0) -> float:
    if val is None:
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default

def classify_objective(obj_str: str) -> str:
    """
    Classifies a campaign objective string into one of:
    - awareness
    - consideration
    - conversion
    - promotional
    Returns 'unknown' if it cannot be classified.
    """
    if not obj_str:
        return "unknown"
    obj_norm = obj_str.strip().lower()
    
    # Define keywords/phrases mapping to each group
    groups = {
        "promotional": ["promo", "promotion", "discount", "coupon", "sale", "limited time", "offer", "deal", "price reduction", "percent off", "% off", "clearance", "offering", "pricing"],
        "conversion": ["conversion", "lead gen", "lead-gen", "lead generation", "sales", "direct response", "direct-response", "sign up", "signup", "sign-up", "register", "registration", "purchase", "subscribe", "subscription", "apply now", "buy now", "cta"],
        "consideration": ["consideration", "product evaluation", "evaluation", "education", "comparative", "feature education", "app download", "install", "learn more", "explore", "traffic", "click"],
        "awareness": ["awareness", "branding", "brand awareness", "brand-awareness", "exposure", "reach", "engagement", "emotional awareness", "provocative awareness", "view", "impression"]
    }
    
    for group_name, keywords in groups.items():
        for kw in keywords:
            if kw in obj_norm:
                return group_name
                
    return "unknown"

def check_comparability(user_obj: str, bench_obj: str) -> tuple[str, str]:
    """
    Checks if campaign objectives are compatible.
    Returns (compatibility_status, reason).
    Always returns compatibility_status as "COMPATIBLE" or "INCOMPATIBLE"
    but does NOT raise exceptions or block execution.
    """
    if not user_obj or not bench_obj:
        return "INCOMPATIBLE", "Objective missing for one or both creatives; suspending comparison."

    user_g = classify_objective(user_obj)
    bench_g = classify_objective(bench_obj)

    if user_g == "unknown" or bench_g == "unknown":
        return "INCOMPATIBLE", f"Strategic alignment cannot be verified: unclassified campaign objectives (User: '{user_obj}', Benchmark: '{bench_obj}')."

    if user_g == bench_g:
        return "COMPATIBLE", f"Both campaigns share a '{user_g}' strategy objective."
    else:
        return "CROSS_FUNNEL", f"Cross-funnel comparison: User campaign objective is '{user_obj}' ({user_g}) while Benchmark objective is '{bench_obj}' ({bench_g})."

def compute_deltas(user_sig: dict, benchmark_sig: dict) -> dict:
    """
    Computes relative mathematical deltas for all 9 dimensions.
    """
    user_sig = user_sig or {}
    benchmark_sig = benchmark_sig or {}
    user_dims = user_sig.get("dimensions") or {}
    bench_dims = benchmark_sig.get("dimensions") or {}

    dimensions_output = {}
    detected_gaps = []

    for dim in DIMENSION_NAMES:
        user_val = safe_float(user_dims.get(dim), 0.0)
        bench_val = safe_float(bench_dims.get(dim), 0.0)
        
        # Apply brand familiarity bias normalization for brand_salience
        if dim == "brand_salience":
            user_meta = user_sig.get("metadata") or {}
            bench_meta = benchmark_sig.get("metadata") or {}
            user_fam = safe_float(user_meta.get("brand_familiarity"), 0.0)
            bench_fam = safe_float(bench_meta.get("brand_familiarity"), 0.0)
            fam_gap = max(0.0, bench_fam - user_fam)
            # Subtract 25% of the familiarity gap from the benchmark's score to isolate layout execution salience
            bench_val = max(0.0, bench_val - 0.25 * fam_gap)
            
        delta = round(user_val - bench_val, 3)
        abs_delta = abs(delta)

        # 1. Verdict
        if dim in HIGHER_IS_BETTER:
            if delta < -SIGNIFICANCE_THRESHOLD:
                verdict = "lags"
            elif delta > SIGNIFICANCE_THRESHOLD:
                verdict = "surpasses"
            else:
                verdict = "aligned"
        elif dim in LOWER_IS_BETTER:
            if delta > SIGNIFICANCE_THRESHOLD:
                verdict = "excessive"
            elif delta < -SIGNIFICANCE_THRESHOLD:
                verdict = "surpasses"
            else:
                verdict = "aligned"
        else:  # Contextual
            if abs_delta > SIGNIFICANCE_THRESHOLD:
                verdict = "diverges"
            else:
                verdict = "aligned"

        # 2. Severity
        if abs_delta >= 0.30:
            severity = "high"
        elif abs_delta >= 0.15:
            severity = "medium"
        else:
            severity = "low"

        dimensions_output[dim] = {
            "user": user_val,
            "benchmark": bench_val,
            "delta": delta,
            "verdict": verdict,
            "severity": severity
        }

        # 3. Gap Detection (Significant negative gaps for the user)
        is_gap = False
        direction = "user_underperforms"
        
        if dim in HIGHER_IS_BETTER and verdict == "lags":
            is_gap = True
            direction = "user_underperforms"
        elif dim in LOWER_IS_BETTER and verdict == "excessive":
            is_gap = True
            direction = "user_underperforms"  # User underperforms by having too much load
        elif dim in CONTEXTUAL and verdict == "diverges" and delta > 0.0:
            # For complexity, if user has way more complexity, it might be a gap
            is_gap = True
            direction = "user_underperforms"

        if is_gap:
            detected_gaps.append({
                "dimension": dim,
                "severity": severity,
                "direction": direction,
                "delta": delta
            })

    return {
        "dimensions": dimensions_output,
        "detected_gaps": detected_gaps
    }

def run_difference_engine(user_sig: dict, benchmark_sig: dict) -> dict:
    """
    Full difference engine orchestration.
    """
    user_sig = user_sig or {}
    benchmark_sig = benchmark_sig or {}
    user_meta = user_sig.get("metadata") or {}
    bench_meta = benchmark_sig.get("metadata") or {}
    
    user_obj = user_meta.get("campaign_objective", "")
    bench_obj = bench_meta.get("campaign_objective", "")
    
    user_class = user_meta.get("campaign_class", "unknown")
    bench_class = bench_meta.get("campaign_class", "unknown")
    
    # Use structured campaign_class first, fall back to parsing raw objective
    user_arg = user_class if user_class != "unknown" else user_obj
    bench_arg = bench_class if bench_class != "unknown" else bench_obj

    comp_status, comp_reason = check_comparability(user_arg, bench_arg)
    deltas = compute_deltas(user_sig, benchmark_sig)

    # Calculate gap summary stats
    gaps = deltas["detected_gaps"]
    high_count = sum(1 for g in gaps if g["severity"] == "high")
    med_count = sum(1 for g in gaps if g["severity"] == "medium")
    
    gap_summary = {
        "total_gaps": len(gaps),
        "high_severity": high_count,
        "medium_severity": med_count,
        "user_lags_count": sum(1 for d in deltas["dimensions"].values() if d["verdict"] == "lags"),
        "user_excessive_count": sum(1 for d in deltas["dimensions"].values() if d["verdict"] == "excessive")
    }

    return {
        "compatibility_status": comp_status,
        "compatibility_reason": comp_reason,
        "dimensions": deltas["dimensions"],
        "detected_gaps": gaps,
        "gap_summary": gap_summary
    }
