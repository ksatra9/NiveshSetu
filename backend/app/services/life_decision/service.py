"""Feature 7 — Life Decision Simulator (12 virtual months stateful game: Supabase + SQLite)."""

import json
import uuid
from decimal import Decimal
from typing import Any
from sqlalchemy.orm import Session
from app.ai.gemini_client import GeminiClient, get_gemini_client
from app.core.data_loader import load_json_dataset
from app.core.exceptions import InvalidInputError, ResourceNotFoundError
from app.core.financial_calculations import round_inr, to_decimal, to_float_inr
from app.database.repositories import LifeSimulationRepository
from app.models.db_models import LifeSimulationSession
from app.schemas.chat import validate_safe_components
from app.schemas.common import FeatureResponse, build_response
from app.schemas.life import StartLifeSimRequest

LIFE_SYSTEM_INSTRUCTION = (
    "You are NiveshSetu AI's Life Decision Simulator guide. "
    "Generate relatable, encouraging educational feedback based strictly on the Python-calculated "
    "state changes. Never score users purely on investment returns—highlight emergency resilience, "
    "debt discipline, scam awareness, and consistent habits."
)


def _scenarios() -> list[dict[str, Any]]:
    return load_json_dataset("life_scenarios.json")


def _scenario_for_month(month: int) -> dict[str, Any] | None:
    for item in _scenarios():
        if item["month"] == month:
            return item
    return None


def _public_scenario(month: int) -> dict[str, Any] | None:
    raw = _scenario_for_month(month)
    if raw is None:
        return None
    return {
        "month": raw["month"],
        "event_id": raw["event_id"],
        "title": raw["title"],
        "description": raw["description"],
        "options": [{"id": o["id"], "label": o["label"]} for o in raw["options"]],
    }


def calculate_financial_impact(
    state: dict[str, Any],
    chosen: dict[str, Any],
) -> tuple[dict[str, float], dict[str, float]]:
    """Pure deterministic Decimal calculation of state transition and deltas."""
    income = to_decimal(state.get("monthly_income", state.get("virtual_income", 0)))
    expenses = to_decimal(state.get("monthly_expenses", state.get("virtual_expenses", 0)))
    old_cash = to_decimal(state.get("cash_savings", state.get("virtual_cash", 0)))
    old_ef = to_decimal(state.get("emergency_fund", state.get("virtual_emergency_fund", 0)))
    old_inv = to_decimal(state.get("virtual_investments", 0))
    old_debt = to_decimal(state.get("debt", state.get("virtual_debt", 0)))

    surplus = income - expenses
    new_cash = round_inr(old_cash + max(surplus, Decimal("0")) + to_decimal(chosen["cash_delta"]))
    new_ef = round_inr(old_ef + to_decimal(chosen["emergency_fund_delta"]))
    new_inv = round_inr(max(Decimal("0"), old_inv + to_decimal(chosen["investment_delta"])))
    new_debt = round_inr(max(Decimal("0"), old_debt + to_decimal(chosen["debt_delta"])))

    if new_ef < 0:
        overflow = abs(new_ef)
        new_ef = Decimal("0.00")
        if new_cash >= overflow:
            new_cash = round_inr(new_cash - overflow)
        else:
            remaining_debt = overflow - max(new_cash, Decimal("0"))
            new_cash = Decimal("0.00")
            new_debt = round_inr(new_debt + remaining_debt)

    if new_cash < 0:
        new_debt = round_inr(new_debt + abs(new_cash))
        new_cash = Decimal("0.00")

    new_income = max(Decimal("0"), income + to_decimal(chosen["income_delta"]))
    new_expenses = max(Decimal("0"), expenses + to_decimal(chosen["expense_delta"]))

    after = {
        "cash_savings": to_float_inr(new_cash),
        "emergency_fund": to_float_inr(new_ef),
        "virtual_investments": to_float_inr(new_inv),
        "debt": to_float_inr(new_debt),
        "monthly_income": to_float_inr(new_income),
        "monthly_expenses": to_float_inr(new_expenses),
    }
    impact = {
        "cash_delta": to_float_inr(new_cash - old_cash),
        "emergency_fund_delta": to_float_inr(new_ef - old_ef),
        "investment_delta": to_float_inr(new_inv - old_inv),
        "debt_delta": to_float_inr(new_debt - old_debt),
    }
    return after, impact


