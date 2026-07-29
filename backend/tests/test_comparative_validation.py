import pytest
from app.services.validation import validate_comparative_recommendations

def test_validate_comparative_recommendations_rules():
    # Setup difference result (compatibility_status: COMPATIBLE)
    diff_result = {
        "compatibility_status": "COMPATIBLE",
        "dimensions": {
            "curiosity": {"delta": -0.3, "verdict": "lags"},
            "brand_salience": {"delta": 0.2, "verdict": "surpasses"},
            "value_clarity": {"delta": -0.1, "verdict": "aligned"},
            "cognitive_load": {"delta": 0.3, "verdict": "excessive"},
            "visual_complexity": {"delta": 0.05, "verdict": "aligned"}
        }
    }

    user_signature = {
        "dimensions": {
            "visual_complexity": 0.5
        }
    }
    benchmark_signature = {
        "dimensions": {
            "visual_complexity": 0.45
        }
    }

    # Raw recommendations from VLM
    reasoning_data = {
        "recommendations": [
            # Valid (curiosity lags, delta -0.3)
            {
                "target_dimension": "curiosity",
                "recommendation": "Add curiosity elements or open loops to engage users.",
                "rationale": "User curiosity lags behind benchmark.",
                "evidence": ["curiosity check"]
            },
            # Invalid (user surpasses in brand_salience, delta 0.2 - Rule C1)
            {
                "target_dimension": "brand_salience",
                "recommendation": "Make the brand salience and logo even bigger.",
                "rationale": "User brand_salience surpasses benchmark.",
                "evidence": ["brand check"]
            },
            # Invalid (lacks explicit dimension name citation - Rule C3)
            {
                "target_dimension": "cognitive_load",
                "recommendation": "Simplify the layout to make it easier to read.",
                "rationale": "User has high mental effort.",
                "evidence": ["effort check"]
            },
            # Valid (cognitive_load excessive, delta 0.3, cites cognitive_load - Rule C3)
            {
                "target_dimension": "cognitive_load",
                "recommendation": "Decrease elements to reduce cognitive_load.",
                "rationale": "High cognitive_load detected.",
                "evidence": ["cognitive load evidence"]
            }
        ]
    }

    res = validate_comparative_recommendations(reasoning_data, diff_result, user_signature, benchmark_signature)
    recs = res["recommendations"]

    # Verify brand_salience recommendation was pruned (Rule C1)
    # Verify cognitive_load without citation was pruned (Rule C3)
    # Verify valid curiosity and valid cognitive_load remain
    target_dims = [r["target_dimension"] for r in recs]
    assert "curiosity" in target_dims
    assert "cognitive_load" in target_dims
    assert "brand_salience" not in target_dims
    assert len(recs) == 2

def test_validate_comparative_recs_clutter_offset():
    diff_result = {
        "compatibility_status": "COMPATIBLE",
        "dimensions": {
            "visual_complexity": {"delta": 0.25, "verdict": "diverges"}
        }
    }
    user_signature = {
        "dimensions": {
            "visual_complexity": 0.8  # User is 0.8
        }
    }
    benchmark_signature = {
        "dimensions": {
            "visual_complexity": 0.5  # Benchmark is 0.5 (difference 0.3 > 0.2 - Rule C2)
        }
    }
    reasoning_data = {
        "recommendations": []
    }

    res = validate_comparative_recommendations(reasoning_data, diff_result, user_signature, benchmark_signature)
    recs = res["recommendations"]

    # Should auto-inject visual_complexity declutter advice (Rule C2)
    assert len(recs) == 1
    assert recs[0]["target_dimension"] == "visual_complexity"
    assert "visual complexity" in recs[0]["rationale"]

def test_validate_comparative_recs_incompatible():
    diff_result = {
        "compatibility_status": "INCOMPATIBLE",
        "compatibility_reason": "Strategy objective mismatch."
    }
    reasoning_data = {
        "recommendations": [
            {
                "target_dimension": "curiosity",
                "recommendation": "Increase curiosity.",
                "rationale": "lags",
                "evidence": ["c"]
            }
        ]
    }
    res = validate_comparative_recommendations(reasoning_data, diff_result, {}, {})
    assert len(res["recommendations"]) == 0
    assert "suspended" in res["overall_assessment"]


def test_validate_comparative_recs_significance_threshold():
    # Setup difference result with delta above and below 0.15 significance threshold
    diff_result = {
        "compatibility_status": "COMPATIBLE",
        "dimensions": {
            "curiosity": {"delta": -0.1, "verdict": "aligned"},       # Under threshold (-0.1 > -0.15) -> should prune
            "value_clarity": {"delta": -0.2, "verdict": "lags"},      # Above threshold (-0.2 <= -0.15) -> should keep
            "cognitive_load": {"delta": 0.1, "verdict": "aligned"},    # Under threshold (0.1 < 0.15) -> should prune
            "visual_complexity": {"delta": 0.2, "verdict": "diverges"} # Above threshold (0.2 >= 0.15) -> should keep
        }
    }

    reasoning_data = {
        "recommendations": [
            {
                "target_dimension": "curiosity",
                "recommendation": "Increase curiosity to engage users.",
                "rationale": "Slight lag in curiosity.",
                "evidence": ["curiosity evidence"]
            },
            {
                "target_dimension": "value_clarity",
                "recommendation": "Improve value_clarity of headline.",
                "rationale": "Value proposition value_clarity is low.",
                "evidence": ["value_clarity evidence"]
            },
            {
                "target_dimension": "cognitive_load",
                "recommendation": "Simplify text to reduce cognitive_load.",
                "rationale": "A bit high cognitive_load.",
                "evidence": ["cognitive_load evidence"]
            },
            {
                "target_dimension": "visual_complexity",
                "recommendation": "Reduce visual_complexity of the background.",
                "rationale": "Visual_complexity is high.",
                "evidence": ["visual_complexity evidence"]
            }
        ]
    }

    res = validate_comparative_recommendations(reasoning_data, diff_result, {}, {})
    recs = res["recommendations"]

    # Verify that only value_clarity and visual_complexity are kept
    target_dims = [r["target_dimension"] for r in recs]
    assert "value_clarity" in target_dims
    assert "visual_complexity" in target_dims
    assert "curiosity" not in target_dims
    assert "cognitive_load" not in target_dims
    assert len(recs) == 2

