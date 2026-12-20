"""Feature 1 — Independent Investment Fear Detection service.

Identifies why first-time investors hesitate to invest using Gemini structured output
(with deterministic multi-source fallback), connects concerns to reviewed educational
activities and simulations, builds safe chatbot UI components, and persists records
to Supabase PostgreSQL (public.investment_fears) when authenticated.

Behavioural-finance guardrails:
- Never diagnoses psychological/medical conditions.
- Never assumes a preference for traditional savings (FD/gold) is irrational.
- Always acknowledges that market-linked investments can lose value.
- Treats model confidence strictly as an uncalibrated estimate.
- No custom ML, RAG, or vector databases.
"""

from collections import Counter
import re
from typing import Any
from app.ai.gemini_client import GeminiClient, get_gemini_client
from app.core.data_loader import load_json_dataset
from app.core.safety_rules import (
    STANDARD_DISCLAIMERS,
    check_no_sensitive_credentials,
    sanitize_educational_text,
)
from app.database.repositories import (
    AssessmentRepository,
    ConversationRepository,
    FearRepository,
    FinancialProfileRepository,
    MessageRepository,
    ProfileRepository,
)
from app.database.repositories.fear_repository import db_to_canonical_fear
from app.schemas.chat import validate_safe_components
from app.schemas.common import FeatureResponse, build_response
from app.schemas.fear import FearDetectRequest, FearStructuredAIOutput

FEAR_SYSTEM_INSTRUCTION = (
    "You are NiveshSetu AI's Investment Fear Detection specialist — a calm, empathetic "
    "behavioural-finance educator for first-time Indian investors, salaried employees, "
    "freelancers, gig workers, small merchants, and traditional FD/gold savers.\n"
    "Strict rules:\n"
    "1) NEVER diagnose psychological or medical conditions (do NOT use terms like 'phobia', "
    "'anxiety disorder', 'clinical', 'trauma', or 'irrational fear').\n"
    "2) NEVER assume or imply that preferring FD, gold, or traditional savings is irrational. "
    "Respect capital-preservation instincts warmly.\n"
    "3) Be honest that market-linked investments (mutual funds, equity) CAN lose value, especially "
    "in the short term. NEVER promise or imply guaranteed returns.\n"
    "4) NEVER recommend specific stocks, mutual fund schemes, crypto, or securities to buy or sell.\n"
    "5) Ground supporting_evidence strictly in the user's message and provided authorised context.\n"
    "6) Treat confidence_estimate (0..1) strictly as an uncalibrated AI model estimate.\n"
    "7) If the user's concern is broad or unclear (e.g., general fear of mutual funds without naming "
    "what worries them), set is_concern_broad_or_unclear=true, ask what specifically concerns them, "
    "and offer a hypothetical market crash simulation (no real money involved).\n"
    "8) Write supporting_explanation and suggested_followup_questions in the requested preferred_language."
)

_SIMULATION_CATALOG: dict[str, dict[str, str]] = {
    "panic_simulator": {
        "title": "Investment Panic Simulator",
        "description": "Experience a hypothetical market crash and recovery math without risking real money.",
        "target_endpoint": "/api/panic/simulate",
        "button_label": "Try Market Crash Simulation",
    },
    "parallel_lives": {
        "title": "Parallel Financial Lives Simulator",
        "description": "Compare Cash, FD, Gold, and diversified Mutual Funds side by side after inflation.",
        "target_endpoint": "/api/parallel/compare",
        "button_label": "Compare FD vs Gold vs Mutual Fund",
    },
    "scam_awareness": {
        "title": "Investment Scam Awareness",
        "description": "Practice identifying red flags, phishing prompts, and unregulated return claims.",
        "target_endpoint": "/api/scam/scenarios",
        "button_label": "Practice Scam Awareness",
    },
    "financial_readiness": {
        "title": "Financial Readiness Engine",
        "description": "Check your emergency fund coverage, savings ratio, and investment readiness score.",
        "target_endpoint": "/api/dashboards/readiness",
        "button_label": "Check Financial Readiness",
    },
    "emergency_simulator": {
        "title": "Financial Emergency Simulator",
        "description": "Test how your cash buffer handles job loss, medical costs, or income drops.",
        "target_endpoint": "/api/emergency/simulate",
        "button_label": "Simulate an Emergency",
    },
    "adaptive_sip": {
        "title": "Adaptive SIP Engine",
        "description": "Explore income-aware virtual contributions designed for variable or irregular cashflow.",
        "target_endpoint": "/api/dashboards/adaptive-sip",
        "button_label": "Explore Adaptive SIP",
    },
    "financial_education": {
        "title": "Personalised Financial Education",
        "description": "Read plain-language, jargon-free lessons tailored to your level and language.",
        "target_endpoint": "/api/education/topics",
        "button_label": "Browse Plain-Language Lessons",
    },
    "adaptive_learning": {
        "title": "Adaptive Learning Journey",
        "description": "Follow a step-by-step roadmap built around your knowledge gaps and concerns.",
        "target_endpoint": "/api/learning/path",
        "button_label": "Build Learning Journey",
    },
    "life_decision": {
        "title": "Life Decision Simulator",
        "description": "Walk through 12 virtual months practicing calm, balanced money decisions.",
        "target_endpoint": "/api/life/start",
        "button_label": "Start Life Simulator",
    },
    "goal_planning": {
        "title": "Goal Planning Simulator",
        "description": "Map inflation-adjusted savings targets and monthly contribution options.",
        "target_endpoint": "/api/goals/simulate",
        "button_label": "Simulate a Goal",
    },
    "financial_insights": {
        "title": "Personalised Financial Insights",
        "description": "Inspect spending patterns and virtual round-up potential safely.",
        "target_endpoint": "/api/dashboards/analytics",
        "button_label": "View Spending Insights",
    },
}

