import os
import sys

# Add backend directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal, engine, Base
from app.models import ComparisonAnalysis
from app.tasks.worker import process_comparison_task

def run_integration_test():
    print("==================================================")
    print("RUNNING PAIRWISE COMPARISON INTEGRATION TEST")
    print("==================================================")

    # 1. Initialize DB tables
    Base.metadata.create_all(bind=engine)

    # 2. Paths to the Burger King and McDonald's images
    user_path = "media/uploads/6fa8a0d2-775e-4cf9-8535-86d8bbd38157.webp"      # Burger King
    bench_path = "media/uploads/ba6c2a67-6c77-4330-a524-6971f79fd03c.webp"     # McDonalds

    if not os.path.exists(user_path) or not os.path.exists(bench_path):
        print(f"Error: Target images not found. Make sure user and benchmark files exist.")
        sys.exit(1)

    db = SessionLocal()
    
    # 3. Create ComparisonAnalysis record
    comparison = ComparisonAnalysis(
        status="PENDING",
        user_original_filename="burger_king.webp",
        user_original_path=user_path,
        user_original_url=f"/media/uploads/burger_king.webp",
        benchmark_original_filename="mcdonalds.webp",
        benchmark_original_path=bench_path,
        benchmark_original_url=f"/media/uploads/mcdonalds.webp",
        campaign_objective="awareness",
        target_platform="instagram"
    )
    db.add(comparison)
    db.commit()
    db.refresh(comparison)

    comp_id = comparison.id
    print(f"Created pending ComparisonAnalysis record with ID: {comp_id}")

    try:
        # 4. Execute the comparison task synchronously
        print("Executing process_comparison_task synchronously...")
        success = process_comparison_task(comp_id)
        assert success is True, "process_comparison_task returned False"

        # 5. Verify results are populated in the database
        db.refresh(comparison)
        print(f"Checking results for Comparison ID: {comp_id}...")
        assert comparison.status == "SUCCESS", f"Expected SUCCESS, got {comparison.status}"
        assert comparison.user_signature is not None, "User signature is missing"
        assert comparison.benchmark_signature is not None, "Benchmark signature is missing"
        assert comparison.compatibility_status == "COMPATIBLE", f"Expected COMPATIBLE, got {comparison.compatibility_status}"
        assert comparison.dimension_deltas is not None, "Dimension deltas are missing"
        assert comparison.detected_gaps is not None, "Detected gaps are missing"
        assert comparison.comparative_reasoning is not None, "Comparative reasoning is missing"
        
        print("\nVerified DB record fields successfully!")
        print(f"Compatibility status: {comparison.compatibility_status}")
        print(f"Deltas summary: {list(comparison.dimension_deltas.keys())}")
        print(f"Recommendations count: {len(comparison.comparative_reasoning.get('recommendations', []))}")
        print(f"Overall assessment: {comparison.comparative_reasoning.get('overall_assessment')}")

        print("\nALL PAIRWISE COMPARISON INTEGRATION TEST ASSERTIONS PASSED SUCCESSFULLY!")

    finally:
        # 6. Cleanup
        print("Cleaning up database record...")
        db.delete(comparison)
        db.commit()
        db.close()

if __name__ == "__main__":
    run_integration_test()
