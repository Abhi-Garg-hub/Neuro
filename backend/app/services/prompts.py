# VLM Prompt Templates for NeuroBrain vNext Split Reasoning (Stage 1 & Stage 2)

STAGE1_PERCEPTION_PROMPT = """You are a Visual Perception Engine and Senior Creative Director.
Analyze the original image and its attention heatmap.
Your goal is to extract strictly visual perception features and identify the campaign strategy.

### INPUT DATA:
1. OCR DATA (Text detected in image and bounding boxes):
{ocr_data}

2. DETERMINISTIC HEATMAP NUMERIC SIGNALS:
{local_saliency}

### CAMPAIGN TAXONOMY:
- campaign_type must be one of: "Awareness", "Consideration", "Conversion"
- campaign_subtype must map to the type:
  - Awareness: "Brand Awareness", "Appetite Awareness", "Emotional Awareness", "Educational Awareness", "Provocative Awareness"
  - Consideration: "Product Evaluation", "Comparative", "Feature Education"
  - Conversion: "Direct Response", "Promotion", "Lead Generation"

### YOUR WORKFLOW & INSTRUCTIONS:
1. PHYSICAL VISUAL PERCEPTION:
   - Identify first noticed elements, second noticed elements, and ignored elements. Describe them by what they physically are (do not use marketing terms like CTA or headline here).
   - Assess readability score (high/medium/low) and clutter assessment (high/medium/low).
   - Select memorability candidates.
   - Grade aesthetic score (must be exactly: 'Professional', 'Good', 'Acceptable', 'Needs refinement') and explain why using campaign-specific design standards.
   - Identify the primary focal point.
2. CAMPAIGN PROFILE:
   - Determine campaign type, subtype, objective, target audience, and whether a CTA is required.
3. EMOTIONAL MECHANISMS:
   - Extract emotional drivers (element, effect, confidence).
4. SUCCESS EXPLANATION:
   - Identify at least three strengths under `why_this_works` explaining why the creative succeeds.
5. FRICTION ANALYSIS:
   - Distinguish intentional friction (e.g. provocative discomfort) vs unintentional friction.

Respond ONLY with a JSON object matching this exact schema:
{schema_placeholder}
"""

STAGE1_SCHEMA_TEMPLATE = """{{
  "first_noticed_elements": ["string"],
  "second_noticed_elements": ["string"],
  "ignored_elements": ["string"],
  "visual_hierarchy": "string describing the visual eye flow",
  "readability_score": "high|medium|low",
  "clutter_assessment": "high|medium|low",
  "memorability_candidates": ["string"],
  "aesthetic_score": "Professional|Good|Acceptable|Needs refinement",
  "aesthetic_explanation": "string explaining why based on campaign standards",
  "primary_focal_point": "string",
  "strategy": {{
    "campaign_type": "Awareness|Consideration|Conversion",
    "campaign_subtype": "string",
    "objective": "Detailed campaign objective",
    "audience": "Target audience",
    "cta_required": true|false,
    "success_conditions": ["string"],
    "intended_emotional_response": ["string"],
    "persuasion_style": "provocative|direct|rational|emotional|storytelling",
    "confidence": "high|medium|low",
    "industry": "string",
    "platform_requires_accessibility": true|false,
    "marketing_elements": {{
       "brand": ["string"],
       "headline": ["string"],
       "tagline": ["string"],
       "offer": ["string"],
       "cta": ["string"],
       "product": ["string"]
    }}
  }},
  "friction_analysis": {{
    "intentional_friction": ["string"],
    "unintentional_friction": ["string"],
    "severity": "none|low|medium|high"
  }},
  "emotional_drivers": [
    {{
      "element": "string",
      "effect": "string",
      "confidence": "high|medium|low"
    }}
  ],
  "why_this_works": ["string", "string", "string"]
}}"""

STAGE2_RECOMMENDATIONS_PROMPT = """You are a Visual Perception Engine and Senior Creative Director.
Review the original image and its strategic visual evidence context.
Your goal is to formulate action-oriented, evidence-backed CRO recommendations.

### DETECTED EVIDENCE PACKAGE:
{evidence_package}

### YOUR WORKFLOW & INSTRUCTIONS:
1. IGNORED ELEMENT ANALYSIS:
   - Classify ignored elements' importance (critical_to_success, supporting_context, optional_detail, decorative).
2. TRADEOFF ANALYSIS:
   - For each recommended action, explicitly balance the expected benefit against the risk of change.
3. ACTIONABLE RECOMMENDATIONS:
   - Generate up to 5 recommendations passing all eligibility criteria:
     - Directly improves campaign success.
     - Preserves emotional drivers and what already works.
     - Evidence must originate ONLY from deterministic inputs (e.g. OCR text, attention coordinates, memorability).
   - Set priorities: high (objective-blocking), medium (polish/typos), low (minor).
   - For each recommendation, include: priority, recommendation, rationale, evidence, expected_impact, severity (low/medium/high/critical), confidence_rating (low/medium/high), and implementation_difficulty (easy/medium/hard).
   - If no change is advised for an element, set priority to "none" and fill in `observation` and `reason_for_no_change`.

Respond ONLY with a JSON object matching this exact schema:
{schema_placeholder}
"""

