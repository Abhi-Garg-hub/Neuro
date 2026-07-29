from pydantic import BaseModel, Field, field_validator
from typing import Optional, Dict, Any, List
from datetime import datetime

# --- Project Schemas ---
class ProjectBase(BaseModel):
    name: str
    description: Optional[str] = None

class ProjectCreate(ProjectBase):
    pass

class ProjectResponse(ProjectBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# --- Analysis Schemas ---
class AnalysisBase(BaseModel):
    project_id: Optional[int] = None

class AnalysisCreate(AnalysisBase):
    original_filename: str
    original_path: str
    original_url: str
    campaign_objective: Optional[str] = None
    target_platform: Optional[str] = None

class AnalysisStatusUpdate(BaseModel):
    status: str
    error_message: Optional[str] = None

class AnalysisUpdateResults(BaseModel):
    status: str
    heatmap_path: str
    heatmap_url: str
    density_map_path: str
    density_map_url: str
    ocr_content: Dict[str, Any]
    layout_metrics: Dict[str, Any]
    error_message: Optional[str] = None

class AnalysisResponse(BaseModel):
    id: int
    project_id: Optional[int]
    status: str
    original_filename: str
    original_url: str
    heatmap_url: Optional[str] = None
    density_map_url: Optional[str] = None
    ocr_content: Optional[Dict[str, Any]] = None
    layout_metrics: Optional[Dict[str, Any]] = None
    campaign_objective: Optional[str] = None
    target_platform: Optional[str] = None
    platform_compliance: Optional[List[Dict[str, Any]]] = None
    
    # Top-level fields
    attention_score: Optional[int] = None
    cta_score: Optional[int] = None
    hierarchy_score: Optional[int] = None
    clutter_score: Optional[int] = None
    ocr_text: Optional[str] = None
    
    # v3 top-level fields
    memorability_score: Optional[float] = None
    aesthetic_score: Optional[str] = None
    perception_data: Optional[Dict[str, Any]] = None
    benchmark_comparison: Optional[List[Dict[str, Any]]] = None
    
    # NeuroBrain Reviews
    neurobrain_review: Optional[Dict[str, Any]] = None
    progress: Optional[Dict[str, Any]] = None
    image_hash: Optional[str] = None
    timing_breakdown: Optional[Dict[str, Any]] = None
    
    # Generated optimization variants
    variants: Optional[List[Dict[str, Any]]] = None
    cache_source_id: Optional[int] = None
    
    # Fallback tracking & version pinning
    fallbacks: Optional[List[str]] = None
    neurobrain_version: Optional[str] = None
    image_phash: Optional[str] = None
    
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    @field_validator('aesthetic_score', mode='before')
    @classmethod
    def validate_aesthetic_score(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        return str(v)

    class Config:
        from_attributes = True

# --- General Schemas ---
class UploadResponse(BaseModel):
    filename: str
    file_path: str
    file_url: str

class BatchAnalysisResponse(BaseModel):
    analysis_id: int
    status: str
    message: str


# --- Comparison Schemas ---
class ComparisonCreate(BaseModel):
    user_original_filename: str
    user_original_path: str
    user_original_url: str
    benchmark_original_filename: str
    benchmark_original_path: str
    benchmark_original_url: str
    project_id: Optional[int] = None
    campaign_objective: Optional[str] = None
    target_platform: Optional[str] = None

class CreativeSignatureResponse(BaseModel):
    dimensions: Dict[str, float]
    evidence: Dict[str, str]
    metadata: Dict[str, Any]

class DimensionDelta(BaseModel):
    user: float
    benchmark: float
    delta: float
    verdict: str  # "lags" | "surpasses" | "aligned" | "excessive"

class DetectedGap(BaseModel):
    dimension: str
    severity: str  # "high" | "medium" | "low"
    direction: str # "user_underperforms" | "user_overperforms"
    delta: float

class ComparisonResponse(BaseModel):
    id: int
    project_id: Optional[int]
    status: str
    user_original_filename: str
    user_original_url: str
    benchmark_original_filename: str
    benchmark_original_url: str
    user_heatmap_url: Optional[str] = None
    user_density_map_url: Optional[str] = None
    benchmark_heatmap_url: Optional[str] = None
    benchmark_density_map_url: Optional[str] = None
    user_signature: Optional[Dict[str, Any]] = None
    benchmark_signature: Optional[Dict[str, Any]] = None
    compatibility_status: Optional[str] = None
    compatibility_reason: Optional[str] = None
    dimension_deltas: Optional[Dict[str, Any]] = None
    detected_gaps: Optional[List[Dict[str, Any]]] = None
    comparative_reasoning: Optional[Dict[str, Any]] = None
    user_pipeline_signals: Optional[Dict[str, Any]] = None
    benchmark_pipeline_signals: Optional[Dict[str, Any]] = None
    campaign_objective: Optional[str] = None
    target_platform: Optional[str] = None
    progress: Optional[Dict[str, Any]] = None
    timing_breakdown: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    neurobrain_version: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


