import pytest
from app.services.comparison_engine import apply_signature_caps

def test_apply_signature_caps_cta_cap():
    signature = {
        "dimensions": {
            "cta_strength": 0.8,
            "brand_salience": 0.5,
            "attention_stability": 0.5,
            "cognitive_load": 0.5
        },
        "metadata": {
            "has_logo": True
        }
    }
    # No CTA keyword present
    ocr_data = {"full_text": "This is a clean headline with no call to action"}
    layout_metrics = {"clutter_score": 50}
    saliency_stats = {"dispersion": "concentrated"}

    res = apply_signature_caps(signature, ocr_data, layout_metrics, saliency_stats)
    assert res["dimensions"]["cta_strength"] == 0.1

    # CTA keyword present
    ocr_data_with_cta = {"full_text": "Shop now for discounts"}
    signature["dimensions"]["cta_strength"] = 0.8
    res = apply_signature_caps(signature, ocr_data_with_cta, layout_metrics, saliency_stats)
    assert res["dimensions"]["cta_strength"] == 0.8

def test_apply_signature_caps_brand_cap():
    signature = {
        "dimensions": {
            "cta_strength": 0.5,
            "brand_salience": 0.7,
            "attention_stability": 0.5,
            "cognitive_load": 0.5
        },
        "metadata": {
            "has_logo": False
        }
    }
    ocr_data = {"full_text": "Shop now"}
    layout_metrics = {"clutter_score": 50}
    saliency_stats = {"dispersion": "concentrated"}

    res = apply_signature_caps(signature, ocr_data, layout_metrics, saliency_stats)
    assert res["dimensions"]["brand_salience"] == 0.2

    # Brand has logo
    signature["metadata"]["has_logo"] = True
    signature["dimensions"]["brand_salience"] = 0.7
    res = apply_signature_caps(signature, ocr_data, layout_metrics, saliency_stats)
    assert res["dimensions"]["brand_salience"] == 0.7

def test_apply_signature_caps_attention_stability():
    signature = {
        "dimensions": {
            "cta_strength": 0.5,
            "brand_salience": 0.5,
            "attention_stability": 0.9,
            "cognitive_load": 0.5
        },
        "metadata": {
            "has_logo": True
        }
    }
    ocr_data = {"full_text": "Shop now"}
    layout_metrics = {"clutter_score": 50}
    saliency_stats = {"dispersion": "dispersed"}

    res = apply_signature_caps(signature, ocr_data, layout_metrics, saliency_stats)
    assert res["dimensions"]["attention_stability"] == 0.6

def test_apply_signature_caps_cognitive_load():
    signature = {
        "dimensions": {
            "cta_strength": 0.5,
            "brand_salience": 0.5,
            "attention_stability": 0.5,
            "cognitive_load": 0.2
        },
        "metadata": {
            "has_logo": True
        }
    }
    ocr_data = {"full_text": "Shop now"}
    layout_metrics = {"clutter_score": 85} # High clutter
    saliency_stats = {"dispersion": "concentrated"}

    res = apply_signature_caps(signature, ocr_data, layout_metrics, saliency_stats)
    assert res["dimensions"]["cognitive_load"] == 0.5
