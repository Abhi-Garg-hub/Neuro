import pytest
import os
import sys
import cv2
import numpy as np

# Add backend directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.validation import validate_comparative_recommendations, validate_recommendations
from app.services.signature import apply_signature_caps
from app.services.metrics import calculate_visual_clutter, compute_metrics_from_perception
from app.tasks.worker import calculate_signature_confidence

def test_brand_matching_substring_contamination():
    # Setup test case for brand matching
    signature = {
        "dimensions": {
            "brand_salience": 0.8
        },
        "metadata": {
            "detected_brand_name": "it",  # Common short brand name
            "has_logo": False
        }
    }
    
    # OCR element containing "it" as substring of "item"
    ocr_data = {
        "elements": [
            {"text": "itemized discount", "bbox": [0, 0, 50, 50], "confidence": 0.9}
        ]
    }
    
    layout_metrics = {
        "attention_breakdown": [
            {"text": "itemized discount", "attention_pct": 50.0}
        ]
    }
    
    saliency_stats = {"dispersion": "concentrated"}
    
    # Should clamp brand_salience to 0.2 because "it" is not a word boundary match for "itemized"
    res = apply_signature_caps(
        signature, 
        ocr_data, 
        layout_metrics, 
        saliency_stats,
        image_path=None, 
        density_map_path=None
    )
    assert res["dimensions"]["brand_salience"] == 0.2

    # Should match if exact word matches
    ocr_data_exact = {
        "elements": [
            {"text": "it is here", "bbox": [0, 0, 50, 50], "confidence": 0.9}
        ]
    }
    layout_metrics_exact = {
        "attention_breakdown": [
            {"text": "it is here", "attention_pct": 80.0}
        ],
        "wcag_contrast_details": [
            {"text": "it is here", "contrast_ratio": 6.0}
        ]
    }
    signature["dimensions"]["brand_salience"] = 0.8
    res_exact = apply_signature_caps(
        signature,
        ocr_data_exact,
        layout_metrics_exact,
        saliency_stats,
        image_path=None,
        density_map_path=None
    )
    assert res_exact["dimensions"]["brand_salience"] > 0.2

def test_zero_division_guard(capsys):
    # Pass 0-dimension image check using mock
    from unittest.mock import patch
    mock_img = np.zeros((0, 0, 3), dtype=np.uint8)
    
    with patch("cv2.imread", return_value=mock_img):
        # 1. calculate_visual_clutter should exit cleanly, returning 50.0, and log the ValueError
        clutter = calculate_visual_clutter("dummy_path.webp")
        assert clutter == 50.0
        
        # 2. compute_metrics_from_perception should exit cleanly, returning default dict, and log the ValueError
        metrics = compute_metrics_from_perception({}, None, "dummy_path.webp")
        assert metrics["attention_score"] == 50
        assert metrics["clutter_score"] == 50
        
        # Verify stderr/stdout logs contain the ValueError message
        captured = capsys.readouterr()
        assert "Image dimensions cannot be zero." in captured.out or "Image dimensions cannot be zero." in captured.err

def test_cross_funnel_recommendation_pruning():
    diff_result = {
        "compatibility_status": "CROSS_FUNNEL",
        "dimensions": {
            "curiosity": {"delta": -0.4, "verdict": "lags"},
            "cta_strength": {"delta": -0.5, "verdict": "lags"}
        }
    }
    
    # Conversion target
    user_sig_conv = {
        "dimensions": {"curiosity": 0.3, "cta_strength": 0.3},
        "metadata": {"campaign_class": "conversion"}
    }
    bench_sig_conv = {
        "dimensions": {"curiosity": 0.7, "cta_strength": 0.8},
        "metadata": {"campaign_class": "awareness"}
    }
    
    reasoning_data = {
        "recommendations": [
            {
                "target_dimension": "curiosity",
                "recommendation": "Increase curiosity by adding mystery elements.",
                "rationale": "Curiosity lags benchmark.",
                "evidence": ["curiosity check"]
            },
            {
                "target_dimension": "cta_strength",
                "recommendation": "Make CTA button more prominent.",
                "rationale": "CTA lags benchmark.",
                "evidence": ["cta check"]
            }
        ]
    }
    
    res = validate_comparative_recommendations(reasoning_data, diff_result, user_sig_conv, bench_sig_conv)
    target_dims = [r["target_dimension"] for r in res["recommendations"]]
    # Should prune curiosity since user is conversion
    assert "curiosity" not in target_dims
    assert "cta_strength" in target_dims

    # Awareness target
    user_sig_aware = {
        "dimensions": {"curiosity": 0.3, "cta_strength": 0.3},
        "metadata": {"campaign_class": "awareness"}
    }
    res_aware = validate_comparative_recommendations(reasoning_data, diff_result, user_sig_aware, bench_sig_conv)
    target_dims_aware = [r["target_dimension"] for r in res_aware["recommendations"]]
    # Should prune cta_strength since user is awareness
    assert "curiosity" in target_dims_aware
    assert "cta_strength" not in target_dims_aware

def test_empty_ocr_confidence_default():
    # 0 elements found, VLM detected brand/CTA -> low confidence (0.20)
    sig_with_text = {
        "metadata": {
            "detected_brand_name": "Nike",
            "detected_cta_text": "Buy Now"
        }
    }
    pipeline_signals_empty = {
        "ocr_data": {"elements": []},
        "saliency_stats": {"dispersion": "concentrated"}
    }
    
    res = calculate_signature_confidence(sig_with_text, pipeline_signals_empty)
    # brand_salience uses ocr_conf, should be low
    assert res["brand_salience"] == "AI Opinion"
    
    # 0 elements found, VLM agrees no text -> neutral confidence (0.80)
    sig_no_text = {
        "metadata": {
            "detected_brand_name": "none",
            "detected_cta_text": "none"
        }
    }
    res_no_text = calculate_signature_confidence(sig_no_text, pipeline_signals_empty)
    assert res_no_text["brand_salience"] == "Measured"
