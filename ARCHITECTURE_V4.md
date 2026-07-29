# NeuroBrain V3 Rebuild - Architecture & Migration Plan

## 1. Deletion Plan
The following components and logic paths will be permanently removed to align with the new architecture:
- `scripts/florence_service.py` - Florence provides no meaningful value and is removed.
- `backend/app/services/qwen.py` - No local VLMs are allowed (only Gemini and OpenRouter).
- `backend/app/services/gemini.py` - The existing VLM wrapper will be completely rewritten to support provider swapping (Gemini/OpenRouter) and separated into specific layered services.
- **Regex/Rule-Based Classification Paths:** Current logic in `worker.py` and `gemini.py` that maps OCR directly to marketing categories (e.g. `cat == 'cta'` forcing a classification based on OCR bounding boxes) will be eliminated.
- **Direct Metric-to-Recommendation Paths:** Logic where metrics are passed directly to the VLM to generate recommendations without marketing context (currently in `worker.py` Phase 4) will be removed. Metrics will act as *evidence* only.
- **OCR-Dependent Reasoning Paths:** OCR will be isolated to text extraction only. The VLM will no longer be strictly constrained to classify only what the OCR provides.

## 2. Migration Plan
1. **VLM Abstraction (`backend/app/services/vlm_provider.py`)**: Implement an interface supporting both `GEMINI_API_KEY` and `OPENROUTER_API_KEY`.
2. **Perception Service (`backend/app/services/perception.py`)**: Extract raw visual properties (hierarchy, clutter, readability, first/second noticed elements) without marketing labels.
3. **Marketing Intelligence Service (`backend/app/services/marketing.py`)**: Analyze the image, OCR, attention, and perception data to classify the *Campaign Type*, define *Marketing Elements*, and evaluate *Message Hierarchy* and *Confusion Points*.
4. **Reasoning Service (`backend/app/services/reasoning.py`)**: Synthesize all upstream layers into a structured insight report (What users notice, remember, miss) with evidence-backed recommendations.
5. **Validation Service (`backend/app/services/validation.py`)**: Implement deterministic rules (e.g., "Awareness campaigns don't require CTAs") to prune hallucinated or contradicting recommendations.
6. **Worker Orchestration (`backend/app/tasks/worker.py`)**: Update the CELERY pipeline to orchestrate the new layers in sequence.

## 3. Architecture & Service Diagram
```
[ Input Image ]
      │
      ├──> Image Processing Layer (Resize, Normalize)
      │
      ├──> [Parallel] OCR Layer (PaddleOCR) --------> (Structured Text + BBoxes)
      │
      ├──> [Parallel] Attention Layer (DeepGaze) ---> (Heatmaps, Density)
      │
      v
[ Perception Layer ] (VLM)
      │   Input: Image, Heatmap
      │   Output: Noticed Elements, Visual Hierarchy, Clutter, Prominence
      v
[ Marketing Intelligence Layer ] (VLM)
      │   Input: Image, OCR Data, Attention Data, Perception Data
      │   Output: Campaign Type, Marketing Elements (Headline, CTA, Brand), Recall Risks
      v
[ Reasoning Layer ] (VLM)
      │   Input: All Previous Data
      │   Output: Raw Insights, Raw Recommendations (with Evidence)
      v
[ Validation Layer ] (Deterministic Python Rules)
      │   Input: Raw Recommendations, Marketing Intel, Perception Data
      │   Output: Filtered & Verified Final Recommendations
      v
[ Final Review Output ]
```

## 4. Data Contracts & JSON Schemas

### Perception JSON Schema
```json
{
  "first_noticed_elements": ["string"],
  "second_noticed_elements": ["string"],
  "ignored_elements": ["string"],
  "visual_hierarchy": "string (description)",
  "readability_score": "high|medium|low",
  "clutter_assessment": "high|medium|low",
  "memorability_candidates": ["string"]
}
```

### Marketing Intelligence JSON Schema
```json
{
  "campaign_type": "awareness|branding|consideration|conversion|launch|retention",
  "marketing_elements": {
    "brand": ["string"],
    "headline": ["string"],
    "tagline": ["string"],
    "offer": ["string"],
    "cta": ["string"],
    "product": ["string"],
    "price": ["string"],
    "promotion": ["string"],
    "social_proof": ["string"],
    "legal": ["string"]
  },
  "message_hierarchy": {
    "primary_message": "string",
    "secondary_message": "string",
    "supporting_messages": ["string"]
  },
  "potential_confusion_points": ["string"],
  "recall_risks": ["string"],
  "communication_effectiveness": "high|medium|low"
}
```

### Reasoning / Final Output JSON Schema
```json
{
  "what_users_notice_first": ["string"],
  "what_users_remember": ["string"],
  "what_users_miss": ["string"],
  "confusion_risks": ["string"],
  "communication_effectiveness": "string",
  "recommendations": [
    {
      "recommendation": "string",
      "evidence": "string (citing specific perception/marketing data)"
    }
  ],
  "supporting_evidence": "string"
}
```