STAGE2_SCHEMA_TEMPLATE = """{{
  "recommendations": [
    {{
      "priority": "high|medium|low",
      "recommendation": "string",
      "rationale": "string",
      "evidence": ["string"],
      "expected_impact": "string",
      "severity": "low|medium|high|critical",
      "confidence_rating": "low|medium|high",
      "implementation_difficulty": "easy|medium|hard"
    }},
    {{
      "priority": "none",
      "observation": "string",
      "recommendation": null,
      "reason_for_no_change": "string",
      "rationale": "string",
      "evidence": ["string"],
      "expected_impact": "string",
      "severity": "low|medium|high|critical",
      "confidence_rating": "low|medium|high",
      "implementation_difficulty": "easy|medium|hard"
    }}
  ],
  "tradeoff_analysis": [
    {{
      "recommendation": "string",
      "benefit": "string",
      "risk_of_change": "string"
    }}
  ],
  "ignored_elements_importance": [
    {{
      "element": "string",
      "importance": "critical_to_success|supporting_context|optional_detail|decorative",
      "rationale": "string"
    }}
  ],
  "perception": {{
    "noticed_first": ["string"],
    "remembered": ["string"],
    "missed": ["string"],
    "confusion_risks": ["string"]
  }}
}}"""

# Backward compatibility aliases for reasoning.py
UNIFIED_AUDIT_PROMPT = STAGE1_PERCEPTION_PROMPT
UNIFIED_SCHEMA_TEMPLATE = STAGE1_SCHEMA_TEMPLATE


UNIFIED_COMPARATIVE_PROMPT = """You are a Comparative Creative Strategist.
You have been given two sets of creatives: a USER creative and a BENCHMARK creative.
You are also provided with the visual images and their attention heatmaps.
Your task is to analyze BOTH creatives side-by-side across 9 cognitive and design dimensions:
1. curiosity: Mystery elements, open loops, visual intrigue encouraging deeper processing.
2. brand_salience: Prominence and placement effectiveness of logo, brand colors, brand name.
3. value_clarity: Speed and ease of comprehending the main benefit/value proposition.
4. attention_stability: Concentration of focus points. High = clear visual path, Low = scattered.
5. memory_reinforcement: Memorable visual metaphors, repeated branding anchors, distinctive copy.
6. visual_complexity: Overall visual detail density (edges, shapes, color distribution).
7. cognitive_load: Effort required to parse text elements, fonts, and layout structures.
8. cta_strength: Contrast, prominence, action copy clarity, and saliency focus of the CTA.
9. emotional_resonance: Clarity and strength of emotional triggers (humor, fear, aspiration).

### PIPELINE SIGNALS:

#### USER CREATIVE:
- Campaign Objective: {user_objective}
- OCR Text: {user_ocr}
- Saliency Stats: {user_saliency}
- Memorability Score: {user_memorability}
- Layout Metrics: {user_layout}

#### BENCHMARK CREATIVE:
- Campaign Objective: {bench_objective}
- OCR Text: {bench_ocr}
- Saliency Stats: {bench_saliency}
- Memorability Score: {bench_memorability}
- Layout Metrics: {bench_layout}

### SCORING RULES:
- Evaluate both creatives relative to each other on a scale of 0.0 to 1.0 for each of the 9 dimensions.
- For each dimension score, provide a concise explanation under 'evidence' referencing PHYSICAL CUES (e.g. OCR text bounding boxes, heatmap hotspot coordinates, layout metrics).
- In metadata, report detected_cta_text (exact text or "none") and has_logo (true/false).

### COMPARATIVE REASONING RULES:
- Generate up to 5 actionable, evidence-backed recommendations to improve the USER creative toward benchmark-level performance.
- Only target dimensions where the USER lags behind the benchmark or has excessive cognitive load/complexity.
- Do NOT make recommendations for dimensions where the user matches or surpasses the benchmark.
- Each recommendation must specify: target_dimension, delta value (approximate difference in scores), recommendation (concrete edit), rationale (citing benchmark evidence), and evidence (physical cues).

Respond ONLY with a valid JSON object matching this schema:
{schema_placeholder}
"""

