from pydantic import BaseModel, Field, field_validator
from typing import List, Dict, Any, Optional

class PerceptionResponse(BaseModel):
    first_noticed_elements: List[str] = Field(default_factory=list)
    second_noticed_elements: List[str] = Field(default_factory=list)
    ignored_elements: List[str] = Field(default_factory=list)
    visual_hierarchy: str = "unknown"
    readability_score: str = "medium"
    clutter_assessment: str = "medium"
    memorability_candidates: List[str] = Field(default_factory=list)
    aesthetic_score: str = Field(default="Acceptable")
    aesthetic_explanation: str = Field(default="")
    primary_focal_point: str = "unknown"

    @field_validator('readability_score')
    @classmethod
    def validate_readability(cls, v: str) -> str:
        v_low = v.lower() if isinstance(v, str) else "medium"
        if v_low not in ['high', 'medium', 'low']:
            return 'medium'
        return v_low

    @field_validator('clutter_assessment')
    @classmethod
    def validate_clutter(cls, v: str) -> str:
        v_low = v.lower() if isinstance(v, str) else "medium"
        if v_low not in ['high', 'medium', 'low']:
            return 'medium'
        return v_low

    @field_validator('aesthetic_score')
    @classmethod
    def validate_aesthetic_score(cls, v: str) -> str:
        allowed = ['professional', 'good', 'acceptable', 'needs refinement']
        v_str = str(v).strip()
        # Normalize aesthetic score input to match space-based comparisons (Issue 23)
        v_low = v_str.lower().replace("_", " ")
        for a in allowed:
            if a in v_low:
                # Return proper title case/capitalization matching the list
                if a == 'needs refinement':
                    return 'Needs refinement'
                return a.capitalize()
        return 'Acceptable'

class StrategyResponse(BaseModel):
    campaign_type: str = "generic"
    campaign_subtype: str = ""
    objective: str = "unknown"
    objective_confidence: str = "medium"
    cta_required: bool = True
    success_conditions: List[str] = Field(default_factory=list)
    marketing_elements: Dict[str, List[str]] = Field(default_factory=dict)
    audience: str = ""
    intended_emotional_response: List[str] = Field(default_factory=list)
    persuasion_style: str = ""
    confidence: str = "medium"
    industry: str = ""
    platform_requires_accessibility: bool = False

    @field_validator('campaign_type')
    @classmethod
    def validate_campaign_type(cls, v: str) -> str:
        if not isinstance(v, str):
            return 'generic'
        allowed = ['awareness', 'branding', 'consideration', 'conversion', 'launch', 'retention', 'lead generation', 'brand awareness', 'product launch', 'generic', 'unknown']
        v_low = v.lower()
        for a in allowed:
            if a in v_low:
                return a
        return 'generic'

class PerceptionSummaryResponse(BaseModel):
    noticed_first: List[str] = Field(default_factory=list)
    remembered: List[str] = Field(default_factory=list)
    missed: List[str] = Field(default_factory=list)
    confusion_risks: List[str] = Field(default_factory=list)

class FrictionAnalysis(BaseModel):
    intentional_friction: List[str] = Field(default_factory=list)
    unintentional_friction: List[str] = Field(default_factory=list)
    severity: str = "none"

class TradeoffAnalysisItem(BaseModel):
    recommendation: str = ""
    benefit: str = ""
    risk_of_change: str = ""

class IgnoredElementImportance(BaseModel):
    element: str
    importance: str = "optional_detail"
    rationale: str = ""

class RecommendationItem(BaseModel):
    priority: str = "medium"
    recommendation: Optional[str] = ""
    rationale: str = ""
    evidence: List[str] = Field(default_factory=list)
    observation: Optional[str] = None
    reason_for_no_change: Optional[str] = None
    expected_impact: Optional[str] = ""
    severity: Optional[str] = "medium"
    confidence_rating: Optional[str] = "medium"
    implementation_difficulty: Optional[str] = "medium"

    @field_validator('evidence', mode='before')
    @classmethod
    def validate_evidence(cls, v: Any) -> List[str]:
        if isinstance(v, str):
            return [v]
        if isinstance(v, list):
            return [str(item) for item in v]
        if v is None:
            return []
        return [str(v)]

    @field_validator('priority')
    @classmethod
    def validate_priority(cls, v: str) -> str:
        v_low = v.lower() if isinstance(v, str) else "medium"
        if v_low not in ['high', 'medium', 'low', 'none']:
            return 'medium'
        return v_low

