from typing import Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models import Analysis

def get_campaign_benchmarks(campaign_type: str, db: Session) -> Dict[str, float]:
    """
    Queries all past analyses with the same campaign_objective and returns
    average scores for: attention, cta, hierarchy, clutter, contrast, memorability.
    Returns empty dict if fewer than 5 analyses exist for this type.
    """
    if not campaign_type:
        return {}
        
    # Count analyses of this type
    count = db.query(Analysis).filter(
        (Analysis.campaign_objective == campaign_type) & 
        (Analysis.status == "SUCCESS")
    ).count()
    
    if count < 5:
        return {}
        
    # Average numeric metrics.
    averages = db.query(
        func.avg(Analysis.attention_score).label("attention"),
        func.avg(Analysis.cta_score).label("cta"),
        func.avg(Analysis.hierarchy_score).label("hierarchy"),
        func.avg(Analysis.clutter_score).label("clutter"),
        func.avg(Analysis.memorability_score).label("memorability")
    ).filter(
        (Analysis.campaign_objective == campaign_type) & 
        (Analysis.status == "SUCCESS")
    ).first()
    
    # We also need contrast. Let's query and average it in Python to avoid SQL JSON extraction dialects.
    contrast_avg = 50.0
    all_metrics = db.query(Analysis.layout_metrics).filter(
        (Analysis.campaign_objective == campaign_type) & 
        (Analysis.status == "SUCCESS")
    ).all()
    
    contrast_scores = []
    for (lm,) in all_metrics:
        if isinstance(lm, dict) and "contrast_score" in lm:
            try:
                contrast_scores.append(float(lm["contrast_score"]))
            except:
                pass
                
    if contrast_scores:
        contrast_avg = sum(contrast_scores) / len(contrast_scores)
        
    return {
        "attention": float(averages.attention) if averages.attention is not None else 50.0,
        "cta": float(averages.cta) if averages.cta is not None else 50.0,
        "hierarchy": float(averages.hierarchy) if averages.hierarchy is not None else 50.0,
        "clutter": float(averages.clutter) if averages.clutter is not None else 50.0,
        "contrast": contrast_avg,
        "memorability": float(averages.memorability) if averages.memorability is not None else 0.5
    }

def format_benchmark_comparison(current_metrics: dict, benchmarks: dict) -> List[dict]:
    """
    Returns a list of {metric, current, benchmark, delta, verdict} dicts.
    verdict is one of: "above_average", "below_average", "average"
    """
    if not benchmarks:
        return []
        
    comparison = []
    
    metric_keys = {
        "attention": ("attention_score", "Attention Score", True), # True means higher is better
        "cta": ("cta_score", "CTA Score", True),
        "hierarchy": ("hierarchy_score", "Hierarchy Score", True),
        "clutter": ("clutter_score", "Clutter Score", False), # False means lower is better
        "contrast": ("contrast_score", "Contrast Score", True),
        "memorability": ("memorability_score", "Memorability Score", True)
    }
    
    for benchmark_key, (current_key, display_name, higher_is_better) in metric_keys.items():
        if benchmark_key not in benchmarks:
            continue
            
        b_val = benchmarks[benchmark_key]
        c_val = current_metrics.get(current_key)
        
        if c_val is None:
            c_val = current_metrics.get("layout_metrics", {}).get(current_key)
            if c_val is None:
                # Special cases for mapping:
                if current_key == "attention_score":
                    c_val = current_metrics.get("attention")
                elif current_key == "cta_score":
                    c_val = current_metrics.get("cta")
                elif current_key == "hierarchy_score":
                    c_val = current_metrics.get("hierarchy")
                elif current_key == "clutter_score":
                    c_val = current_metrics.get("clutter")
                elif current_key == "memorability_score":
                    c_val = current_metrics.get("memorability")
                elif current_key == "contrast_score":
                    c_val = current_metrics.get("contrast")
                    
                if c_val is None:
                    continue
                
        try:
            c_val = float(c_val)
            b_val = float(b_val)
        except:
            continue
            
        delta = c_val - b_val
        threshold = 0.05 if benchmark_key == "memorability" else 5.0
        
        is_good = delta > threshold if higher_is_better else delta < -threshold
        is_bad = delta < -threshold if higher_is_better else delta > threshold
        
        if is_good:
            verdict = "above_average"
        elif is_bad:
            verdict = "below_average"
        else:
            verdict = "average"
            
        sign = "+" if delta > 0 else ""
        comparison.append({
            "metric": benchmark_key,
            "display_name": display_name,
            "current": round(c_val, 2),
            "benchmark": round(b_val, 2),
            "delta": f"{sign}{round(delta, 2)}",
            "verdict": verdict
        })
        
    return comparison