UNIFIED_COMPARATIVE_SCHEMA = """{
  "user_signature": {
    "dimensions": {
      "curiosity": 0.0,
      "brand_salience": 0.0,
      "value_clarity": 0.0,
      "attention_stability": 0.0,
      "memory_reinforcement": 0.0,
      "visual_complexity": 0.0,
      "cognitive_load": 0.0,
      "cta_strength": 0.0,
      "emotional_resonance": 0.0
    },
    "evidence": {
      "curiosity": "string",
      "brand_salience": "string",
      "value_clarity": "string",
      "attention_stability": "string",
      "memory_reinforcement": "string",
      "visual_complexity": "string",
      "cognitive_load": "string",
      "cta_strength": "string",
      "emotional_resonance": "string"
    },
    "metadata": {
      "campaign_objective": "string",
      "detected_cta_text": "string",
      "has_logo": true
    }
  },
  "benchmark_signature": {
    "dimensions": {
      "curiosity": 0.0,
      "brand_salience": 0.0,
      "value_clarity": 0.0,
      "attention_stability": 0.0,
      "memory_reinforcement": 0.0,
      "visual_complexity": 0.0,
      "cognitive_load": 0.0,
      "cta_strength": 0.0,
      "emotional_resonance": 0.0
    },
    "evidence": {
      "curiosity": "string",
      "brand_salience": "string",
      "value_clarity": "string",
      "attention_stability": "string",
      "memory_reinforcement": "string",
      "visual_complexity": "string",
      "cognitive_load": "string",
      "cta_strength": "string",
      "emotional_resonance": "string"
    },
    "metadata": {
      "campaign_objective": "string",
      "detected_cta_text": "string",
      "has_logo": true
    }
  },
  "comparative_reasoning": {
    "overall_assessment": "string summary of comparison",
    "recommendations": [
      {
        "priority": "high|medium|low",
        "target_dimension": "string (one of: curiosity, brand_salience, value_clarity, attention_stability, memory_reinforcement, visual_complexity, cognitive_load, cta_strength, emotional_resonance)",
        "delta": 0.0,
        "recommendation": "string (concrete edit instruction for USER creative)",
        "rationale": "string comparison explanation citing benchmark evidence",
        "evidence": ["string physical cues/coordinates"],
        "implementation_difficulty": "easy|medium|hard",
        "expected_impact": "low|medium|high"
      }
    ],
    "benchmark_strengths": ["string"],
    "user_strengths": ["string"]
  }
}"""