_NON_DIAGNOSTIC_REPLACEMENTS = [
    (re.compile(r"\banxiety\s+disorder\b", re.IGNORECASE), "understandable hesitation"),
    (re.compile(r"\bfinancial\s+phobia\b", re.IGNORECASE), "financial hesitation"),
    (re.compile(r"\bphobia\b", re.IGNORECASE), "strong caution"),
    (re.compile(r"\bclinical\s+depression\b", re.IGNORECASE), "discouragement"),
    (re.compile(r"\birrational\s+fear\b", re.IGNORECASE), "understandable caution"),
    (re.compile(r"\birrational\b", re.IGNORECASE), "cautious"),
]

_SPECIFIC_DETAIL_MARKERS = (
    "crash", "20%", "30%", "50%", "scam", "fraud", "otp", "phishing", "ponzi",
    "freelance", "gig", "kirana", "commission", "lock", "withdraw", "emergency",
    "hospital", "medical", "past loss", "chit fund", "nav", "cagr", "expense ratio",
    "fd ", "fixed deposit", "gold", "sona", "inflation", "salary ", "emi",
)

_HINGLISH_MARKERS = (
    "mujhe", "mera", "meri", "darr", "lagta", "paisa", "nahi", "kaise", "hai",
    "mein", "kya", "kyun", "samajh", "nuksan", "doob", "sona", "bachat",
)


def _get_fear_catalog() -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in load_json_dataset("fear_categories.json")}


def _get_lessons_by_id() -> dict[str, dict[str, Any]]:
    return {l["lesson_id"]: l for l in load_json_dataset("financial_lessons.json")}


def _is_hinglish_or_hindi(text: str, preferred_language: str) -> bool:
    if preferred_language.lower() in ("hinglish", "hi"):
        return True
    low = (text or "").lower()
    if any("\u0900" <= ch <= "\u097f" for ch in low):
        return True
    hits = sum(1 for tok in _HINGLISH_MARKERS if re.search(rf"\b{tok}\b", low))
    return hits >= 2


def _sanitize_behavioural_text(text: str) -> tuple[str, list[str]]:
    cleaned, warnings = sanitize_educational_text(text)
    for pattern, replacement in _NON_DIAGNOSTIC_REPLACEMENTS:
        if pattern.search(cleaned):
            cleaned = pattern.sub(replacement, cleaned)
            warnings.append(
                "Adjusted phrasing to keep guidance respectful and non-diagnostic."
            )
    return cleaned, list(dict.fromkeys(warnings))


def _is_broad_concern(user_input: str) -> bool:
    low = (user_input or "").strip().lower()
    if len(low.split()) <= 14:
        has_specific = any(marker in low for marker in _SPECIFIC_DETAIL_MARKERS)
        if not has_specific:
            return True
    return False


def _extract_supporting_evidence(
    user_input: str,
    *,
    onboarding_answers: dict[str, Any] | None = None,
    assessment_results: dict[str, Any] | None = None,
    financial_profile: dict[str, Any] | None = None,
    previous_fears: list[dict[str, Any]] | None = None,
    recent_messages: list[str] | None = None,
) -> list[str]:
    evidence: list[str] = []
    snippet = " ".join((user_input or "").strip().split())
    if snippet:
        evidence.append(f'User message: "{snippet[:140]}"')

    if onboarding_answers:
        for key in ("income_type", "savings_preference", "current_savings_preference", "past_loss", "experience_level"):
            val = onboarding_answers.get(key)
            if val not in (None, "", []):
                evidence.append(f"Onboarding {key}: {val}")

    if assessment_results:
        score = assessment_results.get("literacy_score") or assessment_results.get("score")
        weak = assessment_results.get("weak_topics") or assessment_results.get("knowledge_gaps")
        if score is not None:
            evidence.append(f"Assessment literacy score: {score}%")
        if weak:
            evidence.append(f"Assessment weak topics: {', '.join(map(str, weak[:4]))}")

    if financial_profile:
        inc = financial_profile.get("monthly_income")
        ef = financial_profile.get("emergency_fund")
        inc_type = financial_profile.get("income_type")
        if inc_type:
            evidence.append(f"Authorised profile income type: {inc_type}")
        if inc is not None and ef is not None:
            evidence.append(f"Authorised profile context: income INR {inc}, emergency fund INR {ef}")

    if previous_fears:
        prior_labels = [
            str(pf.get("primary_fear") or pf.get("primary_fear_label") or "").strip()
            for pf in previous_fears[:2]
            if isinstance(pf, dict)
        ]
        prior_labels = [p for p in prior_labels if p]
        if prior_labels:
            evidence.append(f"Prior fear history includes: {', '.join(prior_labels)}")

    if recent_messages:
        evidence.append(f"Reviewed {len(recent_messages)} recent message(s) from the owned conversation.")

    return evidence[:6]


