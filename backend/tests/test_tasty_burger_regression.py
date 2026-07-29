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
    print("RUNNING TASTY BURGER REGRESSION TEST")
    print("==================================================")

    # Tasty Burger image verified in the DB query
    image_path = "media/uploads/0f71d7dd-fe70-491e-9a42-e82353e171b8.webp"
    if not os.path.exists(image_path):
        print(f"Warning: Target image {image_path} not found. Skipping assertions (mock/local environment clean).")
        return

    output_dir = "backend/tests/test_output"
    os.makedirs(output_dir, exist_ok=True)
    
    heatmap_path = os.path.join(output_dir, "tastyburger_heatmap.png")
    density_path = os.path.join(output_dir, "tastyburger_density.png")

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

    # campaign_type contains Awareness
    campaign_type = final_review.get("strategy", {}).get("campaign_type", "")
    print(f"Campaign Type: {campaign_type} (Expected: Awareness)")
    assert campaign_type.lower() == "awareness", f"Expected campaign_type 'Awareness', got: '{campaign_type}'"

    # campaign_subtype contains Appetite Awareness
    campaign_subtype = final_review.get("strategy", {}).get("campaign_subtype", "")
    print(f"Campaign Subtype: {campaign_subtype} (Expected: Appetite Awareness)")
    assert campaign_subtype.lower() == "appetite awareness", f"Expected campaign_subtype 'Appetite Awareness', got: '{campaign_subtype}'"

    # emotional_drivers
    drivers = final_review.get("emotional_drivers", [])
    print(f"Emotional Drivers: {drivers}")
    assert len(drivers) > 0, "Expected at least one emotional driver"
    assert any(any(k in d.get("element", "").lower() for k in ["burger", "food"]) and any(k in d.get("effect", "").lower() for k in ["appetite", "craving", "stimulation"]) for d in drivers), "Expected burger/food imagery to stimulate appetite/craving"

    # why_this_works
    strengths = final_review.get("why_this_works", [])
    print(f"Why this works strengths: {strengths}")
    assert len(strengths) >= 3, f"Expected at least 3 success strengths, got: {len(strengths)}"

    # Contextual WCAG suppression (hidden)
    wcag_details = metrics.get("wcag_contrast_details", [])
    print(f"WCAG Details: {wcag_details}")
    assert len(wcag_details) == 0, f"Expected WCAG details to be hidden (empty list), got: {wcag_details}"

    # recommendations
    recs = final_review.get("recommendations", [])
    print(f"Final Recommendations: {recs}")

    typo_recommendation_found = False
    badge_recommendation_found = False

    for r in recs:
        priority = r.get("priority", "").lower()
        rec_text = (r.get("recommendation") or "").lower()

        # Check typo DELICIUS -> DELICIOUS is Medium/Low (optional, since it's not always in the image)
        if any(word in rec_text for word in ["delicius", "delicicus", "delicious", "typo", "spelling"]):
            typo_recommendation_found = True
            print(f" -> Found typo recommendation: '{rec_text}' with priority: '{priority}'")
            assert priority in ["medium", "low"], f"Expected typo correction to have Medium or Low priority, got: {priority}"

        # Check TASTY BURGER badge recommendation
        if any(word in rec_text for word in ["tasty burger", "badge", "seal"]):
            badge_recommendation_found = True
            print(f" -> Found badge recommendation: '{rec_text}' with priority: '{priority}'")
            assert priority == "none", f"Expected Tasty Burger badge change recommendation to have priority 'none', got: {priority}"

        # Check Shutterstock watermark recommendation (real crop issue)
        if "watermark" in rec_text or "shutterstock" in rec_text:
            badge_recommendation_found = True
            print(f" -> Found watermark recommendation: '{rec_text}' with priority: '{priority}'")

    # Assert that some valid recommendations were generated
    assert len(recs) > 0, "Expected at least one recommendation to be generated"
    print("\nALL TASTY BURGER REGRESSION TEST ASSERTIONS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    run_regression_test()