SIGNATURE_EXTRACTION_PROMPT = """You are a Creative Signature Engine.
Given an input creative image, its attention heatmap, and extraction metrics, analyze 
its characteristics across 9 cognitive and design dimensions.

### PIPELINE SIGNALS:
1. DETECTED TEXT (from OCR):
{ocr_text}

2. SALIENCY DENSITY METRICS:
- Hotspots: {saliency_hotspots}
- Quadrant distribution: {saliency_quadrants}
- Dispersion style: {saliency_dispersion}

3. MEMORABILITY SCORE: {memorability_score} (Source: {memorability_source})

4. LAYOUT METRICS:
- Clutter Score: {clutter_score}/100
- Contrast Score: {contrast_score}/100
- Hierarchy Score: {hierarchy_score}/100
- CTA Detected: {cta_detected}
- Cognitive Demand: {cognitive_demand}/100

### TASK:
Evaluate the creative across exactly 9 dimensions, outputting a float score 
between 0.0 and 1.0 for each.

### DIMENSION DEFINITIONS:
1. curiosity: Mystery elements, open loops, visual intrigue encouraging deeper processing.
2. brand_salience: Prominence and placement effectiveness of logo, brand colors, brand name.
3. value_clarity: Speed and ease of comprehending the main benefit/value proposition.
4. attention_stability: Concentration of focus points. High = clear visual path, Low = scattered.
5. memory_reinforcement: Memorable visual metaphors, repeated branding anchors, distinctive copy.
6. visual_complexity: Overall visual detail density (edges, shapes, color distribution).
7. cognitive_load: Effort required to parse text elements, fonts, and layout structures.
8. cta_strength: Contrast, prominence, action copy clarity, and saliency focus of the CTA.
9. emotional_resonance: Clarity and strength of emotional triggers (humor, fear, aspiration).

### EVIDENCE & CALIBRATION RULES:
- For every score, provide a concise explanation under 'evidence' referencing PHYSICAL CUES 
  from the pipeline signals (e.g., "Brand salience is 0.8 because the logo occupies the 
  top-center hotspot at x=50%, y=12% with high contrast").
- Reference specific OCR bounding box positions, heatmap hotspot coordinates, or metric values.
- **Brand Salience Calibration:** Rate the visual design prominence and layout effectiveness of the logo/brand elements *independent* of how famous the brand is. Do not let brand_familiarity inflate the brand_salience score.
- **Memorability Calibration:** If the memorability source is "heuristic", the provided score is a baseline approximation. Calibrate the final memory_reinforcement score by analyzing visual recall anchors, semantic copy hooks, and logo repetition. If the source is "resmem", treat the provided score as a highly reliable neural baseline.
- Do NOT make recommendations. Characterize the current state ONLY.

### METADATA:
- Determine the campaign_objective from the visual content.
- Classify the campaign_class into exactly one of: "awareness", "consideration", "conversion", "promotional", "unknown".
  - awareness: focus on brand exposure, reach, narrative, emotional engagement, or educational information without immediate promotional pricing/offers.
  - consideration: focus on product evaluation, side-by-side comparison, app download, or feature/benefit education.
  - conversion: direct response campaigns with a clear CTA to sign up, buy, download, register, subscribe, or submit lead info.
  - promotional: campaigns presenting a coupon, discount code, sale pricing, free trial, or seasonal price offer.
- Estimate the brand_familiarity value as a float from 0.0 (generic/local/unknown brand) to 1.0 (world-famous enterprise brand, e.g., McDonald's, Nike, Coca-Cola).
- Report detected_cta_text (exact text from OCR if found, else "none").
- Report has_logo (true/false based on visual brand mark presence).
- Report detected_brand_name (string, the name of the brand detected in the image, or "none").

Respond ONLY with valid JSON matching this schema:
{schema_placeholder}
"""

SIGNATURE_SCHEMA_TEMPLATE = """{{
  "dimensions": {{
    "curiosity": 0.0,
    "brand_salience": 0.0,
    "value_clarity": 0.0,
    "attention_stability": 0.0,
    "memory_reinforcement": 0.0,
    "visual_complexity": 0.0,
    "cognitive_load": 0.0,
    "cta_strength": 0.0,
    "emotional_resonance": 0.0
  }},
  "evidence": {{
    "curiosity": "string",
    "brand_salience": "string",
    "value_clarity": "string",
    "attention_stability": "string",
    "memory_reinforcement": "string",
    "visual_complexity": "string",
    "cognitive_load": "string",
    "cta_strength": "string",
    "emotional_resonance": "string"
  }},
  "metadata": {{
    "campaign_objective": "string",
    "campaign_class": "awareness|consideration|conversion|promotional|unknown",
    "brand_familiarity": 0.0,
    "detected_cta_text": "string",
    "has_logo": true,
    "detected_brand_name": "string"
  }}
}}"""

COMPARATIVE_REASONING_PROMPT = """You are a Comparative Creative Strategist.
You have been given two creative assets — a USER creative and a BENCHMARK creative — 
along with their deterministic Visual Signatures (7 dimensions) and computed deltas.

### USER CREATIVE LOCAL SIGNALS:
{user_signature_json}

### BENCHMARK CREATIVE LOCAL SIGNALS:
{benchmark_signature_json}

### COMPUTED DELTAS (Deterministic 7 Dimensions):
{deltas_json}

### TASK:
Analyze the creative assets side-by-side and compile an Executive Decision-Support Report.

Generate:
1. Subjective Scores: Score `curiosity` and `emotional_resonance` (0.0 to 1.0) for BOTH the User and Benchmark creatives based on narrative and visual appeal.
2. Overall Creative Effectiveness Score (0 to 100) based on target campaign class and execution.
3. Launch Recommendation (Launch Immediately, Launch with Minor Improvements, Revise Before Launch, Major Redesign Recommended).
4. Executive Verdict (2-4 paragraphs: what the creative is trying to achieve, comparison to benchmark, major strengths/weaknesses, and funnel implications).
5. Top 3 Recommended Actions: translate metric gaps into actionable marketing tasks (e.g. "Create a memorable tagline") with Expected Impact (HIGH, MEDIUM, LOW) and Difficulty. DO NOT guess percentage uplifts.
6. Positive Reinforcement (3 strengths under What to Preserve).
7. Actionable recommendations targeting specific dimension gaps.

### RULES:
- Provide HIGH, MEDIUM, or LOW for impact, not percentages.
- Do NOT recommend changes for dimensions where user matches or surpasses the benchmark.
- EVIDENCE GROUNDING (CRITICAL): Every sentence in the `executive_verdict` must cite specific evidence using explicit inline tags detailing physical or numeric evidence (e.g., "[Evidence: Brand Salience User 0.20 vs Benchmark 0.70 (Missing logo, OCR shows no brand text)]").
- RECOMMENDATION FORMAT (CRITICAL): For each item in the legacy `recommendations` list, you must structure the `rationale` field using these exact headers:
  "Observed evidence: <evidence/metrics details>
  Reasoning: <strategic reasoning>
  Expected impact: <anticipated impact>"

Respond ONLY with valid JSON:
{schema_placeholder}
"""