def _build_default_explanation(
    primary_fear: str,
    meta: dict[str, Any],
    *,
    preferred_language: str,
    user_input: str,
    is_broad: bool,
) -> str:
    use_hinglish = _is_hinglish_or_hindi(user_input, preferred_language)
    if primary_fear in ("fear_of_losing_money", "fear_of_market_volatility"):
        if use_hinglish:
            base = (
                "Aapki chinta bilkul samajh aati hai. Market-linked investments jaise mutual funds "
                "ya equity mein short term mein value gir bhi sakti hai — koi bhi return guaranteed nahi hota. "
                "Aap bina ek bhi rupya risk kiye ek hypothetical market crash simulation try kar sakte hain "
                "taaki ups-and-downs aur recovery math ko safely samajh sakein."
            )
            if is_broad:
                base += " Kya aap bata sakte hain ki aapko sabse zyada kis baat ki chinta hai?"
            return base
        base = (
            "Your hesitation is completely understandable. Market-linked investments such as mutual funds "
            "and equities can lose value, especially in the short term, and returns are never guaranteed. "
            "Before risking any real money, you can try a hypothetical market crash simulation to see how "
            "falls and recovery math work in a safe, virtual setting."
        )
        if is_broad:
            base += " If you'd like, share what specifically concerns you most so we can focus there."
        return base

    if primary_fear == "trust_in_fd_gold_only":
        if use_hinglish:
            return (
                "FD aur gold ko pasand karna bilkul natural aur samajhdari bhara ho sakta hai — yeh predictability "
                "aur family security dete hain. Aap Parallel Financial Lives Simulator mein Cash, FD, Gold aur "
                "diversified Mutual Funds ka inflation ke baad side-by-side virtual comparison dekh sakte hain."
            )
        return (
            "Preferring FD and gold is completely understandable and reflects sound priorities around "
            "predictability and capital safety. You can explore how Cash, FD, Gold, and diversified Mutual Funds "
            "compare after inflation side by side in the virtual Parallel Financial Lives Simulator."
        )

    if use_hinglish:
        return (
            f"Aapke message ke hisaab se aapka mukhya sawaal '{meta['label']}' se juda lagta hai. "
            "Pehli baar invest karte waqt sawdhani rakhna bilkul normal hai. "
            f"Aap yeh virtual activity try kar sakte hain: {meta['suggested_activity']}"
        )
    return (
        f"Based on your message and context, your main concern appears linked to '{meta['label']}'. "
        "It is completely normal to feel cautious before risking real money—exploring plain-language "
        f"education and virtual simulations builds clarity safely. {meta['suggested_activity']}"
    )


def _score_context_signals(
    *,
    user_input: str,
    onboarding_answers: dict[str, Any] | None = None,
    assessment_results: dict[str, Any] | None = None,
    financial_profile: dict[str, Any] | None = None,
    previous_fears: list[dict[str, Any]] | None = None,
    recent_messages: list[str] | None = None,
) -> tuple[dict[str, float], list[str]]:
    catalog = _get_fear_catalog()
    scores: dict[str, float] = {fid: 0.0 for fid in catalog}

    text_chunks = [user_input or ""]
    if recent_messages:
        text_chunks.extend(recent_messages[-4:])
    if onboarding_answers:
        text_chunks.extend(str(v) for v in onboarding_answers.values() if v is not None)
    combined = " ".join(text_chunks).lower()

    for fear_id, meta in catalog.items():
        kw_hits = sum(1 for kw in meta.get("keywords", []) if kw.lower() in combined)
        if kw_hits:
            scores[fear_id] += kw_hits * 1.5

    # Mutual fund fear without specific sub-concern should map cleanly to fear_of_losing_money
    if "mutual fund" in combined and any(w in combined for w in ("darr", "fear", "scared", "afraid", "worried")):
        scores["fear_of_losing_money"] += 2.0

    # Onboarding structured signals
    if onboarding_answers:
        inc_type = str(onboarding_answers.get("income_type", "")).lower()
        if inc_type in ("freelance", "freelancer", "gig", "business", "self_employed", "irregular", "commission"):
            scores["irregular_income"] += 1.5
        if onboarding_answers.get("past_loss") is True or str(onboarding_answers.get("past_loss", "")).lower() == "yes":
            scores["previous_negative_experience"] += 2.0
        pref = str(
            onboarding_answers.get("savings_preference")
            or onboarding_answers.get("current_savings_preference")
            or ""
        ).lower()
        if any(tok in pref for tok in ("fd", "fixed deposit", "gold", "traditional")):
            scores["trust_in_fd_gold_only"] += 1.5

    # Authorised financial profile signals (subtle boosts, never overriding explicit message)
    if financial_profile:
        inc_type = str(financial_profile.get("income_type", "")).lower()
        if inc_type in ("freelance", "freelancer", "gig", "business", "self_employed", "irregular"):
            scores["irregular_income"] += 0.75
        risk_pref = str(financial_profile.get("risk_preference", "")).lower()
        if risk_pref in ("traditional", "fd_only", "gold_only", "fd_gold"):
            scores["trust_in_fd_gold_only"] += 0.75
        try:
            monthly_inc = float(financial_profile.get("monthly_income") or 0)
            essentials = float(financial_profile.get("monthly_essential_expenses") or 0)
            emi = float(financial_profile.get("monthly_emi") or 0)
            ef = float(financial_profile.get("emergency_fund") or 0)
            monthly_burn = essentials + emi
            if monthly_burn > 0 and (ef / monthly_burn) < 1.5:
                scores["insufficient_savings"] += 0.6
            elif monthly_inc > 0 and monthly_burn > 0 and (monthly_inc - monthly_burn) / monthly_inc < 0.1:
                scores["insufficient_savings"] += 0.6
        except (TypeError, ValueError):
            pass

    # Financial knowledge assessment signals
    if assessment_results:
        weak_topics = assessment_results.get("weak_topics") or assessment_results.get("knowledge_gaps") or []
        try:
            lit_score = float(assessment_results.get("literacy_score") or assessment_results.get("score") or 100)
        except (TypeError, ValueError):
            lit_score = 100.0
        if lit_score < 50.0 or len(weak_topics) >= 2:
            scores["lack_of_financial_knowledge"] += 0.8
        if any(str(t).lower() == "fraud_prevention" for t in weak_topics):
            scores["fear_of_fraud"] += 0.5
        if any(str(t).lower() in ("inflation", "fd", "gold") for t in weak_topics):
            scores["trust_in_fd_gold_only"] += 0.3

    # Prior fear detection results (small continuity signal)
    if previous_fears:
        for pf in previous_fears[:2]:
            if isinstance(pf, dict):
                prev_id = db_to_canonical_fear(str(pf.get("primary_fear", "")))
                if prev_id in scores:
                    scores[prev_id] += 0.25

    evidence = _extract_supporting_evidence(
        user_input,
        onboarding_answers=onboarding_answers,
        assessment_results=assessment_results,
        financial_profile=financial_profile,
        previous_fears=previous_fears,
        recent_messages=recent_messages,
    )
    return scores, evidence