class EmotionalDriver(BaseModel):
    element: str
    effect: str
    confidence: str

class ReasoningResponse(BaseModel):
    strategy: StrategyResponse = Field(default_factory=StrategyResponse)
    friction_analysis: FrictionAnalysis = Field(default_factory=FrictionAnalysis)
    tradeoff_analysis: List[TradeoffAnalysisItem] = Field(default_factory=list)
    ignored_elements_importance: List[IgnoredElementImportance] = Field(default_factory=list)
    perception: PerceptionSummaryResponse = Field(default_factory=PerceptionSummaryResponse)
    recommendations: List[RecommendationItem] = Field(default_factory=list)
    emotional_drivers: List[EmotionalDriver] = Field(default_factory=list)
    why_this_works: List[str] = Field(default_factory=list)

class RecommendationGenerationResponse(BaseModel):
    emotional_drivers: List[EmotionalDriver] = Field(default_factory=list)
    why_this_works: List[str] = Field(default_factory=list)
    friction_analysis: FrictionAnalysis = Field(default_factory=FrictionAnalysis)
    tradeoff_analysis: List[TradeoffAnalysisItem] = Field(default_factory=list)
    ignored_elements_importance: List[IgnoredElementImportance] = Field(default_factory=list)
    perception: PerceptionSummaryResponse = Field(default_factory=PerceptionSummaryResponse)
    recommendations: List[RecommendationItem] = Field(default_factory=list)

class UnifiedAnalysisResponse(BaseModel):
    first_noticed_elements: List[str] = Field(default_factory=list)
    second_noticed_elements: List[str] = Field(default_factory=list)
    ignored_elements: List[str] = Field(default_factory=list)
    visual_hierarchy: str = "unknown"
    readability_score: str = "medium"
    clutter_assessment: str = "medium"
    memorability_candidates: List[str] = Field(default_factory=list)
    aesthetic_score: str = Field(default="Acceptable")
    aesthetic_explanation: str = Field(default="")
    primary_focal_point: str = "unknown"
    strategy: StrategyResponse = Field(default_factory=StrategyResponse)
    friction_analysis: FrictionAnalysis = Field(default_factory=FrictionAnalysis)
    tradeoff_analysis: List[TradeoffAnalysisItem] = Field(default_factory=list)
    ignored_elements_importance: List[IgnoredElementImportance] = Field(default_factory=list)
    perception: PerceptionSummaryResponse = Field(default_factory=PerceptionSummaryResponse)
    recommendations: List[RecommendationItem] = Field(default_factory=list)
    emotional_drivers: List[EmotionalDriver] = Field(default_factory=list)
    why_this_works: List[str] = Field(default_factory=list)

class PerceptionStrategyResponse(BaseModel):
    first_noticed_elements: List[str] = Field(default_factory=list)
    second_noticed_elements: List[str] = Field(default_factory=list)
    ignored_elements: List[str] = Field(default_factory=list)
    visual_hierarchy: str = "unknown"
    readability_score: str = "medium"
    clutter_assessment: str = "medium"
    memorability_candidates: List[str] = Field(default_factory=list)
    aesthetic_score: str = Field(default="Acceptable")
    aesthetic_explanation: str = Field(default="")
    primary_focal_point: str = "unknown"
    strategy: StrategyResponse = Field(default_factory=StrategyResponse)
    friction_analysis: FrictionAnalysis = Field(default_factory=FrictionAnalysis)
    emotional_drivers: List[EmotionalDriver] = Field(default_factory=list)
    why_this_works: List[str] = Field(default_factory=list)

class RecommendationsOnlyResponse(BaseModel):
    recommendations: List[RecommendationItem] = Field(default_factory=list)
    tradeoff_analysis: List[TradeoffAnalysisItem] = Field(default_factory=list)
    ignored_elements_importance: List[IgnoredElementImportance] = Field(default_factory=list)
    perception: PerceptionSummaryResponse = Field(default_factory=PerceptionSummaryResponse)

class EvidencePackage(BaseModel):
    campaign_objective: Optional[str] = None
    target_platform: Optional[str] = None
    ocr_data: Dict[str, Any] = Field(default_factory=dict)
    saliency_summary: Dict[str, Any] = Field(default_factory=dict)
    memorability_score: float = 0.5
    wcag_results: List[Dict[str, Any]] = Field(default_factory=list)
    perception: Dict[str, Any] = Field(default_factory=dict)
    strategy: Dict[str, Any] = Field(default_factory=dict)
    emotional_drivers: List[Dict[str, Any]] = Field(default_factory=list)
    why_this_works: List[str] = Field(default_factory=list)
    friction_analysis: Dict[str, Any] = Field(default_factory=dict)