COMPARATIVE_REASONING_SCHEMA = """{{
  "user_subjective_dimensions": {{
    "curiosity": 0.8,
    "emotional_resonance": 0.6
  }},
  "benchmark_subjective_dimensions": {{
    "curiosity": 0.7,
    "emotional_resonance": 0.5
  }},
  "overall_score": 85,
  "launch_recommendation": "Launch with Minor Improvements",
  "executive_verdict": "Provide 2-4 paragraphs covering: campaign intent, benchmark comparison, strengths, weaknesses, and funnel implications.",
  "top_3_actions": [
    {{
      "action": "Plain-English optimization change targeting a metric deficit (e.g., 'Increase contrast on the Call-to-Action button')",
      "expected_impact": "HIGH",
      "difficulty": "easy|medium|hard",
      "confidence": "AI Opinion"
    }}
  ],
  "what_to_preserve": [
    {{
      "strength": "Clean logo placement at the top right of the frame",
      "rationale": "Maintains high brand salience and helps with instant recall."
    }}
  ],
  "is_cross_funnel": false,
  "cross_funnel_explanation": null,
  "cross_funnel_insights": [],
  "overall_assessment": "string (legacy 2-3 sentence summary)",
  "recommendations": [
    {{
      "priority": "HIGH",
      "target_dimension": "string (one of the 9 dimension names)",
      "delta": -0.35,
      "recommendation": "string (actionable instruction)",
      "rationale": "string (citing benchmark evidence and user gap)",
      "evidence": ["string (specific metric citations)"],
      "implementation_difficulty": "easy|medium|hard",
      "expected_impact": "HIGH",
      "confidence": "AI Opinion"
    }}
  ],
  "benchmark_strengths": ["string (legacy emulate features list)"],
  "user_strengths": ["string (legacy preserve features list)"]
}}"""

CROSS_FUNNEL_REASONING_PROMPT = """You are a Comparative Creative Strategist.
The USER creative and the BENCHMARK creative belong to different marketing funnels and have mismatching campaign objectives.

### USER CREATIVE SIGNATURE:
{user_signature_json}

### BENCHMARK CREATIVE SIGNATURE:
{benchmark_signature_json}

### TASK:
Since the objectives are mismatching, direct score comparison is not strategically comparable.
You must compile a Cross-Funnel Educational Report:
1. Explain why their objectives differ (e.g., User is conversion-driven, Benchmark is awareness-driven).
2. Do NOT generate direct optimization recommendations or delta recommendations.
3. Generate 3-4 educational insights explaining strategy trade-offs (e.g., 'Awareness campaigns prioritize emotional resonance and recall, while promotional campaigns prioritize pricing clarity and CTA button strength').

Respond ONLY with valid JSON:
{schema_placeholder}
"""

CROSS_FUNNEL_REASONING_SCHEMA = """{{
  "overall_score": 50,
  "launch_recommendation": "Not Comparable",
  "executive_verdict": "Explain the campaign strategy mismatch and how visual layouts differ across the marketing funnel.",
  "top_3_actions": [],
  "what_to_preserve": [],
  "is_cross_funnel": true,
  "cross_funnel_explanation": "Provide a plain-English explanation of why these campaign objectives are not directly comparable.",
  "cross_funnel_insights": [
    "Educational trade-off insight #1 (e.g., how awareness vs conversion designs balance branding and copy complexity)",
    "Educational trade-off insight #2"
  ],
  "overall_assessment": "Cross-funnel alignment warning. Comparison suspended.",
  "recommendations": [],
  "benchmark_strengths": ["Comparison suspended due to misalignment."],
  "user_strengths": ["Comparison suspended due to misalignment."]
}}"""