def _fallback_classify(
    user_input: str,
    onboarding_answers: dict[str, Any] | None = None,
    *,
    assessment_results: dict[str, Any] | None = None,
    financial_profile: dict[str, Any] | None = None,
    previous_fears: list[dict[str, Any]] | None = None,
    recent_messages: list[str] | None = None,
    preferred_language: str = "en",
) -> FearStructuredAIOutput:
    catalog = _get_fear_catalog()
    scores, evidence = _score_context_signals(
        user_input=user_input,
        onboarding_answers=onboarding_answers,
        assessment_results=assessment_results,
        financial_profile=financial_profile,
        previous_fears=previous_fears,
        recent_messages=recent_messages,
    )
    ranked = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))
    top_id, top_score = ranked[0]
    if top_score <= 0:
        primary = "lack_of_financial_knowledge"
        secondary: list[str] = []
        raw_conf = 0.35
    else:
        primary = top_id
        secondary = [fid for fid, sc in ranked[1:] if sc >= 0.75][:3]
        raw_conf = min(0.85, 0.45 + 0.08 * top_score)

    meta = catalog[primary]
    is_broad = _is_broad_concern(user_input)
    explanation = _build_default_explanation(
        primary,
        meta,
        preferred_language=preferred_language,
        user_input=user_input,
        is_broad=is_broad,
    )
    followups = generate_fear_followup(
        primary,
        secondary_fears=secondary,
        user_input=user_input,
        supporting_evidence=evidence,
        preferred_language=preferred_language,
        is_broad_or_unclear=is_broad,
    )
    return FearStructuredAIOutput(
        primary_fear=primary,
        secondary_fears=secondary,
        confidence_estimate=round(raw_conf, 2),
        supporting_explanation=explanation,
        financial_knowledge_gaps=list(meta.get("knowledge_gaps", [])),
        supporting_evidence=evidence,
        suggested_followup_questions=followups,
        is_concern_broad_or_unclear=is_broad,
    )


def classify_fear_category(
    user_input: str,
    onboarding_answers: dict[str, Any] | None = None,
    *,
    assessment_results: dict[str, Any] | None = None,
    financial_profile: dict[str, Any] | None = None,
    previous_fears: list[dict[str, Any]] | None = None,
    recent_messages: list[str] | None = None,
    preferred_language: str = "en",
    gemini_client: GeminiClient | None = None,
) -> tuple[FearStructuredAIOutput, bool]:
    """Classify investment fear via Gemini structured output constrained to the 10 reviewed IDs."""
    catalog = _get_fear_catalog()
    allowed_ids = list(catalog.keys())
    client = gemini_client or get_gemini_client()

    prompt = (
        f"Classify the user's investment hesitation using ONLY these allowed category IDs: {allowed_ids}.\n"
        f"Preferred response language: {preferred_language}\n"
        f"User message: {user_input}\n"
        f"Onboarding answers: {onboarding_answers or {}}\n"
        f"Financial knowledge assessment: {assessment_results or {}}\n"
        f"Authorised financial profile: {financial_profile or {}}\n"
        f"Previous fear detection results: {previous_fears or []}\n"
        f"Recent owned conversation messages: {(recent_messages or [])[-4:]}\n\n"
        "Return a structured object with:\n"
        "- primary_fear (one allowed ID)\n"
        "- secondary_fears (up to 3 distinct allowed IDs)\n"
        "- confidence_estimate (0..1 uncalibrated AI model estimate)\n"
        "- supporting_evidence (short grounded quotes/facts from the inputs)\n"
        "- supporting_explanation (calm, empathetic, non-diagnostic; validate traditional savings respectfully; "
        "be honest that market-linked investments can lose value; offer the relevant virtual simulation)\n"
        "- financial_knowledge_gaps (topic gap keys)\n"
        "- suggested_followup_questions (2-4 gentle questions; if concern is broad/unclear, ask what specifically worries them)\n"
        "- is_concern_broad_or_unclear (boolean)"
    )

    ai_output, used_live = client.generate_structured(
        prompt,
        FearStructuredAIOutput,
        fallback_factory=lambda: _fallback_classify(
            user_input,
            onboarding_answers,
            assessment_results=assessment_results,
            financial_profile=financial_profile,
            previous_fears=previous_fears,
            recent_messages=recent_messages,
            preferred_language=preferred_language,
        ),
        system_instruction=FEAR_SYSTEM_INSTRUCTION,
    )

    # Canonicalise and validate category IDs against the 10-category reviewed catalog.
    canon_primary = db_to_canonical_fear(ai_output.primary_fear)
    ai_output.primary_fear = canon_primary if canon_primary in catalog else "lack_of_financial_knowledge"

    clean_secondary: list[str] = []
    for fid in ai_output.secondary_fears:
        canon_sec = db_to_canonical_fear(fid)
        if canon_sec in catalog and canon_sec != ai_output.primary_fear and canon_sec not in clean_secondary:
            clean_secondary.append(canon_sec)
    ai_output.secondary_fears = clean_secondary[:3]

    if not ai_output.financial_knowledge_gaps:
        ai_output.financial_knowledge_gaps = list(catalog[ai_output.primary_fear].get("knowledge_gaps", []))

    if not ai_output.supporting_evidence:
        ai_output.supporting_evidence = _extract_supporting_evidence(
            user_input,
            onboarding_answers=onboarding_answers,
            assessment_results=assessment_results,
            financial_profile=financial_profile,
            previous_fears=previous_fears,
            recent_messages=recent_messages,
        )

    return ai_output, used_live


