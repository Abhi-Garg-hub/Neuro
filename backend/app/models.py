import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Text, Float
from sqlalchemy.orm import relationship
from app.database import Base

class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc), onupdate=lambda: datetime.datetime.now(datetime.timezone.utc))

    # Relationships
    analyses = relationship("Analysis", back_populates="project", cascade="all, delete-orphan")


class Analysis(Base):
    __tablename__ = "analyses"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True)
    status = Column(String, default="PENDING", index=True) # PENDING, PROCESSING, SUCCESS, FAILURE
    
    # Original Image Information
    original_filename = Column(String, nullable=False)
    original_path = Column(String, nullable=False)
    original_url = Column(String, nullable=False)

    # Heatmap maps & coordinates
    heatmap_path = Column(String, nullable=True)
    heatmap_url = Column(String, nullable=True)
    density_map_path = Column(String, nullable=True)
    density_map_url = Column(String, nullable=True)

    # AI Pipeline Output JSON blocks
    ocr_content = Column(JSON, nullable=True)
    layout_metrics = Column(JSON, nullable=True) # visual hierarchy, CTA scores, clutter, contrast
    
    # Top-level simplified fields
    attention_score = Column(Integer, nullable=True)
    cta_score = Column(Integer, nullable=True)
    hierarchy_score = Column(Integer, nullable=True)
    clutter_score = Column(Integer, nullable=True)
    ocr_text = Column(Text, nullable=True)
    
    # NeuroBrain reviews
    neurobrain_review = Column(JSON, nullable=True)
    progress = Column(JSON, nullable=True)
    image_hash = Column(String, index=True, nullable=True)
    image_phash = Column(String, index=True, nullable=True)
    timing_breakdown = Column(JSON, nullable=True)
    campaign_objective = Column(String, nullable=True)
    
    # Generated optimization variants
    variants = Column(JSON, nullable=True)
    
    # New VLM Signals
    memorability_score = Column(Float, nullable=True)
    aesthetic_score = Column(String, nullable=True)
    perception_data = Column(JSON, nullable=True)
    benchmark_comparison = Column(JSON, nullable=True)
    target_platform = Column(String, nullable=True)
    platform_compliance = Column(JSON, nullable=True)
    cache_source_id = Column(Integer, nullable=True)
    
    # Fallback tracking & version pinning
    fallbacks = Column(JSON, nullable=True)
    neurobrain_version = Column(String, nullable=True)
    
    # Error message (if execution fails)
    error_message = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc), onupdate=lambda: datetime.datetime.now(datetime.timezone.utc))

    # Relationships
    project = relationship("Project", back_populates="analyses")


class ComparisonAnalysis(Base):
    __tablename__ = "comparison_analyses"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True)
    status = Column(String, default="PENDING", index=True)  # PENDING, PROCESSING, SUCCESS, FAILURE

    # User Creative
    user_analysis_id = Column(Integer, ForeignKey("analyses.id", ondelete="SET NULL"), nullable=True)
    user_original_filename = Column(String, nullable=False)
    user_original_path = Column(String, nullable=False)
    user_original_url = Column(String, nullable=False)

    # Benchmark Creative
    benchmark_analysis_id = Column(Integer, ForeignKey("analyses.id", ondelete="SET NULL"), nullable=True)
    benchmark_original_filename = Column(String, nullable=False)
    benchmark_original_path = Column(String, nullable=False)
    benchmark_original_url = Column(String, nullable=False)

    # Heatmap outputs for both
    user_heatmap_url = Column(String, nullable=True)
    user_density_map_url = Column(String, nullable=True)
    benchmark_heatmap_url = Column(String, nullable=True)
    benchmark_density_map_url = Column(String, nullable=True)

    # Creative Signatures (JSON, 9 dimensions + evidence + metadata each)
    user_signature = Column(JSON, nullable=True)
    benchmark_signature = Column(JSON, nullable=True)

    # Difference Engine output
    compatibility_status = Column(String, nullable=True)  # "COMPATIBLE" | "INCOMPATIBLE"
    compatibility_reason = Column(String, nullable=True)
    dimension_deltas = Column(JSON, nullable=True)  # {dim: {user, bench, delta, verdict}}
    detected_gaps = Column(JSON, nullable=True)     # [{dimension, severity, direction}]

    # VLM Comparative Reasoning output
    comparative_reasoning = Column(JSON, nullable=True)  # synthesis recommendations
    
    # Raw pipeline signals (stored per-asset for audit trail)
    user_pipeline_signals = Column(JSON, nullable=True)   # {ocr, saliency, memorability, perception, metrics}
    benchmark_pipeline_signals = Column(JSON, nullable=True)

    # Campaign metadata
    campaign_objective = Column(String, nullable=True)
    target_platform = Column(String, nullable=True)

    # Execution metadata
    progress = Column(JSON, nullable=True)
    timing_breakdown = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    neurobrain_version = Column(String, nullable=True)
    
    # Caching hashes
    user_hash = Column(String, nullable=True, index=True)
    benchmark_hash = Column(String, nullable=True, index=True)
    cache_source_id = Column(Integer, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc),
                        onupdate=lambda: datetime.datetime.now(datetime.timezone.utc))

    # Relationships
    project = relationship("Project", backref="comparisons")
    user_analysis = relationship("Analysis", foreign_keys=[user_analysis_id])
    benchmark_analysis = relationship("Analysis", foreign_keys=[benchmark_analysis_id])

