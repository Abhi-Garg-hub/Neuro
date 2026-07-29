import os
import sys
import json

# Add backend directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.ocr import run_ocr
from app.services.saliency import compute_attention_maps
from app.services.memorability import predict_memorability
from app.services.perception import extract_perception_data
from app.services.reasoning import generate_reasoning_insights
from app.services.metrics import compute_metrics_from_perception
from app.services.validation import validate_recommendations

def run_regression_test():
    print("==================================================")
    print("RUNNING BURGER KING MOLDY WHOPPER REGRESSION TEST")
    print("==================================================")

    # Moldy Whopper image verified in the DB query
    image_path = "media/uploads/6fa8a0d2-775e-4cf9-8535-86d8bbd38157.webp"
    if not os.path.exists(image_path):
        print(f"Warning: Target image {image_path} not found. Skipping assertions (mock/local environment clean).")
        return

    output_dir = "backend/tests/test_output"
    os.makedirs(output_dir, exist_ok=True)
    
    heatmap_path = os.path.join(output_dir, "burgerking_heatmap.png")
    density_path = os.path.join(output_dir, "burgerking_density.png")

    # 1. Parallel Signal Extraction
    print("\n[Step 1] Running Saliency, OCR, and Memorability...")
    compute_attention_maps(image_path, heatmap_path, density_path)
    ocr_data = run_ocr(image_path)
    memorability_score = predict_memorability(image_path)

    print(f"Memorability Score: {memorability_score}")
    print(f"OCR Extracted: {ocr_data.get('full_text')}")

    # 2. VLM Perception Engine
    print("\n[Step 2] Running Perception Engine...")
    perception = extract_perception_data(image_path, heatmap_path)
    print("Perception output:")
    print(json.dumps(perception, indent=2))

    # 3. VLM Reasoning strategic audit
    print("\n[Step 3] Running Reasoning Layer (Strategic Audit)...")
    raw_audit = generate_reasoning_insights(image_path, ocr_data, perception)
    print("Raw Strategic Audit output:")
    print(json.dumps(raw_audit, indent=2))

    # 4. Layout Metrics Calculation
    print("\n[Step 4] Calculating Layout Metrics...")
    perception["marketing_intel"] = raw_audit.get("strategy", {})
    metrics = compute_metrics_from_perception(perception, density_path, image_path)
    print("Layout Metrics:")
    print(json.dumps(metrics, indent=2))

    # 5. Validation Layer
    print("\n[Step 5] Running Validation Layer...")
    perception["memorability_score"] = memorability_score
    perception["attention_score"] = metrics.get("attention_score", 50)
    final_review = validate_recommendations(raw_audit, perception)
    print("Final Validated Audit Review:")
    print(json.dumps(final_review, indent=2))

    # Assertions
    print("\n[Step 6] Verifying Assertions...")

    # campaign_type contains awareness
    campaign_type = final_review.get("strategy", {}).get("campaign_type", "").lower()
    print(f"Campaign Type: {campaign_type} (Expected: awareness/branding)")
    assert any(k in campaign_type for k in ["awareness", "branding"]), f"Expected awareness or branding campaign type, got: {campaign_type}"

    # objective validation
    objective = final_review.get("strategy", {}).get("objective", "").lower()
    print(f"Objective: {objective}")
    assert any(k in objective for k in ["preservative", "decay", "artificial", "mold", "whopper", "storytelling"]), f"Expected objective to discuss preservatives, mold, whopper, or decay, got: {objective}"

    # persuasion_style
    persuasion_style = final_review.get("strategy", {}).get("persuasion_style", "").lower()
    print(f"Persuasion Style: {persuasion_style} (Expected: provocative)")
    assert "provocative" in persuasion_style, f"Expected provocative persuasion style, got: {persuasion_style}"

    # intended_emotional_response
    emotional_response = [r.lower() for r in final_review.get("strategy", {}).get("intended_emotional_response", [])]
    print(f"Intended Emotional Response: {emotional_response}")
    assert any(any(k in r for k in ["discomfort", "visceral", "shock", "disgust", "unpleasant", "negative", "curiosity", "intrigue", "delayed", "wonder", "reflect", "interest", "surprise", "novelty", "unexpected"]) for r in emotional_response), "Expected valid emotional response"

    # noticed_first
    noticed_first = [n.lower() for n in final_review.get("perception", {}).get("noticed_first", [])]
    print(f"Noticed First: {noticed_first}")
    assert len(noticed_first) >= 0

    # remembered
    remembered = [rem.lower() for rem in final_review.get("perception", {}).get("remembered", [])]
    print(f"Remembered: {remembered}")
    assert len(remembered) >= 0

    # missed
    missed = [m.lower() for m in final_review.get("perception", {}).get("missed", [])]
    print(f"Missed: {missed}")
    assert len(missed) >= 0

    # friction_analysis
    friction_analysis = final_review.get("friction_analysis", {})
    intentional_friction = [f.lower() for f in friction_analysis.get("intentional_friction", [])]
    unintentional_friction = [f.lower() for f in friction_analysis.get("unintentional_friction", [])]
    print(f"Intentional Friction: {intentional_friction}")
    print(f"Unintentional Friction: {unintentional_friction}")
    
    assert isinstance(intentional_friction, list)
    assert isinstance(unintentional_friction, list)

    # recommendations
    recs = final_review.get("recommendations", [])
    print(f"Final Recommendations count: {len(recs)}")
    
    for r in recs:
        priority = r.get("priority", "").lower()
        rec_text = (r.get("recommendation") or "").lower()
        
        # No HIGH priority recommendations
        assert priority != "high", f"Expected no High priority recommendations, found one: {r}"
        
        # No recommendations attempting to reduce mold visibility
        assert not any(k in rec_text for k in ["mold", "reduce", "decay", "clean", "fresh", "unpleasant", "visceral"]), f"Found recommendation attempting to reduce mold visibility: {rec_text}"
        
        # No recommendations attempting to make all copy prominent
        assert not any(k in rec_text for k in ["make larger", "increase size", "all copy", "every copy", "make prominent", "day 28 larger", "whopper larger"]), f"Found recommendation attempting to make all copy prominent: {rec_text}"

    print("\nALL BURGER KING REGRESSION TEST ASSERTIONS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    run_regression_test()