def _snapshot(session: LifeSimulationSession) -> dict[str, Any]:
    goals = json.loads(session.goals_json or "{}")
    net_worth = round_inr(
        to_decimal(session.cash_savings)
        + to_decimal(session.emergency_fund)
        + to_decimal(session.virtual_investments)
        - to_decimal(session.debt)
    )
    goal_target = to_decimal(goals.get("goal_target", 100000))
    goal_saved = to_decimal(session.emergency_fund) + to_decimal(session.virtual_investments)
    goal_progress_pct = (
        round(min(100.0, float(goal_saved / goal_target * Decimal("100"))), 2)
        if goal_target > 0
        else 0.0
    )
    return {
        "session_id": session.session_id,
        "user_id": session.user_id,
        "current_month": session.current_month,
        "status": session.status,
        "cash_savings": to_float_inr(session.cash_savings),
        "emergency_fund": to_float_inr(session.emergency_fund),
        "virtual_investments": to_float_inr(session.virtual_investments),
        "debt": to_float_inr(session.debt),
        "net_worth": to_float_inr(net_worth),
        "monthly_income": to_float_inr(session.monthly_income),
        "monthly_expenses": to_float_inr(session.monthly_expenses),
        "monthly_surplus": to_float_inr(to_decimal(session.monthly_income) - to_decimal(session.monthly_expenses)),
        "goals": {**goals, "progress_pct": goal_progress_pct},
    }


def _sb_snapshot(row: dict[str, Any]) -> dict[str, Any]:
    net_worth = round_inr(
        to_decimal(row["virtual_cash"])
        + to_decimal(row["virtual_emergency_fund"])
        + to_decimal(row["virtual_investments"])
        - to_decimal(row["virtual_debt"])
    )
    return {
        "session_id": row["id"],
        "user_id": row["user_id"],
        "current_month": row["current_month"],
        "status": row["status"],
        "cash_savings": to_float_inr(row["virtual_cash"]),
        "emergency_fund": to_float_inr(row["virtual_emergency_fund"]),
        "virtual_investments": to_float_inr(row["virtual_investments"]),
        "debt": to_float_inr(row["virtual_debt"]),
        "net_worth": to_float_inr(net_worth),
        "monthly_income": to_float_inr(row["virtual_income"]),
        "monthly_expenses": to_float_inr(row["virtual_expenses"]),
        "monthly_surplus": to_float_inr(to_decimal(row["virtual_income"]) - to_decimal(row["virtual_expenses"])),
        "state_version": row.get("state_version", 1),
    }


