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
    print("RUNNING MCDONALD'S BURGER REGRESSION TEST")
    print("==================================================")

    image_path = "media/uploads/ba6c2a67-6c77-4330-a524-6971f79fd03c.webp"
    if not os.path.exists(image_path):
        print(f"Warning: Target image {image_path} not found. Skipping assertions (mock/local environment clean).")
        return

    output_dir = "backend/tests/test_output"
    os.makedirs(output_dir, exist_ok=True)
    
    heatmap_path = os.path.join(output_dir, "mcdonalds_heatmap.png")
    density_path = os.path.join(output_dir, "mcdonalds_density.png")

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
    # Inject temporary strategy for metrics module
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

    # ASSERTIONS
    print("\n[Step 6] Verifying Assertions...")
    
    # Assertion 1: Focus Score must be very high
    focus_score = metrics.get("focus_score", 0)
    print(f"Focus Score: {focus_score} (Expected: >70)")
    assert focus_score > 70, f"Focus score should be very high (>70), got {focus_score}"

    # Assertion 2: Cognitive Demand must be low
    cog_demand = metrics.get("cognitive_demand", 100)
    print(f"Cognitive Demand: {cog_demand} (Expected: <35)")
    assert cog_demand < 35, f"Cognitive demand should be low (<35), got {cog_demand}"

    # Assertion 3: Memorability must be high
    print(f"Memorability Score: {memorability_score} (Expected: >0.5)")
    assert memorability_score > 0.5, f"Memorability should be high (>0.5), got {memorability_score}"

    # Assertion 4: Strategic intent must be awareness/consideration
    campaign_type = final_review.get("strategy", {}).get("campaign_type", "").lower()
    print(f"Strategic Campaign Type: {campaign_type} (Expected: awareness or consideration)")
    assert campaign_type in ["awareness", "brand awareness", "consideration", "branding"], f"Campaign type should be awareness/consideration/branding, got {campaign_type}"

    # Assertion 5: No high-priority recommendation to increase burger-name prominence
    recs = final_review.get("recommendations", [])
    burger_prominence_high = False
    for r in recs:
        rec_val = r.get("recommendation")
        rec_text = rec_val.lower() if rec_val else ""
        priority = r.get("priority", "").lower()
        if priority == "high" and any(k in rec_text for k in ["burger", "name", "prominence", "double quarter", "big mac", "angus"]):
            burger_prominence_high = True
            print(f"WARNING: Found high-priority recommendation for burger prominence: {r.get('recommendation')}")
            
    print(f"High-priority burger prominence recommendation exists: {burger_prominence_high} (Expected: False)")
    assert not burger_prominence_high, "There should be no high-priority recommendation to increase burger-name prominence!"

    print("\nALL REGRESSION TEST ASSERTIONS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    run_regression_test()