def map_fear_to_learning_activity(
    primary_fear: str,
    secondary_fears: list[str] | None = None,
) -> dict[str, Any]:
    """Deterministically map classified fears to topics, lessons, simulations, and features."""
    catalog = _get_fear_catalog()
    lessons_index = _get_lessons_by_id()

    canon_primary = db_to_canonical_fear(primary_fear)
    primary_meta = catalog.get(canon_primary) or catalog["lack_of_financial_knowledge"]

    all_fears = [primary_meta]
    for fid in secondary_fears or []:
        canon_sec = db_to_canonical_fear(fid)
        if canon_sec in catalog and catalog[canon_sec]["id"] != primary_meta["id"]:
            all_fears.append(catalog[canon_sec])

    lesson_ids: list[str] = []
    simulation_ids: list[str] = []
    gaps: list[str] = []
    topics: list[str] = []
    recommended_features: list[str] = []

    for meta in all_fears:
        for lid in meta.get("lesson_ids", []):
            if lid not in lesson_ids:
                lesson_ids.append(lid)
        for sid in meta.get("simulation_ids", []):
            if sid not in simulation_ids:
                simulation_ids.append(sid)
        for gap in meta.get("knowledge_gaps", []):
            if gap not in gaps:
                gaps.append(gap)
        for topic in meta.get("educational_topics", []):
            if topic not in topics:
                topics.append(topic)
        for feat in meta.get("recommended_features", []):
            if feat not in recommended_features:
                recommended_features.append(feat)

    recommended_lessons: list[dict[str, Any]] = []
    for lid in lesson_ids:
        lesson = lessons_index.get(lid)
        if lesson:
            recommended_lessons.append({
                "id": lid,
                "title": lesson["title"],
                "description": lesson["learning_objective"],
                "difficulty": lesson.get("difficulty", "beginner"),
                "target_endpoint": f"/api/education/lessons/{lid}",
                "button_label": f"Learn: {lesson['title']}",
            })

    simulation_recommendations: list[dict[str, Any]] = []
    for sid in simulation_ids:
        sim = _SIMULATION_CATALOG.get(sid)
        if sim:
            simulation_recommendations.append({
                "id": sid,
                "title": sim["title"],
                "description": sim["description"],
                "target_endpoint": sim["target_endpoint"],
                "button_label": sim["button_label"],
            })

    return {
        "primary_fear_id": primary_meta["id"],
        "primary_fear_label": primary_meta["label"],
        "knowledge_gaps": gaps,
        "relevant_educational_topics": topics,
        "relevant_lesson_ids": lesson_ids,
        "recommended_lessons": recommended_lessons,
        "relevant_simulation_ids": simulation_ids,
        "relevant_simulation_recommendations": simulation_recommendations,
        "recommended_features": recommended_features,
        "suggested_next_learning_activity": primary_meta["suggested_activity"],
    }


def generate_fear_followup(
    primary_fear: str,
    *,
    secondary_fears: list[str] | None = None,
    user_input: str = "",
    supporting_evidence: list[str] | None = None,
    preferred_language: str = "en",
    ai_suggested_questions: list[str] | None = None,
    is_broad_or_unclear: bool | None = None,
) -> list[str]:
    """Generate empathetic clarifying questions and simulation offers for the detected fear."""
    catalog = _get_fear_catalog()
    canon_primary = db_to_canonical_fear(primary_fear)
    meta = catalog.get(canon_primary) or catalog["lack_of_financial_knowledge"]
    use_hinglish = _is_hinglish_or_hindi(user_input, preferred_language)
    broad = _is_broad_concern(user_input) if is_broad_or_unclear is None else is_broad_or_unclear

    questions: list[str] = []

    if broad:
        if use_hinglish:
            questions.append(
                "Aapko sabse zyada kis baat ki chinta lag rahi hai—paisa kam hone ki, market girne ki, ya zarurat par paisa nikalne ki?"
            )
        else:
            questions.append(
                "What specifically concerns you most—possible short-term losses, needing money unexpectedly, or how the product works?"
            )

    # Include AI-generated questions after sanitizing clinical/non-advisory wording.
    for q in ai_suggested_questions or []:
        cleaned_q, _ = _sanitize_behavioural_text(str(q).strip())
        if cleaned_q and cleaned_q not in questions:
            questions.append(cleaned_q)

    # Ensure primary category simulation offer / clarifying question is present.
    if canon_primary in ("fear_of_losing_money", "fear_of_market_volatility"):
        sim_offer = (
            "Kya aap bina real paisa lagaye ek hypothetical market crash simulation try karna chahenge?"
            if use_hinglish
            else "Would you like to try a hypothetical market crash simulation (no real money involved) to see how falls and recoveries work?"
        )
        if not any("simulat" in q.lower() or "crash" in q.lower() for q in questions):
            questions.append(sim_offer)

    for default_q in meta.get("default_followup_questions", []):
        if len(questions) >= 4:
            break
        if default_q not in questions:
            questions.append(default_q)

    if secondary_fears and len(questions) < 4:
        sec_meta = catalog.get(db_to_canonical_fear(secondary_fears[0]))
        if sec_meta and sec_meta.get("default_followup_questions"):
            sec_q = sec_meta["default_followup_questions"][-1]
            if sec_q not in questions:
                questions.append(sec_q)

    return questions[:4]


