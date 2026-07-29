import pytest
from app.services.difference_engine import check_comparability, compute_deltas, run_difference_engine

def test_check_comparability():
    # Matching objectives
    status, reason = check_comparability("Lead Generation", "Direct Response")
    assert status == "COMPATIBLE"
    assert "conversion" in reason

    status, reason = check_comparability("Emotional Awareness", "Brand Awareness")
    assert status == "COMPATIBLE"
    assert "awareness" in reason

    # Misaligned objectives
    status, reason = check_comparability("Direct Response", "Brand Awareness")
    assert status == "CROSS_FUNNEL"
    assert "Cross-funnel" in reason

    # Missing objectives
    status, reason = check_comparability(None, "Direct Response")
    assert status == "INCOMPATIBLE"
    assert "Objective missing" in reason

def test_compute_deltas():
    user_sig = {
        "dimensions": {
            "curiosity": 0.4,
            "brand_salience": 0.8,
            "value_clarity": 0.5,
            "attention_stability": 0.7,
            "memory_reinforcement": 0.6,
            "visual_complexity": 0.5,
            "cognitive_load": 0.7,
            "cta_strength": 0.3,
            "emotional_resonance": 0.4
        },
        "metadata": {
            "campaign_objective": "conversion"
        }
    }

    benchmark_sig = {
        "dimensions": {
            "curiosity": 0.8,              # user lags by 0.4 (high severity)
            "brand_salience": 0.5,         # user surpasses by 0.3 (high)
            "value_clarity": 0.5,          # user aligned (delta 0.0)
            "attention_stability": 0.75,   # user aligned (delta -0.05)
            "memory_reinforcement": 0.6,   # user aligned
            "visual_complexity": 0.5,      # user aligned
            "cognitive_load": 0.4,         # user excessive by 0.3 (high)
            "cta_strength": 0.5,           # user lags by 0.2 (medium)
            "emotional_resonance": 0.4     # user aligned
        },
        "metadata": {
            "campaign_objective": "conversion"
        }
    }

    result = compute_deltas(user_sig, benchmark_sig)
    dims = result["dimensions"]

    # Verify curiosity lags
    assert dims["curiosity"]["delta"] == -0.4
    assert dims["curiosity"]["verdict"] == "lags"
    assert dims["curiosity"]["severity"] == "high"

    # Verify brand salience surpasses
    assert dims["brand_salience"]["delta"] == 0.3
    assert dims["brand_salience"]["verdict"] == "surpasses"
    assert dims["brand_salience"]["severity"] == "high"

    # Verify cognitive load is excessive
    assert dims["cognitive_load"]["delta"] == 0.3
    assert dims["cognitive_load"]["verdict"] == "excessive"
    assert dims["cognitive_load"]["severity"] == "high"

    # Verify CTA strength lags
    assert dims["cta_strength"]["delta"] == -0.2
    assert dims["cta_strength"]["verdict"] == "lags"
    assert dims["cta_strength"]["severity"] == "medium"

    # Verify detected gaps
    gaps = result["detected_gaps"]
    gaps_by_dim = {g["dimension"]: g for g in gaps}

    assert "curiosity" in gaps_by_dim
    assert gaps_by_dim["curiosity"]["severity"] == "high"
    assert gaps_by_dim["curiosity"]["delta"] == -0.4

    assert "cognitive_load" in gaps_by_dim
    assert gaps_by_dim["cognitive_load"]["severity"] == "high"
    assert gaps_by_dim["cognitive_load"]["delta"] == 0.3

    assert "cta_strength" in gaps_by_dim
    assert gaps_by_dim["cta_strength"]["severity"] == "medium"

    # Surpassing benchmark should NOT be a gap for the user
    assert "brand_salience" not in gaps_by_dim

def test_run_difference_engine():
    user_sig = {
        "dimensions": {"curiosity": 0.4, "cognitive_load": 0.8},
        "metadata": {"campaign_objective": "conversion"}
    }
    benchmark_sig = {
        "dimensions": {"curiosity": 0.8, "cognitive_load": 0.4},
        "metadata": {"campaign_objective": "conversion"}
    }
    res = run_difference_engine(user_sig, benchmark_sig)
    assert res["compatibility_status"] == "COMPATIBLE"
    assert res["gap_summary"]["total_gaps"] == 2
    assert res["gap_summary"]["high_severity"] == 2

def test_difference_engine_null_handling():
    # User sig dimensions have None/null values, metadata missing or None
    user_sig = {
        "dimensions": {
            "curiosity": None,
            "brand_salience": None
        },
        "metadata": None
    }
    # Benchmark sig dimensions missing, metadata has None
    benchmark_sig = {
        "dimensions": {},
        "metadata": {
            "campaign_objective": None,
            "brand_familiarity": None
        }
    }
    
    # This should run without throwing any TypeError or ValueError
    res = run_difference_engine(user_sig, benchmark_sig)
    assert res["compatibility_status"] == "INCOMPATIBLE"  # Objectives are missing/None
    assert len(res["dimensions"]) == 9
    for dim, info in res["dimensions"].items():
        assert info["user"] == 0.0
        assert info["benchmark"] == 0.0
        assert info["delta"] == 0.0
        assert info["verdict"] == "aligned"
        assert info["severity"] == "low"