# --- Pairwise Comparison Schemas ---

class CreativeSignatureDimensions(BaseModel):
    curiosity: float = Field(default=0.5, ge=0.0, le=1.0)
    brand_salience: float = Field(default=0.5, ge=0.0, le=1.0)
    value_clarity: float = Field(default=0.5, ge=0.0, le=1.0)
    attention_stability: float = Field(default=0.5, ge=0.0, le=1.0)
    memory_reinforcement: float = Field(default=0.5, ge=0.0, le=1.0)
    visual_complexity: float = Field(default=0.5, ge=0.0, le=1.0)
    cognitive_load: float = Field(default=0.5, ge=0.0, le=1.0)
    cta_strength: float = Field(default=0.5, ge=0.0, le=1.0)
    emotional_resonance: float = Field(default=0.5, ge=0.0, le=1.0)

class CreativeSignatureEvidence(BaseModel):
    curiosity: str = ""
    brand_salience: str = ""
    value_clarity: str = ""
    attention_stability: str = ""
    memory_reinforcement: str = ""
    visual_complexity: str = ""
    cognitive_load: str = ""
    cta_strength: str = ""
    emotional_resonance: str = ""

class CreativeSignatureMetadata(BaseModel):
    campaign_objective: str = ""
    campaign_class: str = "unknown"
    brand_familiarity: float = 0.0
    detected_cta_text: str = "none"
    has_logo: bool = False
    detected_brand_name: str = ""

    @field_validator('campaign_class')
    @classmethod
    def validate_campaign_class(cls, v: str) -> str:
        if not isinstance(v, str):
            return 'unknown'
        v_low = v.lower().strip()
        allowed = ['awareness', 'consideration', 'conversion', 'promotional', 'unknown']
        if v_low in allowed:
            return v_low
        for a in allowed:
            if a in v_low:
                return a
        return 'unknown'

    @field_validator('brand_familiarity')
    @classmethod
    def validate_brand_familiarity(cls, v: Any) -> float:
        try:
            val = float(v)
            return max(0.0, min(1.0, val))
        except:
            return 0.0

class CreativeSignatureResponse(BaseModel):
    dimensions: CreativeSignatureDimensions
    evidence: CreativeSignatureEvidence
    metadata: CreativeSignatureMetadata
    confidence: Optional[Dict[str, Optional[str]]] = Field(default=None)

class ComparativeRecommendationItem(BaseModel):
    priority: str = "medium"
    target_dimension: str
    delta: float
    recommendation: str
    rationale: str
    evidence: List[str] = Field(default_factory=list)
    implementation_difficulty: str = "medium"
    expected_impact: str = "medium"
    confidence: str = "AI Opinion"

class ExecutiveActionItem(BaseModel):
    action: str
    expected_impact: str  # "HIGH" | "MEDIUM" | "LOW"
    difficulty: str       # "easy" | "medium" | "hard"
    confidence: str = "AI Opinion"

class PreservedStrength(BaseModel):
    strength: str
    rationale: str

class ComparativeReasoningResponse(BaseModel):
    user_subjective_dimensions: Optional[Dict[str, float]] = Field(default=None)
    benchmark_subjective_dimensions: Optional[Dict[str, float]] = Field(default=None)
    overall_score: int = Field(default=70, ge=0, le=100)
    launch_recommendation: str = Field(default="Revise Before Launch") # "Launch Immediately", "Launch with Minor Improvements", "Revise Before Launch", "Major Redesign Recommended", "Not Comparable"
    executive_verdict: str = Field(default="")
    top_3_actions: List[ExecutiveActionItem] = Field(default_factory=list)
    what_to_preserve: List[PreservedStrength] = Field(default_factory=list)
    is_cross_funnel: bool = Field(default=False)
    cross_funnel_explanation: Optional[str] = Field(default=None)
    cross_funnel_insights: List[str] = Field(default_factory=list)

    # Legacy fields kept for backward compatibility
    overall_assessment: str = ""
    recommendations: List[ComparativeRecommendationItem] = Field(default_factory=list)
    benchmark_strengths: List[str] = Field(default_factory=list)
    user_strengths: List[str] = Field(default_factory=list)

class UnifiedComparisonResponse(BaseModel):
    user_signature: CreativeSignatureResponse
    benchmark_signature: CreativeSignatureResponse
    comparative_reasoning: ComparativeReasoningResponse