def _build_chatbot_components(
    *,
    primary_fear: str,
    mapping: dict[str, Any],
    confidence_estimate: float,
    secondary_fears: list[str],
    supporting_evidence: list[str],
    explanation: str,
    followup_questions: list[str],
) -> list[dict[str, Any]]:
    """Build the 5 structured, XSS-safe chatbot UI components for frontend rendering."""
    catalog = _get_fear_catalog()
    secondary_labels = [catalog[fid]["label"] for fid in secondary_fears if fid in catalog]

    lesson_buttons = [
        {
            "id": item["id"],
            "label": item["button_label"],
            "title": item["title"],
            "target_endpoint": item["target_endpoint"],
        }
        for item in mapping["recommended_lessons"][:3]
    ]
    simulation_buttons = [
        {
            "id": item["id"],
            "label": item["button_label"],
            "title": item["title"],
            "target_endpoint": item["target_endpoint"],
        }
        for item in mapping["relevant_simulation_recommendations"][:3]
    ]

    components = [
        {
            "type": "fear_assessment_card",
            "title": "Investment Fear Assessment",
            "primary_fear": primary_fear,
            "primary_fear_label": mapping["primary_fear_label"],
            "secondary_fears": secondary_fears,
            "secondary_fear_labels": secondary_labels,
            "confidence_estimate": confidence_estimate,
            "confidence_note": "Uncalibrated AI model estimate (guidance only, not a diagnosis).",
        },
        {
            "type": "identified_concern",
            "title": "Identified Concern",
            "concern": mapping["primary_fear_label"],
            "supporting_evidence": supporting_evidence,
            "knowledge_gaps": mapping["knowledge_gaps"],
        },
        {
            "type": "educational_explanation",
            "title": "Educational Explanation",
            "text": explanation,
            "followup_questions": followup_questions,
            "disclaimer": STANDARD_DISCLAIMERS["no_guarantee"],
        },
        {
            "type": "suggested_lesson_buttons",
            "title": "Suggested Lessons",
            "buttons": lesson_buttons,
        },
        {
            "type": "suggested_simulation_buttons",
            "title": "Try a Virtual Simulation",
            "buttons": simulation_buttons,
        },
    ]
    return validate_safe_components(components)


def _load_authorised_user_context(
    user_id: str,
    conversation_id: str | None,
) -> dict[str, Any]:
    """Load authorised user context from existing Supabase tables without trusting client user_id."""
    context: dict[str, Any] = {
        "profile": None,
        "financial_profile": None,
        "assessment_results": None,
        "previous_fears": [],
        "recent_messages": [],
        "sources_loaded": [],
    }
    profile = ProfileRepository().get_by_id(user_id)
    if profile:
        context["profile"] = profile
        context["sources_loaded"].append("profiles")

    fin_profile = FinancialProfileRepository().get_by_user(user_id)
    if fin_profile:
        context["financial_profile"] = fin_profile
        context["sources_loaded"].append("financial_profiles")

    sessions = AssessmentRepository().list_sessions(user_id, limit=3)
    if sessions:
        latest = sessions[0]
        context["assessment_results"] = {
            "literacy_score": latest.get("score"),
            "weak_topics": latest.get("knowledge_gaps") or [],
            "topic_wise_scores": latest.get("topic_wise_scores") or {},
            "difficulty": latest.get("difficulty"),
        }
        context["sources_loaded"].append("assessment_sessions")

    prior_fears = FearRepository().list_for_user(user_id, limit=5)
    if prior_fears:
        context["previous_fears"] = [
            {
                "primary_fear": db_to_canonical_fear(r.get("primary_fear", "")),
                "secondary_fears": [db_to_canonical_fear(s) for s in (r.get("secondary_fears") or [])],
                "created_at": r.get("created_at"),
            }
            for r in prior_fears
        ]
        context["sources_loaded"].append("investment_fears")

    if conversation_id:
        # Strictly verify the authenticated user owns this conversation before reading messages.
        ConversationRepository().get_owned(conversation_id, user_id)
        msgs = MessageRepository().list_recent(conversation_id, limit=6)
        context["recent_messages"] = [
            m.get("content", "") for m in msgs if m.get("role") == "user" and m.get("content")
        ]
        context["sources_loaded"].append("chat_messages")

    return context


