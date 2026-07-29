import pytest
from unittest.mock import MagicMock, patch
from app.services.video_processor import classify_video_segments, select_keyframes, aggregate_frame_signatures
from app.services.signature import apply_signature_caps, extract_creative_signature
from app.services.comparative_reasoning import generate_comparative_insights

def test_classify_video_segments():
    # Setup test frames
    frames = [
        {"frame_index": 0, "timestamp_sec": 0.0, "frame_path": "f0.png"},
        {"frame_index": 1, "timestamp_sec": 1.0, "frame_path": "f1.png"},
        {"frame_index": 2, "timestamp_sec": 2.0, "frame_path": "f2.png"},
        {"frame_index": 3, "timestamp_sec": 3.0, "frame_path": "f3.png"},
        {"frame_index": 4, "timestamp_sec": 4.0, "frame_path": "f4.png"},
        {"frame_index": 5, "timestamp_sec": 5.0, "frame_path": "f5.png"},
        {"frame_index": 6, "timestamp_sec": 6.0, "frame_path": "f6.png"},
        {"frame_index": 7, "timestamp_sec": 7.0, "frame_path": "f7.png"},
        {"frame_index": 8, "timestamp_sec": 8.0, "frame_path": "f8.png"},
        {"frame_index": 9, "timestamp_sec": 9.0, "frame_path": "f9.png"},
    ]
    segments = classify_video_segments(frames, 9.0)
    
    # Check segment indices
    # Hook should be <= 3.0s: index 0, 1, 2, 3
    assert 0 in segments["hook"]
    assert 3 in segments["hook"]
    
    # CTA should be >= duration - 3.0s (>= 6.0s): index 6, 7, 8, 9
    assert 6 in segments["cta"]
    assert 9 in segments["cta"]
    
    # Body should be in between: index 4, 5
    assert 4 in segments["body"]
    assert 5 in segments["body"]

def test_select_keyframes():
    frames = [{"frame_index": i, "timestamp_sec": float(i), "frame_path": f"f{i}.png"} for i in range(10)]
    segments = {
        "hook": [0, 1, 2, 3],
        "body": [4, 5],
        "cta": [6, 7, 8, 9]
    }
    
    selected = select_keyframes(frames, segments)
    
    # Ensure selected frames are from the original list
    assert len(selected) > 0
    assert len(selected) <= 9
    
    # Make sure they are returned in sorted order of frame index
    indices = [f["frame_index"] for f in selected]
    assert indices == sorted(indices)

def test_aggregate_frame_signatures():
    frame_signatures = [
        {
            "dimensions": {"curiosity": 0.4, "cta_strength": 0.2, "cognitive_load": 0.3},
            "evidence": {"curiosity": "low curiosity", "cta_strength": "no cta", "cognitive_load": "easy"},
            "metadata": {"campaign_objective": "conversion", "detected_cta_text": "none", "has_logo": False}
        },
        {
            "dimensions": {"curiosity": 0.6, "cta_strength": 0.5, "cognitive_load": 0.5},
            "evidence": {"curiosity": "medium curiosity", "cta_strength": "cta present", "cognitive_load": "medium"},
            "metadata": {"campaign_objective": "conversion", "detected_cta_text": "shop now", "has_logo": True}
        }
    ]
    
    segments = {
        "hook": [0],
        "body": [],
        "cta": [1]
    }
    
    agg = aggregate_frame_signatures(frame_signatures, segments)
    
    # Weight hook: 0.4, cta: 0.3 (since body is empty, weights normalize to 0.4/0.7 = 0.57 and 0.3/0.7 = 0.43)
    # curiosity should be: 0.4 * 0.57 + 0.6 * 0.43 = ~0.49
    assert agg["dimensions"]["curiosity"] > 0.3
    assert agg["dimensions"]["curiosity"] < 0.6
    
    # metadata aggregation
    assert agg["metadata"]["detected_cta_text"] == "shop now"
    assert agg["metadata"]["has_logo"] is True

def test_apply_signature_caps_in_signature():
    sig = {
        "dimensions": {
            "curiosity": 0.5,
            "brand_salience": 0.8,
            "cta_strength": 0.7,
            "attention_stability": 0.8,
            "cognitive_load": 0.2
        },
        "metadata": {
            "has_logo": False # should cap brand_salience at 0.2
        }
    }
    
    # No cta word -> cta_strength capped at 0.1
    # dispersion dispersed -> attention_stability capped at 0.6
    # clutter > 70 -> cognitive_load floored at 0.5
    ocr_data = {"full_text": "hello world"}
    layout_metrics = {"clutter_score": 80}
    saliency_stats = {"dispersion": "dispersed"}
    
    capped = apply_signature_caps(sig, ocr_data, layout_metrics, saliency_stats)
    
    assert capped["dimensions"]["brand_salience"] == 0.2
    assert capped["dimensions"]["cta_strength"] == 0.1
    assert capped["dimensions"]["attention_stability"] == 0.6
    assert capped["dimensions"]["cognitive_load"] == 0.5

