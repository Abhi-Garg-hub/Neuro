from typing import Dict, Any, List

def validate_recommendations(
    reasoning_data: Dict[str, Any],
    perception_data: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Validation Layer (Safety Net).
    Prunes recommendations that violate strategic or visual constraints.
    Strengthened with Rules 4-10.
    """
    raw_recommendations = reasoning_data.get("recommendations", [])
    valid_recommendations = []
    
    strategy = reasoning_data.get("strategy", {})
    cta_required = strategy.get("cta_required", True)
    campaign_type = strategy.get("campaign_type", "").lower()
    
    # Track dominant elements from perception
    first_noticed = [str(x).lower() for x in (perception_data.get("first_noticed_elements") or [])]
    primary_focal = str(perception_data.get("primary_focal_point") or "").lower()
    
    for rec in raw_recommendations:
        priority = rec.get("priority", "").lower()
        if priority == "none":
            valid_recommendations.append(rec)
            continue
            
        rec_text_val = rec.get("recommendation")
        rec_text = rec_text_val.lower() if rec_text_val else ""
        is_valid = True
        # Rule 3d: Typo severity calibration (STEP 3)
        if any(word in rec_text for word in ["typo", "spelling", "misspelling", "misspelled", "delicius", "delicicus", "delicious"]):
            if priority == "high":
                if not any(word in rec_text for word in ["meaning", "significantly", "intent", "misleading"]):
                    rec["priority"] = "medium"
                    priority = "medium"
                    print(f"[Validation] Calibrated typo recommendation priority to medium: {rec_text}")

        # Rule 1: No CTA recommendations if CTA is not strategically required
        if not cta_required:
            if any(k in rec_text for k in ["cta", "call to action", "button", "link button", "hyperlink", "order now", "click here", "buy now", "shop now"]):
                is_valid = False
                print(f"[Validation] Pruned CTA recommendation for non-CTA strategy: {rec_text}")

        # Rule 2: Do not recommend increasing prominence for already dominant elements (top attention ranks)
        is_prominence = any(phrase in rec_text for phrase in ["make larger", "increase size", "more prominent", "improve visibility", "emphasize", "boost prominence", "visual prominence", "focal point", "bring attention"])
        if is_prominence:
            if any(noticed in rec_text for noticed in first_noticed) or (primary_focal and primary_focal in rec_text):
                is_valid = False
                print(f"[Validation] Pruned prominence recommendation for already dominant element: {rec_text}")

        # Rule 3: Improving visibility of ignored elements based on importance categories
        ignored = [str(x).lower() for x in (perception_data.get("ignored_elements") or [])]
        is_improving_visibility = any(phrase in rec_text for phrase in ["visibility", "prominence", "size", "make larger", "emphasize", "highlight", "noticeable"])
        if is_improving_visibility:
            ignored_importance = reasoning_data.get("ignored_elements_importance", [])
            if ignored_importance:
                # Use new Step 4 logic
                for item in ignored_importance:
                    element_name = item.get("element", "").lower()
                    importance = item.get("importance", "").lower()
                    if element_name and (element_name in rec_text or any(word in rec_text for word in element_name.split() if len(word) > 4)):
                        if importance in ["optional_detail", "decorative"]:
                            is_valid = False
                            print(f"[Validation] Pruned visibility recommendation for ignored element '{element_name}' because importance is '{importance}': {rec_text}")
                            break
                        elif importance == "supporting_context":
                            # Check tradeoff risk
                            tradeoffs = reasoning_data.get("tradeoff_analysis", [])
                            matching_tradeoff = None
                            for t in tradeoffs:
                                t_rec = t.get("recommendation", "").lower()
                                if rec_text in t_rec or t_rec in rec_text or any(word in t_rec for word in element_name.split() if len(word) > 4):
                                    matching_tradeoff = t
                                    break
                            if matching_tradeoff:
                                risk = matching_tradeoff.get("risk_of_change", "").lower()
                                if any(r_word in risk for r_word in ["high", "significant", "reduce", "compromise", "lose", "negative", "harm", "risk"]):
                                    is_valid = False
                                    print(f"[Validation] Pruned visibility recommendation for supporting_context ignored element '{element_name}' because tradeoff risk is high: {risk}")
                                    break
            else:
                # Fall back to original rule if ignored_elements_importance is not populated
                mentioned_ignored = [ig for ig in ignored if ig in rec_text or any(word in rec_text for word in ig.split() if len(word) > 4)]
                if mentioned_ignored:
                    success_conds_str = " ".join(strategy.get("success_conditions", [])).lower()
                    objective_str = strategy.get("objective", "").lower()
                    critical = False
                    for ig in mentioned_ignored:
                        if any(k in ig for k in ["brand", "logo", "headline", "cta", "call to action"]):
                            critical = True
                        elif any(word in success_conds_str or word in objective_str for word in ig.split() if len(word) > 3):
                            critical = True
                    if not critical:
                        is_valid = False
                        print(f"[Validation] Pruned visibility recommendation for ignored element '{mentioned_ignored}' since it is not critical to success.")

        # Rule 3b: Readability improvements based solely on OCR failures
        is_readability = any(phrase in rec_text for phrase in ["readability", "legibility", "readable", "ocr", "font size", "text size"])
        if is_readability:
            evidence_str = " ".join(rec.get("evidence", [])).lower()
            if any(x in evidence_str for x in ["ocr failure", "ocr confidence", "paddleocr", "failed to detect", "low confidence"]) and not any(x in evidence_str for x in ["contrast", "clutter", "saliency", "heatmap", "overlap"]):
                is_valid = False
                print(f"[Validation] Pruned readability recommendation based solely on OCR failures: {rec_text}")

        # Rule 3c: Basic generic advice filter
        if any(generic in rec_text for generic in ["be consistent", "know your audience", "use high quality images"]):
            is_valid = False
            print(f"[Validation] Pruned generic marketing advice: {rec_text}")
        
        if is_valid:
            valid_recommendations.append(rec)
            
    # Rule 4: If clutter is high (>70), recommendations should include declutter advice
    clutter_val = str(perception_data.get("clutter_assessment") or "low").lower()
    if clutter_val == "high" or any(x in clutter_val for x in ["high", "heavy"]):
        has_declutter_advice = any("clutter" in (r.get("recommendation") or "").lower() or "simplify" in (r.get("recommendation") or "").lower() or "remove" in (r.get("recommendation") or "").lower() for r in valid_recommendations)
        if not has_declutter_advice:
            valid_recommendations.append({
                "priority": "high",
                "recommendation": "Simplify layout and reduce background clutter.",
                "rationale": "Layout clutter is assessed as high, which increases cognitive load and distracts from key marketing elements.",
                "evidence": ["High clutter assessment from perception engine"]
            })

    # Rule 5: If memorability < 0.3, flag it as a concern
    memorability_score = perception_data.get("memorability_score")
    if memorability_score is not None:
        try:
            m_score = float(memorability_score)
            if m_score < 0.3:
                has_memorability_advice = any("memorable" in (r.get("recommendation") or "").lower() or "memorability" in (r.get("recommendation") or "").lower() or "distinctive" in (r.get("recommendation") or "").lower() for r in valid_recommendations)
                if not has_memorability_advice:
                    valid_recommendations.append({
                        "priority": "medium",
                        "recommendation": "Enhance visual distinctiveness to improve memorability.",
                        "rationale": "Memorability score is below the 0.3 threshold, indicating the layout lacks unique, memorable anchors.",
                        "evidence": ["Low memorability score predicted"]
                    })
        except:
            pass

    # Rule 11: If memorability_source in perception_data indicates heuristic fallback, add warning
    mem_source = perception_data.get("memorability_source") or reasoning_data.get("memorability_source")
    if mem_source == "heuristic" or "ResMem->Heuristic" in perception_data.get("fallbacks", []):
        valid_recommendations.append({
            "priority": "medium",
            "recommendation": "Perform manual recall verification.",
            "rationale": "Visual memorability model ran in fallback heuristic mode due to local engine constraints. Confidence is degraded.",
            "evidence": ["ResMem model offline fallback active"]
        })

    # Rule 12: If Brand Salience is high or CTA Prominence is high, prune increase-prominence recommendations
    layout_metrics = perception_data.get("layout_metrics", {}) or reasoning_data.get("layout_metrics", {}) or {}
    brand_salience = layout_metrics.get("brand_salience") or perception_data.get("brand_salience") or 0.50
    cta_prominence = layout_metrics.get("cta_strength") or layout_metrics.get("cta_score") or perception_data.get("cta_strength") or perception_data.get("cta_score") or 0.50
    
    if isinstance(brand_salience, (int, float)) and brand_salience > 1.0:
        brand_salience = brand_salience / 100.0
    if isinstance(cta_prominence, (int, float)) and cta_prominence > 1.0:
        cta_prominence = cta_prominence / 100.0

    # Issue 7: campaign-class aware limits
    is_awareness = any(x in campaign_type for x in ["awareness", "branding", "brand", "consideration"])
    brand_threshold = 0.80 if is_awareness else 0.50
    cta_threshold = 0.50 if is_awareness else 0.80
    
    # Rule 6: If no headline detected but campaign is conversion/launch, flag missing headline
    if any(x in campaign_type for x in ["conversion", "launch", "lead"]):
        has_headline = len(strategy.get("success_conditions", [])) > 0 or any("headline" in (r.get("recommendation") or "").lower() for r in valid_recommendations)
        if not has_headline:
            valid_recommendations.append({
                "priority": "high",
                "recommendation": "Add a prominent headline to anchor the campaign message.",
                "rationale": "Conversion and launch campaigns require a clear headline to establish immediate context and value proposition.",
                "evidence": ["No headline detected in campaign elements"]
            })

    # Rule 10: If attention_score > 85, don't recommend attention improvements
    attention_score = perception_data.get("attention_score")
    if attention_score is not None:
        try:
            att_score = float(attention_score)
            if att_score > 85:
                filtered_recs = []
                for r in valid_recommendations:
                    r_text_val = r.get("recommendation")
                    r_text = r_text_val.lower() if r_text_val else ""
                    if any(x in r_text for x in ["attention", "focal point", "visual hierarchy", "eye-catching"]):
                        print(f"[Validation] Pruned attention recommendation because attention score is high ({att_score}): {r_text}")
                        continue
                    filtered_recs.append(r)
                valid_recommendations = filtered_recs
        except:
            pass

    # Apply Rule 12 prominence filtering
    filtered_recs = []
    for r in valid_recommendations:
        r_text_val = r.get("recommendation")
        r_text = r_text_val.lower() if r_text_val else ""
        
        if brand_salience > brand_threshold and any(x in r_text for x in ["brand", "logo", "brand salience", "brand visibility"]):
            print(f"[Validation] Pruned brand recommendation because Brand Salience is high ({brand_salience} > {brand_threshold}): {r_text}")
            continue
        if cta_prominence > cta_threshold and any(x in r_text for x in ["cta", "button", "call to action", "cta visibility"]):
            print(f"[Validation] Pruned CTA recommendation because CTA prominence is high ({cta_prominence} > {cta_threshold}): {r_text}")
            continue
            
        filtered_recs.append(r)
    valid_recommendations = filtered_recs

    # Rule 7: Deduplicate recommendations that are semantically similar
    seen_concepts = set()
    unique_recs = []
    for rec in valid_recommendations:
        text_val = rec.get("recommendation")
        text = text_val.lower() if text_val else ""
        concepts = []
        if any(x in text for x in ["cta", "button", "call to action", "action point"]):
            concepts.append("cta")
        if any(x in text for x in ["clutter", "simplify", "declutter", "busy", "distraction"]):
            concepts.append("clutter")
        if any(x in text for x in ["contrast", "readable", "brightness", "color", "accessible"]):
            concepts.append("contrast")
        if any(x in text for x in ["headline", "title", "text size", "copy size"]):
            concepts.append("headline")
            
        is_duplicate = False
        for c in concepts:
            if c in seen_concepts:
                is_duplicate = True
                break
                
        if not is_duplicate:
            for c in concepts:
                seen_concepts.add(c)
            unique_recs.append(rec)
        else:
            print(f"[Validation] Pruned semantically duplicate recommendation: {text}")
            
    valid_recommendations = unique_recs

    # Rule 8: Cap recommendations at 5 maximum
    valid_recommendations = valid_recommendations[:5]

    # Rule 9: (DEPRECATED) Do NOT force a High priority recommendation if none exist.
    # High priority is strictly reserved for objective-blocking issues.

    # Update recommendations in the final data
    validated_data = dict(reasoning_data)
    validated_data["recommendations"] = valid_recommendations
    return validated_data


def validate_comparative_recommendations(
    reasoning_data: Dict[str, Any],
    difference_result: Dict[str, Any],
    user_signature: Dict[str, Any],
    benchmark_signature: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Validation Layer for Pairwise Comparison.
    Prunes and calibrates comparative recommendations.
    """
    comp_status = difference_result.get("compatibility_status", "COMPATIBLE")
    
    # Rule C4: Incompatible Rejection
    if comp_status == "INCOMPATIBLE":
        reason = difference_result.get("compatibility_reason", "Strategic misalignment.")
        return {
            "overall_assessment": f"Comparative recommendations suspended: {reason}",
            "recommendations": [],
            "benchmark_strengths": ["Comparison suspended due to misalignment."],
            "user_strengths": ["Comparison suspended due to misalignment."]
        }

    raw_recs = reasoning_data.get("recommendations", [])
    valid_recs = []
    
    user_dims = user_signature.get("dimensions", {})
    bench_dims = benchmark_signature.get("dimensions", {})
    deltas = difference_result.get("dimensions", {})
    
    higher_is_better = {
        "curiosity", "brand_salience", "value_clarity", "attention_stability",
        "memory_reinforcement", "cta_strength", "emotional_resonance"
    }
    
    seen_dimensions = set()

    for rec in raw_recs:
        target_dim = rec.get("target_dimension", "").lower()
        if not target_dim or target_dim not in deltas:
            continue
            
        dim_data = deltas[target_dim]
        delta_val = dim_data.get("delta", 0.0)
        
        # Rule C6: Deduplicate by dimension
        if target_dim in seen_dimensions:
            print(f"[CompValidation] Pruned duplicate recommendation for dimension: {target_dim}")
            continue
            
        is_valid = True
        
        # Issue 5: Cross-Funnel recommendation pruning
        if comp_status == "CROSS_FUNNEL":
            user_metadata = user_signature.get("metadata", {})
            user_class = user_metadata.get("campaign_class", "unknown").lower()
            
            is_user_conversion = any(x in user_class for x in ["conversion", "promo", "lead", "launch"])
            is_user_awareness = any(x in user_class for x in ["awareness", "brand", "branding"])
            
            if is_user_conversion and target_dim == "curiosity":
                is_valid = False
                print(f"[CompValidation] Pruned curiosity recommendation for Conversion user campaign in CROSS_FUNNEL mode.")
            elif is_user_awareness and target_dim == "cta_strength":
                is_valid = False
                print(f"[CompValidation] Pruned cta_strength recommendation for Awareness user campaign in CROSS_FUNNEL mode.")

        if not is_valid:
            continue

        # Rule C1: Reject if user matches, beats, or doesn't significantly underperform benchmark (threshold 0.15)
        if target_dim in higher_is_better:
            # For higher is better, user significantly underperforms if user < bench by at least 0.15 (delta <= -0.15)
            if delta_val > -0.15:
                is_valid = False
                print(f"[CompValidation] Pruned recommendation for {target_dim} (user delta {delta_val} is above threshold -0.15)")
        elif target_dim == "cognitive_load":
            # For cognitive load, user significantly underperforms if user > bench by at least 0.15 (delta >= 0.15)
            if delta_val < 0.15:
                is_valid = False
                print(f"[CompValidation] Pruned recommendation for cognitive_load (user delta {delta_val} is below threshold 0.15)")
        elif target_dim == "visual_complexity":
            # For visual complexity, user significantly underperforms if user has at least 0.15 more complexity (delta >= 0.15)
            if delta_val < 0.15:
                is_valid = False
                print(f"[CompValidation] Pruned recommendation for visual_complexity (user delta {delta_val} is below threshold 0.15)")
                
        # Rule C3: Evidence Citation
        rec_text = (rec.get("recommendation", "") + " " + rec.get("rationale", "") + " " + " ".join(rec.get("evidence", []))).lower()
        
        # Define allowed synonyms or keywords for each dimension to prevent overly aggressive pruning
        allowed_synonyms = {
            "curiosity": ["curiosity", "curious", "mystery", "intrigue", "loop", "question"],
            "brand_salience": ["brand", "logo", "salience", "prominence", "name", "identity", "mark", "recognition"],
            "value_clarity": ["value", "clarity", "proposition", "message", "clear", "benefit", "headline", "text"],
            "attention_stability": ["attention", "stability", "focal", "focus", "scattered", "dispersed", "path", "gaze", "eye"],
            "memory_reinforcement": ["memory", "reinforcement", "recall", "memorability", "anchor", "metaphor", "distinctive", "remember"],
            "visual_complexity": ["complexity", "visual", "complex", "clutter", "busy", "detail", "edges", "elements"],
            "cognitive_load": ["cognitive", "load", "effort", "parse", "read", "readability", "font", "layout", "understand"],
            "cta_strength": ["cta", "strength", "call to action", "button", "action", "link", "shop", "buy", "join", "sign up", "download"],
            "emotional_resonance": ["emotion", "resonance", "emotional", "trigger", "feeling", "humor", "fear", "visceral", "shock", "disgust"]
        }
        
        has_dimension_ref = (target_dim in rec_text or target_dim.replace("_", " ") in rec_text)
        if not has_dimension_ref:
            keywords = allowed_synonyms.get(target_dim, [])
            if any(kw in rec_text for kw in keywords):
                has_dimension_ref = True
                
        if not has_dimension_ref:
            is_valid = False
            print(f"[CompValidation] Pruned recommendation for {target_dim} because it lacks explicit dimension name or synonym citation in text.")

        # Evidence Grounding Check (Fix 6)
        grounding_keywords = ["hotspot", "density", "contrast", "score", "benchmark", "ocr", "layout", "quadrant", "saliency", "measured", "evidence"]
        has_grounding = any(kw in rec_text for kw in grounding_keywords) or any(char.isdigit() for char in rec_text)
        if not has_grounding:
            is_valid = False
            print(f"[CompValidation] Pruned recommendation for {target_dim} because it lacks numeric or specific visual evidence grounding.")

        # Generic advice filter
        rec_only_text = rec.get("recommendation", "").lower()
        if any(generic in rec_only_text for generic in ["be consistent", "know your audience", "use high quality images"]):
            is_valid = False
            print(f"[CompValidation] Pruned generic recommendation: {rec_only_text}")

        if is_valid:
            seen_dimensions.add(target_dim)
            # Ensure delta is correct based on difference engine ground truth
            rec["delta"] = delta_val
            valid_recs.append(rec)

    # Rule C2: Clutter/Complexity Offset
    user_complexity = user_dims.get("visual_complexity", 0.5)
    bench_complexity = bench_dims.get("visual_complexity", 0.5)
    if user_complexity > bench_complexity + 0.2:
        if "visual_complexity" not in seen_dimensions:
            clutter_rec = {
                "priority": "high",
                "target_dimension": "visual_complexity",
                "delta": round(user_complexity - bench_complexity, 3),
                "recommendation": "Simplify visual elements and reduce layout clutter to match benchmark stability.",
                "rationale": "User creative visual complexity diverges significantly from the benchmark (+0.20), increasing cognitive load.",
                "evidence": ["High clutter and complexity compared to benchmark"],
                "implementation_difficulty": "easy",
                "expected_impact": "high"
            }
            valid_recs.append(clutter_rec)
            seen_dimensions.add("visual_complexity")

    # Rule C5: Sort by delta severity and cap at 5
    # For higher_is_better and visual_complexity/cognitive_load, the worst gaps are:
    # - delta < 0 for higher_is_better (so most negative delta is worst)
    # - delta > 0 for cognitive_load / visual_complexity (so most positive delta is worst)
    # Sorting by absolute delta descending is a good proxy for overall severity.
    valid_recs.sort(key=lambda x: abs(x.get("delta", 0.0)), reverse=True)
    valid_recs = valid_recs[:5]

    validated_data = dict(reasoning_data)
    validated_data["recommendations"] = valid_recs

    # --- Calibrate Overall Score & Launch Recommendation deterministically ---
    # 1. Determine weights based on campaign class (from metadata)
    user_metadata = user_signature.get("metadata", {})
    campaign_class = str(user_metadata.get("campaign_class", "unknown")).lower().strip()
    
    if any(x in campaign_class for x in ["conversion", "promo", "promotional"]):
        weights = {
            "cta_strength": 0.25,
            "value_clarity": 0.25,
            "brand_salience": 0.15,
            "memory_reinforcement": 0.10,
            "attention_stability": 0.10,
            "emotional_resonance": 0.05,
            "curiosity": 0.05,
            "visual_complexity": 0.02, # cost
            "cognitive_load": 0.03      # cost
        }
    elif any(x in campaign_class for x in ["awareness", "brand", "branding"]):
        weights = {
            "brand_salience": 0.25,
            "memory_reinforcement": 0.20,
            "attention_stability": 0.15,
            "value_clarity": 0.15,
            "emotional_resonance": 0.10,
            "curiosity": 0.05,
            "cta_strength": 0.05,
            "visual_complexity": 0.02, # cost
            "cognitive_load": 0.03      # cost
        }
    elif "consideration" in campaign_class:
        weights = {
            "value_clarity": 0.20,
            "brand_salience": 0.15,
            "cta_strength": 0.15,
            "memory_reinforcement": 0.15,
            "attention_stability": 0.10,
            "emotional_resonance": 0.10,
            "curiosity": 0.05,
            "visual_complexity": 0.05, # cost
            "cognitive_load": 0.05      # cost
        }
    else: # Default/unknown weights
        weights = {
            "brand_salience": 0.20,
            "value_clarity": 0.22,
            "cta_strength": 0.15,
            "memory_reinforcement": 0.15,
            "attention_stability": 0.10,
            "emotional_resonance": 0.08,
            "curiosity": 0.04,
            "visual_complexity": 0.03, # cost
            "cognitive_load": 0.03      # cost
        }

    # Helper function to compute raw weighted score
    def _compute_raw_score(dims):
        raw = 0.0
        for dim, w in weights.items():
            val = dims.get(dim)
            if val is None:
                val = 0.5 # default/fallback
            if dim in ["visual_complexity", "cognitive_load"]:
                # Costs: lower is better
                raw += w * (1.0 - val)
            else:
                raw += w * val
        return raw

    user_raw = _compute_raw_score(user_dims)
    
    # Scale from raw range [0.3, 0.7] to standard grade range [50, 100]
    user_calibrated = 50.0 + 125.0 * (user_raw - 0.30)
    user_calibrated = max(0, min(100, int(round(user_calibrated))))
    
    # 2. Deficit Analysis
    severe_deficits = []
    moderate_deficits = []
    
    key_dimensions = {"brand_salience", "cta_strength", "value_clarity"}
    other_positive = {"attention_stability", "memory_reinforcement", "emotional_resonance", "curiosity"}
    cost_dimensions = {"cognitive_load", "visual_complexity"}
    
    for dim, data in deltas.items():
        delta_val = data.get("delta", 0.0)
        
        if dim in key_dimensions:
            if delta_val <= -0.25:
                severe_deficits.append((dim, delta_val))
            elif delta_val <= -0.15:
                moderate_deficits.append((dim, delta_val))
        elif dim in other_positive:
            if delta_val <= -0.35:
                severe_deficits.append((dim, delta_val))
            elif delta_val <= -0.15:
                moderate_deficits.append((dim, delta_val))
        elif dim in cost_dimensions:
            if delta_val >= 0.25:
                severe_deficits.append((dim, delta_val))
            elif delta_val >= 0.15:
                moderate_deficits.append((dim, delta_val))

    # 3. Determine launch recommendation
    has_critical_issue = any(dim in key_dimensions for dim, _ in severe_deficits + moderate_deficits)
    
    if len(severe_deficits) >= 2:
        launch_rec = "Do Not Launch"
    elif len(severe_deficits) == 1 or has_critical_issue or len(moderate_deficits) >= 3:
        launch_rec = "Revise Before Launch"
    elif 1 <= len(moderate_deficits) <= 2:
        launch_rec = "Launch with Minor Improvements"
    else:
        launch_rec = "Launch Immediately"

    # Override reasoning values
    validated_data["overall_score"] = user_calibrated
    validated_data["launch_recommendation"] = launch_rec
    validated_data["scoring_breakdown"] = {
        "campaign_class": campaign_class,
        "raw_weighted_score": round(user_raw, 4),
        "calibrated_score": user_calibrated,
        "severe_deficits": [d[0] for d in severe_deficits],
        "moderate_deficits": [d[0] for d in moderate_deficits]
    }
    
    return validated_data