def detect_investment_fear(
    request: FearDetectRequest,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
    persist: bool = True,
) -> FeatureResponse:
    """Orchestrate safety validation, multi-source fear classification, activity mapping,
    chatbot component generation, and authenticated Supabase persistence.
    """
    check_no_sensitive_credentials(request.user_input)
    if request.onboarding_answers:
        check_no_sensitive_credentials(" ".join(str(v) for v in request.onboarding_answers.values()))
    if request.assessment_results:
        check_no_sensitive_credentials(str(request.assessment_results))

    context_sources_used: list[str] = ["user_message"]
    if request.onboarding_answers:
        context_sources_used.append("onboarding_questionnaire")

    effective_financial_profile = request.financial_profile
    if effective_financial_profile:
        context_sources_used.append("financial_profile_input")

    effective_assessment = request.assessment_results
    if effective_assessment:
        context_sources_used.append("assessment_input")

    effective_previous_fears = list(request.previous_fears or [])
    if effective_previous_fears:
        context_sources_used.append("previous_fears_input")

    recent_messages: list[str] = []
    preferred_language = request.preferred_language

    if authenticated_user_id and request.include_user_context:
        auth_ctx = _load_authorised_user_context(authenticated_user_id, request.conversation_id)
        context_sources_used.extend(auth_ctx["sources_loaded"])
        if auth_ctx["profile"] and preferred_language == "en" and auth_ctx["profile"].get("preferred_language"):
            preferred_language = auth_ctx["profile"]["preferred_language"]
        if auth_ctx["financial_profile"]:
            # Authorised DB financial profile takes precedence over client-supplied snapshot.
            effective_financial_profile = auth_ctx["financial_profile"]
        if auth_ctx["assessment_results"] and not effective_assessment:
            effective_assessment = auth_ctx["assessment_results"]
        if auth_ctx["previous_fears"]:
            effective_previous_fears = auth_ctx["previous_fears"] + effective_previous_fears
        recent_messages = auth_ctx["recent_messages"]
    elif request.conversation_id and authenticated_user_id:
        # Even when include_user_context=False, enforce ownership on conversation_id before persisting.
        ConversationRepository().get_owned(request.conversation_id, authenticated_user_id)

    classification, used_live = classify_fear_category(
        request.user_input,
        onboarding_answers=request.onboarding_answers,
        assessment_results=effective_assessment,
        financial_profile=effective_financial_profile,
        previous_fears=effective_previous_fears,
        recent_messages=recent_messages,
        preferred_language=preferred_language,
        gemini_client=gemini_client,
    )
    mapping = map_fear_to_learning_activity(
        classification.primary_fear,
        classification.secondary_fears,
    )

    cleaned_explanation, safety_warnings = _sanitize_behavioural_text(classification.supporting_explanation)
    # Guarantee an honest market-risk note when discussing market-loss/volatility fears.
    if classification.primary_fear in ("fear_of_losing_money", "fear_of_market_volatility"):
        low_exp = cleaned_explanation.lower()
        if not any(tok in low_exp for tok in ("lose value", "gir ", "girne", "can fall", "not guaranteed")):
            cleaned_explanation = (
                f"{cleaned_explanation} Note: Market-linked investments can lose value, "
                "especially in the short term, and returns are never guaranteed."
            )

    followup_questions = generate_fear_followup(
        classification.primary_fear,
        secondary_fears=classification.secondary_fears,
        user_input=request.user_input,
        supporting_evidence=classification.supporting_evidence,
        preferred_language=preferred_language,
        ai_suggested_questions=classification.suggested_followup_questions,
        is_broad_or_unclear=classification.is_concern_broad_or_unclear or None,
    )

    merged_gaps = list(dict.fromkeys([*classification.financial_knowledge_gaps, *mapping["knowledge_gaps"]]))
    warnings = [STANDARD_DISCLAIMERS["uncalibrated_confidence"], *safety_warnings]
    if not used_live:
        warnings.append("Classified using deterministic demo fallback (live Gemini API not active).")

    chatbot_components = _build_chatbot_components(
        primary_fear=classification.primary_fear,
        mapping=mapping,
        confidence_estimate=classification.confidence_estimate,
        secondary_fears=classification.secondary_fears,
        supporting_evidence=classification.supporting_evidence,
        explanation=cleaned_explanation,
        followup_questions=followup_questions,
    )

    persisted_record: dict[str, Any] | None = None
    persisted = False
    if authenticated_user_id and persist and request.persist:
        persisted_record = FearRepository().save(
            authenticated_user_id,
            {
                "conversation_id": request.conversation_id,
                "primary_fear": classification.primary_fear,
                "secondary_fears": classification.secondary_fears,
                "confidence_score": classification.confidence_estimate,
                "ai_explanation": cleaned_explanation,
                "knowledge_gaps": merged_gaps,
                "suggested_lessons": mapping["relevant_lesson_ids"],
                "suggested_simulations": mapping["relevant_simulation_ids"],
            },
        )
        persisted = True

    calculated = {
        "primary_fear": classification.primary_fear,
        "primary_fear_label": mapping["primary_fear_label"],
        "secondary_fears": classification.secondary_fears,
        "supporting_evidence": classification.supporting_evidence,
        "confidence_estimate": classification.confidence_estimate,
        "confidence_note": "Uncalibrated AI model estimate (not a statistically calibrated probability or psychological diagnosis).",
        "knowledge_gaps": merged_gaps,
        "financial_knowledge_gaps": merged_gaps,
        "relevant_educational_topics": mapping["relevant_educational_topics"],
        "relevant_lesson_ids": mapping["relevant_lesson_ids"],
        "recommended_lessons": mapping["recommended_lessons"],
        "relevant_simulation_ids": mapping["relevant_simulation_ids"],
        "relevant_simulation_recommendations": mapping["relevant_simulation_recommendations"],
        "recommended_features": mapping["recommended_features"],
        "suggested_followup_questions": followup_questions,
        "personalised_educational_explanation": cleaned_explanation,
        "supporting_explanation": cleaned_explanation,
        "suggested_next_learning_activity": mapping["suggested_next_learning_activity"],
        "is_concern_broad_or_unclear": classification.is_concern_broad_or_unclear or _is_broad_concern(request.user_input),
        "chatbot_components": chatbot_components,
        "persisted": persisted,
        "persisted_record": persisted_record,
        "context_sources_used": list(dict.fromkeys(context_sources_used)),
        "ai_mode": "live_gemini" if used_live else "demo_fallback",
    }

    actions = [
        {
            "action_id": "open_first_lesson",
            "label": "Open Recommended Lesson",
            "description": f"Read lesson {mapping['relevant_lesson_ids'][0]} tailored to your concern.",
            "target_endpoint": f"/api/education/lessons/{mapping['relevant_lesson_ids'][0]}",
        },
        {
            "action_id": "open_first_simulation",
            "label": mapping["relevant_simulation_recommendations"][0]["button_label"],
            "description": mapping["relevant_simulation_recommendations"][0]["description"],
            "target_endpoint": mapping["relevant_simulation_recommendations"][0]["target_endpoint"],
        },
        {
            "action_id": "build_learning_path",
            "label": "Generate Adaptive Learning Path",
            "description": "Create a personalised rule-based roadmap using your detected fears.",
            "target_endpoint": "/api/learning/path",
        },
    ]

    return build_response(
        feature="fear_detection",
        input_assumptions={
            "preferred_language": preferred_language,
            "has_onboarding_answers": bool(request.onboarding_answers),
            "has_assessment_results": bool(effective_assessment),
            "has_financial_profile": bool(effective_financial_profile),
            "previous_fears_count": len(effective_previous_fears),
            "allowed_fear_categories_count": len(_get_fear_catalog()),
            "authenticated": bool(authenticated_user_id),
        },
        calculated_results=calculated,
        educational_explanation=cleaned_explanation,
        available_actions=actions,
        warnings=warnings,
    )