@patch("app.services.signature.call_vlm")
def test_extract_creative_signature(mock_call_vlm):
    mock_call_vlm.return_value = {
        "dimensions": {
            "curiosity": 0.5,
            "brand_salience": 0.5,
            "value_clarity": 0.5,
            "attention_stability": 0.5,
            "memory_reinforcement": 0.5,
            "visual_complexity": 0.5,
            "cognitive_load": 0.5,
            "cta_strength": 0.5,
            "emotional_resonance": 0.5
        },
        "evidence": {
            "curiosity": "ev", "brand_salience": "ev", "value_clarity": "ev",
            "attention_stability": "ev", "memory_reinforcement": "ev",
            "visual_complexity": "ev", "cognitive_load": "ev",
            "cta_strength": "ev", "emotional_resonance": "ev"
        },
        "metadata": {
            "campaign_objective": "conversion",
            "detected_cta_text": "buy now",
            "has_logo": True
        }
    }
    
    sig = extract_creative_signature(
        image_path="dummy.png",
        heatmap_path="dummy_heatmap.png",
        ocr_data={"full_text": "buy now"},
        saliency_stats={"dispersion": "concentrated"},
        memorability_score=0.6,
        layout_metrics={"clutter_score": 50}
    )
    
    assert sig["dimensions"]["curiosity"] == 0.5
    assert sig["metadata"]["detected_cta_text"] == "buy now"
    mock_call_vlm.assert_called_once()

@patch("app.services.comparative_reasoning.call_vlm")
def test_generate_comparative_insights(mock_call_vlm):
    mock_call_vlm.return_value = {
        "overall_assessment": "Mock assessment",
        "recommendations": [
            {
                "priority": "high",
                "target_dimension": "curiosity",
                "delta": -0.3,
                "recommendation": "Mock rec",
                "rationale": "Mock rat",
                "evidence": ["Mock ev"],
                "implementation_difficulty": "easy",
                "expected_impact": "high"
            }
        ],
        "benchmark_strengths": ["Mock strength"],
        "user_strengths": ["Mock user strength"]
    }
    
    insights = generate_comparative_insights(
        user_signature={"dimensions": {"curiosity": 0.4}},
        benchmark_signature={"dimensions": {"curiosity": 0.7}},
        difference_result={"dimensions": {"curiosity": {"delta": -0.3, "verdict": "lags"}}, "detected_gaps": [{"dimension": "curiosity", "severity": "high", "delta": -0.3}]},
        user_signals={"ocr_data": {"full_text": "user"}, "saliency_stats": {"dispersion": "dispersed"}, "memorability_score": 0.5, "layout_metrics": {"clutter_score": 50}},
        benchmark_signals={"ocr_data": {"full_text": "bench"}, "saliency_stats": {"dispersion": "concentrated"}, "memorability_score": 0.6, "layout_metrics": {"clutter_score": 40}},
        user_image_path="user.png",
        benchmark_image_path="bench.png"
    )
    
    assert insights["overall_assessment"] == "Mock assessment"
    assert len(insights["recommendations"]) == 1
    assert insights["recommendations"][0]["target_dimension"] == "curiosity"
    mock_call_vlm.assert_called_once()


@patch("app.tasks.worker.SessionLocal")
@patch("app.tasks.worker.cv2.VideoCapture")
@patch("app.tasks.worker.extract_video_frames")
@patch("app.tasks.worker.run_single_asset_pipeline")
@patch("app.tasks.worker.extract_creative_signature")
@patch("app.tasks.worker.generate_comparative_insights")
@patch("app.tasks.worker.validate_comparative_recommendations")
def test_video_comparison_task(
    mock_validate,
    mock_insights,
    mock_signature,
    mock_pipeline,
    mock_frames,
    mock_video_cap,
    mock_session
):
    from app.tasks.worker import process_comparison_task
    from app.models import ComparisonAnalysis
    
    # Mock database session
    db_session = MagicMock()
    mock_session.return_value = db_session
    
    # Mock ComparisonAnalysis record
    comparison = ComparisonAnalysis(
        id=1,
        status="PENDING",
        user_original_filename="user.mp4",
        user_original_path="user.mp4",
        user_original_url="/media/uploads/user.mp4",
        benchmark_original_filename="bench.jpg",
        benchmark_original_path="bench.jpg",
        benchmark_original_url="/media/uploads/bench.jpg",
        campaign_objective="conversion"
    )
    db_session.query().filter().first.return_value = comparison
    
    # Mock cv2.VideoCapture for user video duration
    mock_cap = MagicMock()
    mock_cap.get.side_effect = lambda prop: 10.0 if prop == 5 else 300.0  # FPS = 10, total_frames = 300 (30 seconds)
    mock_video_cap.return_value = mock_cap
    
    # Mock extract_video_frames
    mock_frames.return_value = [
        {"frame_index": 0, "timestamp_sec": 0.0, "frame_path": "frame_0.png"},
        {"frame_index": 150, "timestamp_sec": 15.0, "frame_path": "frame_150.png"},
        {"frame_index": 300, "timestamp_sec": 30.0, "frame_path": "frame_300.png"},
    ]
    
    # Mock run_single_asset_pipeline
    mock_pipeline.return_value = {
        "heatmap_path": "h.png",
        "heatmap_url": "h_url",
        "density_map_path": "d.png",
        "density_map_url": "d_url",
        "ocr_data": {"full_text": "text"},
        "memorability_score": 0.6,
        "saliency_stats": {"dispersion": "concentrated"},
        "layout_metrics": {"clutter_score": 40}
    }
    
    # Mock extract_creative_signature
    mock_signature.return_value = {
        "dimensions": {"curiosity": 0.5, "brand_salience": 0.5},
        "metadata": {"campaign_objective": "conversion"}
    }
    
    # Mock generate_comparative_insights
    mock_insights.return_value = {"overall_assessment": "Mock"}
    
    # Mock validate_comparative_recommendations
    mock_validate.return_value = {"recommendations": []}
    
    # Run task
    result = process_comparison_task(1)
    
    # Assertions
    assert result is True
    assert comparison.status == "SUCCESS"
    assert comparison.compatibility_status == "COMPATIBLE"

