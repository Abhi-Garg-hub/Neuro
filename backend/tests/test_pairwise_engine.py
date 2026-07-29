import pytest
from app.services.difference_engine import check_comparability, classify_objective, compute_deltas, run_difference_engine

def test_classify_objective():
    # Test conversion keywords
    assert classify_objective("Lead Generation") == "conversion"
    assert classify_objective("direct response campaign") == "conversion"
    assert classify_objective("Sign-up landing page") == "conversion"

    # Test promotional keywords
    assert classify_objective("limited time promotion") == "promotional"
    assert classify_objective("20% discount coupon") == "promotional"
    assert classify_objective("special price deal") == "promotional"

    # Test consideration keywords
    assert classify_objective("product evaluation guide") == "consideration"
    assert classify_objective("feature education details") == "consideration"

    # Test awareness keywords
    assert classify_objective("branding reach ad") == "awareness"
    assert classify_objective("provocative awareness campaign") == "awareness"

    # Test unknown objective
    assert classify_objective("do some generic marketing work") == "unknown"
    assert classify_objective(None) == "unknown"

def test_safety_check_comparability():
    # Misaligned conversion vs awareness
    status, reason = check_comparability("local restaurant conversion ad", "mcdonald's awareness campaign")
    assert status == "CROSS_FUNNEL"
    assert "Cross-funnel" in reason

    # Unknown/missing objective defaults to INCOMPATIBLE
    status, reason = check_comparability("something arbitrary", "conversion")
    assert status == "INCOMPATIBLE"
    assert "unclassified" in reason

    status, reason = check_comparability(None, "Direct Response")
    assert status == "INCOMPATIBLE"
    assert "Objective missing" in reason

    # Compatible same strategic classes
    status, reason = check_comparability("Limited time offer coupon", "Special Promo Code")
    assert status == "COMPATIBLE"
    assert "promotional" in reason

def test_brand_familiarity_bias_normalization():
    # Setup signatures with famous benchmark and generic user
    user_sig = {
        "dimensions": {
            "curiosity": 0.5,
            "brand_salience": 0.6,
            "value_clarity": 0.5,
            "attention_stability": 0.5,
            "memory_reinforcement": 0.5,
            "visual_complexity": 0.5,
            "cognitive_load": 0.5,
            "cta_strength": 0.5,
            "emotional_resonance": 0.5
        },
        "metadata": {
            "campaign_objective": "conversion",
            "campaign_class": "conversion",
            "brand_familiarity": 0.1,  # generic local brand
            "detected_cta_text": "buy now",
            "has_logo": True
        }
    }

    benchmark_sig = {
        "dimensions": {
            "curiosity": 0.5,
            "brand_salience": 0.8,      # Benchmark has higher raw salience
            "value_clarity": 0.5,
            "attention_stability": 0.5,
            "memory_reinforcement": 0.5,
            "visual_complexity": 0.5,
            "cognitive_load": 0.5,
            "cta_strength": 0.5,
            "emotional_resonance": 0.5
        },
        "metadata": {
            "campaign_objective": "conversion",
            "campaign_class": "conversion",
            "brand_familiarity": 0.9,  # famous global brand (e.g., McDonald's)
            "detected_cta_text": "order now",
            "has_logo": True
        }
    }

    # Run difference engine computations
    result = compute_deltas(user_sig, benchmark_sig)
    dims = result["dimensions"]

    # Raw gap is 0.6 - 0.8 = -0.2 (which lags by > 0.15 significance threshold).
    # But after brand familiarity bias correction:
    # familiarity gap = 0.9 - 0.1 = 0.8
    # adjusted benchmark brand salience = 0.8 - (0.25 * 0.8) = 0.6
    # adjusted delta = 0.6 - 0.6 = 0.0 (aligned, no lag!)
    
    assert dims["brand_salience"]["delta"] == 0.0
    assert dims["brand_salience"]["verdict"] == "aligned"
    assert dims["brand_salience"]["severity"] == "low"
    
    # Ensure brand_salience is NOT classified as a lag gap
    gaps = result["detected_gaps"]
    gap_dims = {g["dimension"] for g in gaps}
    assert "brand_salience" not in gap_dims

def test_run_difference_engine_integration():
    user_sig = {
        "dimensions": {"curiosity": 0.4, "cognitive_load": 0.5},
        "metadata": {"campaign_objective": "Direct Response ad", "campaign_class": "conversion", "brand_familiarity": 0.1}
    }
    benchmark_sig = {
        "dimensions": {"curiosity": 0.4, "cognitive_load": 0.5},
        "metadata": {"campaign_objective": "Limited time offer", "campaign_class": "promotional", "brand_familiarity": 0.2}
    }
    
    # Comparing conversion vs promotional returns CROSS_FUNNEL due to class misalignment
    res = run_difference_engine(user_sig, benchmark_sig)
    assert res["compatibility_status"] == "CROSS_FUNNEL"
    assert "Cross-funnel" in res["compatibility_reason"]

def test_calculate_signature_confidence_formula():
    from app.tasks.worker import calculate_signature_confidence
    sig = {
        "dimensions": {
            "curiosity": 0.5,
            "brand_salience": 0.6,
            "value_clarity": 0.5,
            "attention_stability": 0.5,
            "memory_reinforcement": 0.5,
            "visual_complexity": 0.5,
            "cognitive_load": 0.5,
            "cta_strength": 0.5,
            "emotional_resonance": 0.5
        },
        "metadata": {
            "has_logo": True,
            "memorability_source": "resmem"
        }
    }
    pipeline_signals = {
        "ocr_data": {"elements": [{"text": "Hello", "confidence": 0.9}]},
        "saliency_stats": {"dispersion": "concentrated"},
        "layout_metrics": {
            "cta_score": 60,
            "clutter_score": 30,
            "cognitive_demand": 40,
            "wcag_contrast_details": [{"text": "Hello", "contrast_ratio": 7.0}]
        },
        "memorability_score": 0.6
    }
    confidence = calculate_signature_confidence(sig, pipeline_signals)
    assert isinstance(confidence, dict)
    for dim in sig["dimensions"].keys():
        assert dim in confidence
        if dim in ["curiosity", "emotional_resonance"]:
            assert confidence[dim] == "AI Opinion"
        else:
            assert confidence[dim] in ["Measured", "Estimated", "AI Opinion", "Unknown"]

def test_memorability_heuristic_damping():
    from app.services.signature import extract_creative_signature
    import unittest.mock as mock

    # Test with heuristic source (score 0.8)
    # 0.8 is 0.3 away from 0.5. 50% damping moves it to 0.6.
    sig = extract_creative_signature(
        image_path="dummy.jpg",
        heatmap_path="dummy_heat.jpg",
        ocr_data={"full_text": "buy now", "elements": []},
        saliency_stats={"hotspots": [], "quadrants": {}, "dispersion": "unknown"},
        memorability_score=0.8,
        layout_metrics={"cta_score": 50},
        memorability_source="heuristic"
    )

    assert sig["dimensions"]["memory_reinforcement"] == 0.65
    assert sig["metadata"]["memorability_source"] == "heuristic"