def get_user_fear_history(
    user_id: str,
    *,
    limit: int = 20,
    offset: int = 0,
) -> FeatureResponse:
    """Retrieve authenticated user's persisted fear detection history from public.investment_fears."""
    catalog = _get_fear_catalog()
    rows = FearRepository().list_for_user(user_id, limit=limit, offset=offset)

    records: list[dict[str, Any]] = []
    fear_counts: Counter[str] = Counter()
    gap_counts: Counter[str] = Counter()

    for row in rows:
        db_primary = row.get("primary_fear", "")
        canon_primary = db_to_canonical_fear(db_primary)
        meta = catalog.get(canon_primary)
        fear_counts[canon_primary] += 1
        for gap in row.get("knowledge_gaps") or []:
            gap_counts[gap] += 1
        records.append({
            "id": row.get("id"),
            "user_id": row.get("user_id"),
            "conversation_id": row.get("conversation_id"),
            "primary_fear": canon_primary,
            "primary_fear_db": db_primary,
            "primary_fear_label": meta["label"] if meta else canon_primary,
            "secondary_fears": [db_to_canonical_fear(s) for s in (row.get("secondary_fears") or [])],
            "confidence_score": float(row.get("confidence_score", 0.0)),
            "ai_explanation": row.get("ai_explanation"),
            "knowledge_gaps": list(row.get("knowledge_gaps") or []),
            "suggested_lessons": list(row.get("suggested_lessons") or []),
            "suggested_simulations": list(row.get("suggested_simulations") or []),
            "created_at": row.get("created_at"),
        })

    most_frequent = fear_counts.most_common(1)[0][0] if fear_counts else None
    summary = {
        "total_records": len(records),
        "latest_primary_fear": records[0]["primary_fear"] if records else None,
        "most_frequent_fear": most_frequent,
        "recurring_knowledge_gaps": [g for g, _ in gap_counts.most_common(5)],
    }

    explanation = (
        f"Showing {len(records)} saved fear detection record(s). "
        "Confidence scores are uncalibrated AI model estimates, not psychological diagnoses."
        if records
        else "No saved fear detection records yet. Run POST /api/fear/detect while signed in to save results."
    )

    return build_response(
        feature="fear_detection",
        input_assumptions={"limit": limit, "offset": offset},
        calculated_results={"history": records, "summary": summary},
        educational_explanation=explanation,
        available_actions=[
            {
                "action_id": "detect_new_fear",
                "label": "Run Fear Detection",
                "description": "Analyse a new investment hesitation message.",
                "target_endpoint": "/api/fear/detect",
            }
        ],
        warnings=[STANDARD_DISCLAIMERS["uncalibrated_confidence"]],
    )


def list_fear_categories() -> FeatureResponse:
    """Return all 10 reviewed investment fear categories and their feature mappings."""
    catalog_list = load_json_dataset("fear_categories.json")
    categories = [
        {
            "id": item["id"],
            "db_code": item.get("db_code", item["id"]),
            "label": item["label"],
            "description": item.get("description", ""),
            "knowledge_gaps": item.get("knowledge_gaps", []),
            "educational_topics": item.get("educational_topics", []),
            "lesson_ids": item.get("lesson_ids", []),
            "simulation_ids": item.get("simulation_ids", []),
            "recommended_features": item.get("recommended_features", []),
            "suggested_activity": item.get("suggested_activity", ""),
        }
        for item in catalog_list
    ]
    return build_response(
        feature="fear_detection",
        input_assumptions={},
        calculated_results={
            "total_categories": len(categories),
            "categories": categories,
        },
        educational_explanation=(
            f"NiveshSetu AI supports {len(categories)} respectful, non-diagnostic investment hesitation "
            "categories mapped to reviewed lessons and virtual simulations."
        ),
        warnings=[
            "Traditional savings preferences (such as FD or gold) are treated respectfully as understandable priorities, not irrational fears.",
        ],
    )