def _build_life_components(
    state: dict[str, Any],
    scenario: dict[str, Any] | None,
    *,
    outcome: dict[str, Any] | None = None,
    report: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    return validate_safe_components([
        {"type": "virtual_financial_profile", "income": state["monthly_income"], "expenses": state["monthly_expenses"], "debt": state["debt"]},
        {"type": "month_progress_indicator", "current_month": state["current_month"], "total_months": 12, "status": state["status"]},
        {"type": "scenario_card", "scenario": scenario},
        {"type": "decision_buttons", "options": scenario["options"] if scenario else []},
        {"type": "cash_balance_card", "cash_savings": state["cash_savings"], "monthly_surplus": state.get("monthly_surplus", 0.0)},
        {"type": "emergency_fund_card", "emergency_fund": state["emergency_fund"]},
        {"type": "virtual_portfolio_card", "virtual_investments": state["virtual_investments"], "net_worth": state["net_worth"]},
        {"type": "decision_consequence_card", "outcome": outcome},
        {"type": "annual_financial_report", "report": report},
    ])


def start_life_simulation(
    db: Session | None,
    request: StartLifeSimRequest,
    *,
    authenticated_user_id: str | None = None,
) -> FeatureResponse:
    total_expenses = (
        (request.essential_expenses or 0) + (request.discretionary_expenses or 0)
        if request.essential_expenses is not None or request.discretionary_expenses is not None
        else request.monthly_expenses
    )
    first_scenario = _public_scenario(1)

    if authenticated_user_id:
        row = LifeSimulationRepository().create_session(
            authenticated_user_id,
            {
                "conversation_id": request.conversation_id,
                "virtual_income": request.monthly_income,
                "virtual_expenses": total_expenses,
                "virtual_cash": request.starting_cash,
                "virtual_emergency_fund": request.starting_emergency_fund,
                "virtual_investments": request.starting_investments,
                "virtual_debt": request.starting_debt,
                "current_scenario": first_scenario,
            },
        )
        initial_state = _sb_snapshot(row)
        session_id = initial_state["session_id"]
    else:
        assert db is not None
        session_id = f"life_{uuid.uuid4().hex[:12]}"
        goals = {"goal_name": request.goal_name, "goal_target": request.goal_target}
        session = LifeSimulationSession(
            session_id=session_id,
            user_id=request.user_id or "demo_user",
            current_month=1,
            status="active",
            cash_savings=request.starting_cash,
            emergency_fund=request.starting_emergency_fund,
            virtual_investments=request.starting_investments,
            debt=request.starting_debt,
            monthly_income=request.monthly_income,
            monthly_expenses=total_expenses,
            goals_json=json.dumps(goals),
            decision_history_json="[]",
            learning_outcomes_json="[]",
            state_history_json="[]",
        )
        initial_state = _snapshot(session)
        session.state_history_json = json.dumps([{"month": 0, **initial_state}])
        db.add(session)
        db.commit()

    components = _build_life_components(initial_state, first_scenario)
    return build_response(
        feature="life_decision",
        input_assumptions=request.model_dump(),
        calculated_results={"state": initial_state, "current_scenario": first_scenario, "chatbot_components": components},
        educational_explanation=(
            "Welcome to your 12-month virtual financial life! Your goal is financial resilience—"
            "balancing emergency safety, scam avoidance, debt discipline, and goals—not just raw returns."
        ),
        components=components,
        available_actions=[
            {
                "action_id": opt["id"],
                "label": opt["label"],
                "description": "Submit this choice for month 1.",
                "target_endpoint": "/api/life/decision",
                "payload_hint": {"session_id": session_id, "option_id": opt["id"]},
            }
            for opt in (first_scenario["options"] if first_scenario else [])
        ],
    )


def generate_next_scenario(session: LifeSimulationSession) -> dict[str, Any] | None:
    if session.status != "active" or session.current_month > 12:
        return None
    return _public_scenario(session.current_month)


def get_current_scenario(
    db: Session | None,
    session_id: str,
    *,
    authenticated_user_id: str | None = None,
) -> dict[str, Any] | None:
    if authenticated_user_id:
        row = LifeSimulationRepository().get_owned_session(session_id, authenticated_user_id)
        if row["status"] != "active" or row["current_month"] > 12:
            return None
        return _public_scenario(row["current_month"])
    assert db is not None
    session = db.get(LifeSimulationSession, session_id)
    if session is None:
        raise ResourceNotFoundError(f"Life simulation session '{session_id}' not found.")
    return generate_next_scenario(session)


def apply_financial_decision(session: LifeSimulationSession, option_id: str) -> dict[str, Any]:
    if session.status != "active" or session.current_month > 12:
        raise InvalidInputError("This life simulation session is already completed.")
    scenario = _scenario_for_month(session.current_month)
    if scenario is None:
        raise ResourceNotFoundError(f"No scenario found for month {session.current_month}.")
    chosen = next((o for o in scenario["options"] if o["id"] == option_id), None)
    if chosen is None:
        raise InvalidInputError(
            f"Option '{option_id}' is not valid for month {session.current_month} ({scenario['event_id']})."
        )
    after, impact = calculate_financial_impact(_snapshot(session), chosen)
    session.cash_savings = after["cash_savings"]
    session.emergency_fund = after["emergency_fund"]
    session.virtual_investments = after["virtual_investments"]
    session.debt = after["debt"]
    session.monthly_income = after["monthly_income"]
    session.monthly_expenses = after["monthly_expenses"]

    return {
        "month": scenario["month"],
        "event_id": scenario["event_id"],
        "event_title": scenario["title"],
        "chosen_option_id": chosen["id"],
        "chosen_option_label": chosen["label"],
        "financial_impact": impact,
        "learning_tags": list(chosen.get("learning_tags", [])),
        "reviewed_feedback": chosen["feedback"],
    }


def update_virtual_financial_state(
    db: Session | None,
    session_id: str,
    option_id: str,
    gemini_client: GeminiClient | None = None,
    *,
    authenticated_user_id: str | None = None,
    idempotency_key: str | None = None,
    preferred_language: str = "en",
) -> FeatureResponse:
    if authenticated_user_id:
        repo = LifeSimulationRepository()
        row = repo.get_owned_session(session_id, authenticated_user_id)
        if row["status"] != "active" or row["current_month"] > 12:
            raise InvalidInputError("This life simulation session is already completed.")
        scenario = _scenario_for_month(row["current_month"])
        if scenario is None:
            raise ResourceNotFoundError(f"No scenario found for month {row['current_month']}.")
        chosen = next((o for o in scenario["options"] if o["id"] == option_id), None)
        if chosen is None:
            raise InvalidInputError(f"Option '{option_id}' is not valid for month {row['current_month']}.")

        idem = idempotency_key or f"{session_id}:m{row['current_month']}:{option_id}"
        after, impact = calculate_financial_impact(row, chosen)
        next_scen = _public_scenario(row["current_month"] + 1) if row["current_month"] < 12 else None
        state_after_db = {
            "virtual_cash": after["cash_savings"],
            "virtual_emergency_fund": after["emergency_fund"],
            "virtual_investments": after["virtual_investments"],
            "virtual_debt": after["debt"],
            "virtual_income": after["monthly_income"],
            "virtual_expenses": after["monthly_expenses"],
        }
        client = gemini_client or get_gemini_client()
        explanation, used_live = client.generate_explanation(
            f"Give warm educational feedback in '{preferred_language}' on month {scenario['month']} ({scenario['title']}). "
            f"Choice: {chosen['label']}. Takeaway: {chosen['feedback']}",
            fallback_text=chosen["feedback"],
            system_instruction=LIFE_SYSTEM_INSTRUCTION,
        )
        dec_rec = repo.apply_decision_atomic(
            session_id=session_id,
            user_id=authenticated_user_id,
            expected_version=int(row.get("state_version", 1)),
            month_number=int(row["current_month"]),
            scenario_title=scenario["title"],
            scenario_description=scenario["description"],
            available_options=[{"id": o["id"], "label": o["label"]} for o in scenario["options"]],
            selected_option=chosen["id"],
            state_after=state_after_db,
            financial_impact=impact,
            ai_feedback=explanation,
            learning_outcome=",".join(chosen.get("learning_tags", [])),
            idempotency_key=idem,
            next_scenario=next_scen,
        )
        updated_row = repo.get_owned_session(session_id, authenticated_user_id)
        updated_state = _sb_snapshot(updated_row)
        outcome = {
            "month": scenario["month"],
            "event_id": scenario["event_id"],
            "event_title": scenario["title"],
            "chosen_option_id": chosen["id"],
            "chosen_option_label": chosen["label"],
            "financial_impact": impact,
            "learning_tags": list(chosen.get("learning_tags", [])),
            "reviewed_feedback": chosen["feedback"],
            "idempotency_key": dec_rec.get("idempotency_key", idem),
        }
        components = _build_life_components(updated_state, next_scen, outcome=outcome)
        return build_response(
            feature="life_decision",
            input_assumptions={"session_id": session_id, "option_id": option_id, "idempotency_key": idem},
            calculated_results={
                "decision_outcome": outcome,
                "updated_state": updated_state,
                "next_scenario": next_scen,
                "decision_count": len(repo.list_decisions(session_id, authenticated_user_id)),
                "chatbot_components": components,
                "ai_mode": "live_gemini" if used_live else "demo_fallback",
            },
            educational_explanation=explanation,
            components=components,
            warnings=[] if used_live else ["Using reviewed decision feedback (live Gemini API not active)."],
        )

    assert db is not None
    session = db.get(LifeSimulationSession, session_id)
    if session is None:
        raise ResourceNotFoundError(f"Life simulation session '{session_id}' not found.")

    decisions = json.loads(session.decision_history_json or "[]")
    if idempotency_key and any(d.get("idempotency_key") == idempotency_key for d in decisions):
        dup_out = next(d for d in decisions if d.get("idempotency_key") == idempotency_key)
        next_scen = generate_next_scenario(session)
        snap = _snapshot(session)
        components = _build_life_components(snap, next_scen, outcome=dup_out)
        return build_response(
            feature="life_decision",
            input_assumptions={"session_id": session_id, "option_id": option_id, "idempotency_key": idempotency_key},
            calculated_results={
                "decision_outcome": dup_out,
                "updated_state": snap,
                "next_scenario": next_scen,
                "decision_count": len(decisions),
                "deduplicated": True,
                "chatbot_components": components,
                "ai_mode": "idempotent_replay",
            },
            educational_explanation=dup_out["reviewed_feedback"],
            components=components,
        )

    outcome = apply_financial_decision(session, option_id)
    if idempotency_key:
        outcome["idempotency_key"] = idempotency_key

    decisions.append(outcome)
    session.decision_history_json = json.dumps(decisions)
    tags = json.loads(session.learning_outcomes_json or "[]")
    tags.extend(outcome["learning_tags"])
    session.learning_outcomes_json = json.dumps(tags)

    snap = _snapshot(session)
    history = json.loads(session.state_history_json or "[]")
    history.append({"month": outcome["month"], **snap})
    session.state_history_json = json.dumps(history)

    if session.current_month >= 12:
        session.current_month = 12
        session.status = "completed"
    else:
        session.current_month += 1

    db.commit()
    db.refresh(session)

    next_scenario = generate_next_scenario(session)
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"Give warm educational feedback in '{preferred_language}' on month {outcome['month']} ({outcome['event_title']}). "
        f"User chose: {outcome['chosen_option_label']}. Takeaway: {outcome['reviewed_feedback']}",
        fallback_text=outcome["reviewed_feedback"],
        system_instruction=LIFE_SYSTEM_INSTRUCTION,
    )
    updated_snap = _snapshot(session)
    components = _build_life_components(updated_snap, next_scenario, outcome=outcome)

    actions = (
        [
            {
                "action_id": opt["id"],
                "label": opt["label"],
                "description": f"Month {next_scenario['month']}: {next_scenario['title']}",
                "target_endpoint": "/api/life/decision",
                "payload_hint": {"session_id": session_id, "option_id": opt["id"]},
            }
            for opt in next_scenario["options"]
        ]
        if next_scenario
        else [
            {
                "action_id": "view_annual_review",
                "label": "View Annual Financial Review",
                "description": "See your balanced 5-pillar resilience scorecard.",
                "target_endpoint": f"/api/life/report/{session_id}",
            }
        ]
    )

    return build_response(
        feature="life_decision",
        input_assumptions={"session_id": session_id, "option_id": option_id},
        calculated_results={
            "decision_outcome": outcome,
            "updated_state": updated_snap,
            "next_scenario": next_scenario,
            "decision_count": len(decisions),
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        components=components,
        available_actions=actions,
        warnings=[] if used_live else ["Using reviewed decision feedback (live Gemini API not active)."],
    )


def get_life_state(
    db: Session | None,
    session_id: str,
    *,
    authenticated_user_id: str | None = None,
) -> FeatureResponse:
    if authenticated_user_id:
        repo = LifeSimulationRepository()
        row = repo.get_owned_session(session_id, authenticated_user_id)
        snap = _sb_snapshot(row)
        scen = _public_scenario(row["current_month"]) if row["status"] == "active" else None
        decs = repo.list_decisions(session_id, authenticated_user_id)
        components = _build_life_components(snap, scen)
        return build_response(
            feature="life_decision",
            input_assumptions={"session_id": session_id},
            calculated_results={"state": snap, "current_scenario": scen, "decision_history": decs, "chatbot_components": components},
            educational_explanation=f"Session '{session_id}' is currently {row['status']} at month {row['current_month']}.",
            components=components,
        )

    assert db is not None
    session = db.get(LifeSimulationSession, session_id)
    if session is None:
        raise ResourceNotFoundError(f"Life simulation session '{session_id}' not found.")
    snap = _snapshot(session)
    scen = generate_next_scenario(session)
    components = _build_life_components(snap, scen)
    return build_response(
        feature="life_decision",
        input_assumptions={"session_id": session_id},
        calculated_results={
            "state": snap,
            "current_scenario": scen,
            "decision_history": json.loads(session.decision_history_json or "[]"),
            "learning_outcomes": json.loads(session.learning_outcomes_json or "[]"),
            "chatbot_components": components,
        },
        educational_explanation=f"Session '{session_id}' is currently {session.status} at month {session.current_month}.",
        components=components,
    )


def _compute_resilience_scorecard_from_values(
    *,
    emergency_fund: float,
    monthly_expenses: float,
    debt: float,
    virtual_investments: float,
    goal_target: float,
    tags: list[str],
) -> dict[str, Any]:
    expenses = max(to_decimal(monthly_expenses), Decimal("1"))
    ef_months = float(to_decimal(emergency_fund) / expenses)
    goal_saved = float(emergency_fund) + float(virtual_investments)

    emergency_score = min(100, int(round((ef_months / 3.0) * 100)))
    scam_score = 100 if "scam_avoided" in tags else (20 if "scam_loss" in tags else 60)
    debt_score = max(0, min(100, 100 - int(debt / 500)))
    goal_score = min(100, int(round((goal_saved / max(goal_target, 1.0)) * 100)))
    habit_positive = sum(1 for t in tags if t in {"panic_resisted", "habit_consistency", "goal_discipline", "emergency_preparedness", "debt_avoided"})
    habit_negative = sum(1 for t in tags if t in {"panic_sold", "scam_loss", "debt_accumulated", "high_concentration_risk", "lifestyle_inflation"})
    habit_score = max(0, min(100, 50 + 10 * habit_positive - 12 * habit_negative))

    overall = round((emergency_score * 0.25) + (scam_score * 0.20) + (debt_score * 0.20) + (goal_score * 0.15) + (habit_score * 0.20), 1)
    return {
        "overall_resilience_score": overall,
        "pillars": {
            "emergency_readiness": emergency_score,
            "scam_and_risk_awareness": scam_score,
            "debt_discipline": debt_score,
            "goal_progress": goal_score,
            "habit_consistency": habit_score,
        },
        "scoring_principle": (
            "Balanced resilience scoring rewards emergency buffers, scam resistance, low debt, "
            "and consistent habits—never raw investment return alone."
        ),
    }


def generate_annual_review(
    db: Session | None,
    session_id: str,
    gemini_client: GeminiClient | None = None,
    *,
    authenticated_user_id: str | None = None,
) -> FeatureResponse:
    if authenticated_user_id:
        repo = LifeSimulationRepository()
        row = repo.get_owned_session(session_id, authenticated_user_id)
        decs = repo.list_decisions(session_id, authenticated_user_id)
        state = _sb_snapshot(row)
        tags: list[str] = []
        for d in decs:
            for t in str(d.get("learning_outcome", "")).split(","):
                if t.strip():
                    tags.append(t.strip())
        scorecard = _compute_resilience_scorecard_from_values(
            emergency_fund=state["emergency_fund"],
            monthly_expenses=state["monthly_expenses"],
            debt=state["debt"],
            virtual_investments=state["virtual_investments"],
            goal_target=100000.0,
            tags=tags,
        )
        chart_data = {
            "labels": ["Start", *[f"Month {d['month_number']}" for d in decs]],
            "series": {
                "cash_savings": [float(row["initial_state"]["virtual_cash"]), *[float(d["state_after"]["virtual_cash"]) for d in decs]],
                "emergency_fund": [float(row["initial_state"]["virtual_emergency_fund"]), *[float(d["state_after"]["virtual_emergency_fund"]) for d in decs]],
                "virtual_investments": [float(row["initial_state"]["virtual_investments"]), *[float(d["state_after"]["virtual_investments"]) for d in decs]],
                "debt": [float(row["initial_state"]["virtual_debt"]), *[float(d["state_after"]["virtual_debt"]) for d in decs]],
            },
        }
        decisions = decs
    else:
        assert db is not None
        session = db.get(LifeSimulationSession, session_id)
        if session is None:
            raise ResourceNotFoundError(f"Life simulation session '{session_id}' not found.")
        state = _snapshot(session)
        history = json.loads(session.state_history_json or "[]")
        decisions = json.loads(session.decision_history_json or "[]")
        tags = json.loads(session.learning_outcomes_json or "[]")
        goals = json.loads(session.goals_json or "{}")
        scorecard = _compute_resilience_scorecard_from_values(
            emergency_fund=state["emergency_fund"],
            monthly_expenses=state["monthly_expenses"],
            debt=state["debt"],
            virtual_investments=state["virtual_investments"],
            goal_target=float(goals.get("goal_target", 100000)),
            tags=tags,
        )
        chart_data = {
            "labels": [f"Month {h['month']}" for h in history],
            "series": {
                "cash_savings": [h["cash_savings"] for h in history],
                "emergency_fund": [h["emergency_fund"] for h in history],
                "virtual_investments": [h["virtual_investments"] for h in history],
                "debt": [h["debt"] for h in history],
                "net_worth": [h["net_worth"] for h in history],
            },
        }

    fallback = (
        f"Annual review complete ({len(decisions)} decisions recorded). "
        f"Your overall financial resilience score is {scorecard['overall_resilience_score']}/100 "
        f"with ending net worth INR {state['net_worth']:,.2f}, emergency fund INR {state['emergency_fund']:,.2f}, "
        f"and debt INR {state['debt']:,.2f}. Remember: strong resilience beats chasing raw returns alone."
    )
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"Write a warm annual financial education review using only these metrics: {state}, {scorecard}",
        fallback_text=fallback,
        system_instruction=LIFE_SYSTEM_INSTRUCTION,
    )
    components = _build_life_components(state, None, report=scorecard)

    return build_response(
        feature="life_decision",
        input_assumptions={"session_id": session_id},
        calculated_results={
            "final_state": state,
            "resilience_scorecard": scorecard,
            "decisions_taken": len(decisions),
            "decision_history": decisions,
            "learning_tags_summary": sorted(set(tags)),
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        chart_data=chart_data,
        components=components,
        warnings=[] if used_live else ["Using deterministic review summary (live Gemini API not active)."],
    )


def restart_life_simulation(
    db: Session | None,
    session_id: str,
    *,
    goal_name: str = "Emergency & Starter Goal",
    goal_target: float = 100000,
    authenticated_user_id: str | None = None,
) -> FeatureResponse:
    """Archive an existing session and start a fresh 12-month simulation from initial settings."""
    if authenticated_user_id:
        repo = LifeSimulationRepository()
        old = repo.get_owned_session(session_id, authenticated_user_id)
        init = old.get("initial_state") or {}
        repo.mark_restarted(session_id, authenticated_user_id)
        return start_life_simulation(
            None,
            StartLifeSimRequest(
                starting_cash=float(init.get("virtual_cash", 25000)),
                starting_emergency_fund=float(init.get("virtual_emergency_fund", 10000)),
                monthly_income=float(init.get("virtual_income", 40000)),
                monthly_expenses=float(init.get("virtual_expenses", 25000)),
                goal_name=goal_name,
                goal_target=goal_target,
            ),
            authenticated_user_id=authenticated_user_id,
        )

    assert db is not None
    old_sess = db.get(LifeSimulationSession, session_id)
    if old_sess is None:
        raise ResourceNotFoundError(f"Life simulation session '{session_id}' not found.")
    old_sess.status = "archived"
    db.commit()
    history = json.loads(old_sess.state_history_json or "[]")
    init_state = history[0] if history else {}
    return start_life_simulation(
        db,
        StartLifeSimRequest(
            user_id=old_sess.user_id,
            starting_cash=float(init_state.get("cash_savings", 25000)),
            starting_emergency_fund=float(init_state.get("emergency_fund", 10000)),
            monthly_income=float(init_state.get("monthly_income", 40000)),
            monthly_expenses=float(init_state.get("monthly_expenses", 25000)),
            goal_name=goal_name,
            goal_target=goal_target,
        ),
    )
