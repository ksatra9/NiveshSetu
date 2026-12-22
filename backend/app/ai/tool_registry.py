"""Allowlisted Gemini Agent tool registry strictly scoped to the authenticated user_id.

NO arbitrary SQL, NO arbitrary Python execution, and NO unrestricted query tools
are ever exposed to Gemini. Every tool uses strict Pydantic input validation
and executes deterministic Python logic or repository operations bound to the
server-verified authenticated user_id.
"""

from typing import Any, Callable, Literal, Optional
from pydantic import BaseModel, Field
from app.ai.gemini_client import GeminiClient
from app.core.data_loader import load_json_dataset
from app.core.exceptions import ConsentRequiredError
from app.database.repositories import (
    AdaptiveSIPRepository,
    AssessmentRepository,
    FearRepository,
    FinancialProfileRepository,
    GoalRepository,
    InsightRepository,
    LearningRepository,
    LifeSimulationRepository,
    PortfolioRepository,
    SimulationRepository,
    TransactionRepository,
    VirtualWalletRepository,
)
from app.schemas.emergency import EmergencySimulationRequest
from app.services.adaptive_learning.gemini_tools import (
    execute_learning_tool,
    get_learning_tool_declarations,
)
from app.services.dashboards.service import compute_financial_readiness
from app.services.emergency_simulator.service import run_emergency_simulation
from app.services.emergency_simulator.tools import (
    execute_emergency_tool,
    get_emergency_tool_declarations,
)
from app.services.fear_detection.gemini_tool import (
    execute_detect_investment_fear_tool,
    get_detect_investment_fear_declaration,
)
from app.services.financial_assessment.tools import (
    execute_assessment_tool,
    get_assessment_tool_declarations,
)
from app.services.financial_education.gemini_tools import (
    execute_education_tool,
    get_education_tool_declarations,
)
from app.services.financial_insights.service import analyse_transactions as _analyse_transactions_service
from app.services.financial_insights.tools import (
    execute_insights_tool,
    get_insights_tool_declarations,
)
from app.services.goal_planning.service import (
    calculate_goal_cost as _calculate_goal_cost_service,
    calculate_required_contribution as _calculate_required_contribution_service,
)
from app.services.goal_planning.tools import (
    execute_goal_tool,
    get_goal_tool_declarations,
)
from app.services.life_decision.tools import (
    execute_life_tool,
    get_life_tool_declarations,
)
from app.services.multilingual.tools import (
    execute_multilingual_tool,
    get_multilingual_tool_declarations,
)
from app.services.panic_simulator.service import (
    calculate_portfolio_loss as _calc_loss,
    calculate_recovery_requirement as _calc_recovery,
    simulate_market_paths as _simulate_market_paths_service,
)
from app.services.panic_simulator.tools import (
    execute_panic_tool,
    get_panic_tool_declarations,
)
from app.services.parallel_lives.tools import (
    execute_parallel_tool,
    get_parallel_tool_declarations,
)
from app.services.scam_awareness.tools import (
    execute_scam_tool,
    get_scam_tool_declarations,
)


# --- Pydantic Schemas for Central Agent Canonical Tools ---

class EmptyArgs(BaseModel):
    pass


class SimulateEmergencyVariantArgs(BaseModel):
    monthly_income: Optional[float] = Field(default=None, gt=0)
    essential_expenses: Optional[float] = Field(default=None, ge=0)
    discretionary_expenses: Optional[float] = Field(default=None, ge=0)
    emi: Optional[float] = Field(default=None, ge=0)
    emergency_savings: Optional[float] = Field(default=None, ge=0)
    accessible_cash_savings: Optional[float] = Field(default=None, ge=0)
    monthly_sip: Optional[float] = Field(default=None, ge=0)
    emergency_duration_months: int = Field(default=3, ge=1, le=24)
    horizon_months: int = Field(default=12, ge=3, le=60)
    medical_cost: float = Field(default=50000.0, ge=0)
    salary_reduction_pct: float = Field(default=30.0, ge=1, le=95)
    inflation_rate_pct: float = Field(default=8.0, ge=0, le=50)
    use_profile: bool = True


class SimulateMarketPathsArgs(BaseModel):
    portfolio_initial_value: float = Field(default=10000.0, gt=0)
    crash_percentage: float = Field(default=30.0, ge=10, le=50)
    decision: Literal[
        "continue_holding",
        "sell_investment",
        "add_virtual_capital",
        "review_liquidity",
        "review_risk_tolerance",
    ] = "continue_holding"
    additional_investment: float = Field(default=0.0, ge=0)
    monthly_sip: float = Field(default=0.0, ge=0)
    horizon_months: int = Field(default=24, ge=3, le=120)
    transaction_cost_pct: float = Field(default=0.0, ge=0, le=5)


class CalculateGoalCostArgs(BaseModel):
    target_amount: float = Field(..., gt=0)
    assumed_inflation_pct: float = Field(default=6.0, ge=0, le=30)
    target_duration_years: float = Field(..., gt=0, le=50)


class CalculateRequiredContributionArgs(BaseModel):
    future_goal_cost: float = Field(..., gt=0)
    existing_savings: float = Field(default=0.0, ge=0)
    hypothetical_return_pct: float = Field(default=8.0, ge=-20, le=30)
    target_duration_years: float = Field(..., gt=0, le=50)


class AnalyseTransactionsArgs(BaseModel):
    consent_given: bool = Field(default=False, description="Must be true before analysing real user transactions.")
    use_synthetic_demo: bool = Field(default=True)
    synthetic_persona: str = Field(default="salaried_starter", description="Synthetic demo persona: salaried_starter or freelancer_irregular.")
    round_up_unit: int = Field(default=10, ge=1, le=500)


class GetFinancialFaqArgs(BaseModel):
    query: str = Field(..., min_length=1, max_length=300)
    topic: Optional[str] = None


class GetLiveMarketTrendsArgs(BaseModel):
    range: str = Field(default="1mo", description="Lookback range: 5d, 1mo, 3mo, or 6mo.")


class GetCommoditiesAndFdArgs(BaseModel):
    city: Optional[str] = Field(default=None, max_length=60, description="Optional Indian city name (e.g. Mumbai, Delhi, Bengaluru).")
    asset: str = Field(default="all", description="Requested category: all, gold, silver, metals, or fd.")


def _clean_json_schema(model_cls: type[BaseModel]) -> dict[str, Any]:
    """Produce a Gemini-safe JSON schema without unsupported nested $defs."""
    raw = model_cls.model_json_schema()
    props: dict[str, Any] = {}
    for k, v in raw.get("properties", {}).items():
        clean_v: dict[str, Any] = {}
        if "anyOf" in v:
            non_null = [t for t in v["anyOf"] if t.get("type") != "null"]
            if non_null:
                clean_v.update({kk: vv for kk, vv in non_null[0].items() if kk != "$ref"})
            else:
                clean_v["type"] = "string"
        else:
            clean_v.update({kk: vv for kk, vv in v.items() if kk not in ("$ref", "title")})
        if "description" in v:
            clean_v["description"] = v["description"]
        clean_v.setdefault("type", "string")
        props[k] = clean_v
    return {
        "type": "object",
        "properties": props,
        "required": raw.get("required", []),
    }


# Canonical 28 tool names explicitly required for the central NiveshSetu AI Agent
REQUIRED_AGENT_TOOLS = (
    "detect_investment_fear",
    "get_financial_lesson",
    "personalise_lesson",
    "generate_learning_path",
    "select_next_lesson",
    "get_learning_progress",
    "simulate_job_loss",
    "simulate_medical_emergency",
    "simulate_inflation",
    "simulate_salary_reduction",
    "compare_emergency_scenarios",
    "simulate_market_crash",
    "simulate_market_paths",
    "evaluate_panic_decision",
    "compare_parallel_lives",
    "start_life_simulation",
    "apply_financial_decision",
    "get_scam_scenario",
    "evaluate_scam_decision",
    "calculate_goal_cost",
    "calculate_required_contribution",
    "compare_goal_scenarios",
    "analyse_transactions",
    "generate_financial_insights",
    "generate_assessment",
    "evaluate_answer",
    "get_financial_profile",
    "get_financial_faq",
)


class AgentToolRegistry:
    """Exposes all allowlisted financial education, simulation, and persistence tools."""

    def __init__(self, user_id: str, conversation_id: str | None = None, *, use_nested_ai: bool = False) -> None:
        self.user_id = user_id
        self.conversation_id = conversation_id
        # Pure deterministic execution inside central agent avoids redundant nested Gemini calls
        self._tool_gemini: GeminiClient | None = None if use_nested_ai else GeminiClient(api_key="", demo_mode=True)
        self._tools: dict[str, Callable[..., dict[str, Any]]] = {
            # 12 core read tools
            "get_financial_profile": self.get_financial_profile,
            "get_financial_readiness": self.get_financial_readiness,
            "get_financial_analytics": self.get_financial_analytics,
            "get_recent_transactions": self.get_recent_transactions,
            "get_learning_progress": self.get_learning_progress,
            "get_investment_fears": self.get_investment_fears,
            "get_financial_goals": self.get_financial_goals,
            "get_simulation_history": self.get_simulation_history,
            "get_active_simulation": self.get_active_simulation,
            "get_assessment_progress": self.get_assessment_progress,
            "get_virtual_portfolio": self.get_virtual_portfolio,
            "get_adaptive_sip_plan": self.get_adaptive_sip_plan,
            "get_financial_insights": self.get_financial_insights,
            # Reviewed FAQ lookup (deterministic JSON search, NO RAG/vectors)
            "get_financial_faq": self.get_financial_faq,
            # Live NSE/BSE market index snapshot (informational only)
            "get_live_market_trends": self.get_live_market_trends,
            # Live gold, silver, metals (INR) & indicative Indian FD rates
            "get_live_commodities_and_fd_rates": self.get_live_commodities_and_fd_rates,
            # Feature 1: Fear Detection
            "detect_investment_fear": self.detect_investment_fear,
            # Feature 2: Personalised Financial Education
            "get_financial_lesson": self.get_financial_lesson,
            "personalise_lesson": self.personalise_lesson,
            "personalise_financial_lesson": self.personalise_financial_lesson,
            "explain_financial_concept": self.explain_financial_concept,
            # Feature 3: Adaptive Learning Journey
            "generate_learning_path": self.generate_learning_path,
            "select_next_lesson": self.select_next_lesson,
            # Feature 4: Financial Emergency Simulator
            "simulate_financial_emergency": self.simulate_financial_emergency,
            "simulate_job_loss": self.simulate_job_loss,
            "simulate_medical_emergency": self.simulate_medical_emergency,
            "simulate_inflation": self.simulate_inflation,
            "simulate_salary_reduction": self.simulate_salary_reduction,
            "compare_emergency_scenarios": self.compare_emergency_scenarios,
            # Feature 5: Investment Panic Simulator
            "simulate_market_crash": self.simulate_market_crash,
            "simulate_market_paths": self.simulate_market_paths,
            "evaluate_panic_decision": self.evaluate_panic_decision,
            # Feature 6: Parallel Financial Lives
            "compare_parallel_lives": self.compare_parallel_lives,
            "simulate_return_scenarios": self.simulate_return_scenarios,
            # Feature 7: Life Decision Simulator
            "start_life_simulation": self.start_life_simulation,
            "apply_financial_decision": self.apply_financial_decision,
            "apply_life_decision": self.apply_life_decision,
            "get_life_simulation_report": self.get_life_simulation_report,
            # Feature 8: Investment Scam Awareness
            "analyse_suspicious_message": self.analyse_suspicious_message,
            "evaluate_scam_decision": self.evaluate_scam_decision,
            "get_scam_scenario": self.get_scam_scenario,
            # Feature 9: Financial Goal Planning
            "calculate_goal_cost": self.calculate_goal_cost,
            "calculate_required_contribution": self.calculate_required_contribution,
            "simulate_goal_plan": self.simulate_goal_plan,
            "compare_goal_scenarios": self.compare_goal_scenarios,
            "create_financial_goal": self.create_financial_goal,
            # Feature 10: Personalised Financial Insights
            "analyse_transactions": self.analyse_transactions,
            "generate_financial_insights": self.generate_financial_insights,
            "get_insights_summary": self.get_insights_summary,
            # Feature 11: Interactive Financial Assessment
            "generate_assessment": self.generate_assessment,
            "start_financial_assessment": self.start_financial_assessment,
            "evaluate_answer": self.evaluate_answer,
            "submit_assessment_answer": self.submit_assessment_answer,
            "get_assessment_results": self.get_assessment_results,
            # Feature 12: Sarvam AI Multilingual Companion
            "detect_language": self.detect_language,
            "translate_financial_text": self.translate_financial_text,
            "process_multilingual_message": self.process_multilingual_message,
            # 7 controlled core persistence write tools
            "save_investment_fear": self.save_investment_fear,
            "save_simulation_result": self.save_simulation_result,
            "save_learning_progress": self.save_learning_progress,
            "save_assessment_answer": self.save_assessment_answer,
            "save_financial_goal": self.save_financial_goal,
            "save_financial_insight": self.save_financial_insight,
            "save_life_simulation_decision": self.save_life_simulation_decision,
        }

    @property
    def allowlist(self) -> list[str]:
        return list(self._tools.keys())

    def execute(self, tool_name: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if tool_name not in self._tools:
            raise PermissionError(f"Tool '{tool_name}' is not in the allowlist.")
        if {"user_id", "authenticated_user_id", "conversation_id", "actor_id"} & set(params or {}):
            raise PermissionError("Identity and conversation come from authentication.")
        fn = self._tools[tool_name]
        return fn(**(params or {}))

    def _canonical_extra_declarations(self) -> list[Any]:
        from google.genai import types

        base_edu = {d.name: d for d in get_education_tool_declarations()}
        base_life = {d.name: d for d in get_life_tool_declarations()}
        base_assess = {d.name: d for d in get_assessment_tool_declarations()}

        return [
            types.FunctionDeclaration(
                name="get_financial_profile",
                description="Retrieve the authenticated user's authorised financial profile (income, expenses, EMI, emergency fund, SIP).",
                parameters_json_schema=_clean_json_schema(EmptyArgs),
            ),
            types.FunctionDeclaration(
                name="get_financial_faq",
                description="Look up reviewed NiveshSetu AI financial FAQ facts by keyword or topic (no vector DB/RAG).",
                parameters_json_schema=_clean_json_schema(GetFinancialFaqArgs),
            ),
            types.FunctionDeclaration(
                name="get_live_market_trends",
                description="Fetch live/latest Indian stock market index data (NIFTY 50, BSE SENSEX, NIFTY Bank) including price, 1-day/1-week/1-month ups and downs, and trend direction. Use whenever the user asks about current market trends, ups and downs, or how the market is doing.",
                parameters_json_schema=_clean_json_schema(GetLiveMarketTrendsArgs),
            ),
            types.FunctionDeclaration(
                name="get_live_commodities_and_fd_rates",
                description="Fetch live indicative Indian prices for Gold (24K & 22K per 10g plus NSE GOLDBEES ETF), Silver (per 1kg plus NSE SILVERBEES ETF), Platinum (per 10g), Copper (per 1kg) using live international futures + live USD/INR, and indicative Indian bank Fixed Deposit (FD) interest rate ranges. Use whenever the user asks for current gold, silver, platinum, copper/metal prices (including in Indian cities like Mumbai or Delhi) or current FD interest rates.",
                parameters_json_schema=_clean_json_schema(GetCommoditiesAndFdArgs),
            ),
            types.FunctionDeclaration(
                name="simulate_job_loss",
                description="Simulate a hypothetical job loss emergency using deterministic 3-timeline cash-flow math.",
                parameters_json_schema=_clean_json_schema(SimulateEmergencyVariantArgs),
            ),
            types.FunctionDeclaration(
                name="simulate_medical_emergency",
                description="Simulate a hypothetical medical expense shock using deterministic 3-timeline cash-flow math.",
                parameters_json_schema=_clean_json_schema(SimulateEmergencyVariantArgs),
            ),
            types.FunctionDeclaration(
                name="simulate_inflation",
                description="Simulate elevated inflation eroding purchasing power and cash flow over time.",
                parameters_json_schema=_clean_json_schema(SimulateEmergencyVariantArgs),
            ),
            types.FunctionDeclaration(
                name="simulate_salary_reduction",
                description="Simulate a percentage salary reduction across normal, unchanged SIP, and paused SIP timelines.",
                parameters_json_schema=_clean_json_schema(SimulateEmergencyVariantArgs),
            ),
            types.FunctionDeclaration(
                name="simulate_market_paths",
                description="Simulate 5 illustrative post-crash market paths (never assuming markets always recover).",
                parameters_json_schema=_clean_json_schema(SimulateMarketPathsArgs),
            ),
            types.FunctionDeclaration(
                name="calculate_goal_cost",
                description="Calculate the deterministic inflation-adjusted future cost of a financial goal.",
                parameters_json_schema=_clean_json_schema(CalculateGoalCostArgs),
            ),
            types.FunctionDeclaration(
                name="calculate_required_contribution",
                description="Calculate the required monthly contribution to reach an inflation-adjusted goal under a hypothetical return rate.",
                parameters_json_schema=_clean_json_schema(CalculateRequiredContributionArgs),
            ),
            types.FunctionDeclaration(
                name="analyse_transactions",
                description="Compute statistical cash-flow, savings ratio, category spend, and anomaly indicators on consented or synthetic demo transactions.",
                parameters_json_schema=_clean_json_schema(AnalyseTransactionsArgs),
            ),
            types.FunctionDeclaration(
                name="personalise_lesson",
                description=base_edu["personalise_financial_lesson"].description,
                parameters_json_schema=base_edu["personalise_financial_lesson"].parameters_json_schema,
            ),
            types.FunctionDeclaration(
                name="apply_financial_decision",
                description=base_life["apply_life_decision"].description,
                parameters_json_schema=base_life["apply_life_decision"].parameters_json_schema,
            ),
            types.FunctionDeclaration(
                name="generate_assessment",
                description=base_assess["start_financial_assessment"].description,
                parameters_json_schema=base_assess["start_financial_assessment"].parameters_json_schema,
            ),
            types.FunctionDeclaration(
                name="evaluate_answer",
                description=base_assess["submit_assessment_answer"].description,
                parameters_json_schema=base_assess["submit_assessment_answer"].parameters_json_schema,
            ),
        ]

    def get_gemini_tool_declarations(self) -> list[Any]:
        """Return deduplicated validated google-genai FunctionDeclaration objects across Features 1–12."""
        decls = [
            get_detect_investment_fear_declaration(),
            *get_education_tool_declarations(),
            *get_learning_tool_declarations(),
            *get_emergency_tool_declarations(),
            *get_panic_tool_declarations(),
            *get_parallel_tool_declarations(),
            *get_life_tool_declarations(),
            *get_scam_tool_declarations(),
            *get_goal_tool_declarations(),
            *get_insights_tool_declarations(),
            *get_assessment_tool_declarations(),
            *get_multilingual_tool_declarations(),
            *self._canonical_extra_declarations(),
        ]
        for name, description in {
            "get_financial_readiness": "Get the current financial readiness score, surplus and coverage for the signed-in user. Use for readiness questions.",
            "get_virtual_portfolio": "Read virtual holdings and balances.",
            "get_adaptive_sip_plan": "Read the current virtual SIP plan.",
            "get_simulation_history": "Read recent hypothetical simulation results.",
            "get_financial_goals": "Read the current user's saved goals.",
            "get_financial_analytics": "Read aggregate spending, savings and cash flow.",
        }.items():
            from google.genai import types
            decls.append(types.FunctionDeclaration(name=name, description=description, parameters_json_schema=_clean_json_schema(EmptyArgs)))
        # Deduplicate preserving order
        seen: set[str] = set()
        unique: list[Any] = []
        for d in decls:
            if d.name not in seen:
                seen.add(d.name)
                unique.append(d)
        return unique

    def describe_capabilities(self) -> list[dict[str, Any]]:
        """Return public, secret-free metadata for every Gemini-callable tool."""
        return [
            {
                "name": d.name,
                "description": d.description,
                "parameters": d.parameters_json_schema,
            }
            for d in self.get_gemini_tool_declarations()
        ]

    def _resolve_emergency_defaults(self, args: SimulateEmergencyVariantArgs) -> dict[str, Any]:
        fp: dict[str, Any] = {}
        if args.use_profile:
            fp = FinancialProfileRepository().get_by_user(self.user_id) or {}
            if not fp and args.monthly_income is None:
                from app.core.exceptions import InvalidInputError
                raise InvalidInputError("Enter your profile or provide simulation assumptions.")
        return {
            "monthly_income": args.monthly_income if args.monthly_income is not None else float(fp.get("monthly_income", 35000.0)),
            "essential_expenses": args.essential_expenses if args.essential_expenses is not None else float(fp.get("monthly_essential_expenses", 18000.0)),
            "discretionary_expenses": args.discretionary_expenses if args.discretionary_expenses is not None else float(fp.get("monthly_discretionary_expenses", 4000.0)),
            "emi": args.emi if args.emi is not None else float(fp.get("monthly_emi", 5000.0)),
            "emergency_savings": args.emergency_savings if args.emergency_savings is not None else float(fp.get("emergency_fund", 50000.0)),
            "accessible_cash_savings": args.accessible_cash_savings if args.accessible_cash_savings is not None else 0.0,
            "monthly_sip": args.monthly_sip if args.monthly_sip is not None else float(fp.get("monthly_sip", 2000.0)),
            "emergency_duration_months": args.emergency_duration_months,
            "horizon_months": max(args.horizon_months, args.emergency_duration_months),
        }

    # --- 12 Core Read Tools ---
    def get_financial_profile(self) -> dict[str, Any]:
        return {"financial_profile": FinancialProfileRepository().get_by_user(self.user_id)}

    def get_financial_analytics(self):
        from app.services.dashboards.service import build_analytics_snapshot
        return {"analytics": build_analytics_snapshot(self.user_id)["snapshot"]}

    def get_financial_readiness(self) -> dict[str, Any]:
        return {"readiness": compute_financial_readiness(self.user_id)["latest"]}

    def get_recent_transactions(self, limit: int = 10) -> dict[str, Any]:
        return {"transactions": TransactionRepository().list_for_user(self.user_id, limit=min(limit, 50))}

    def get_learning_progress(self) -> dict[str, Any]:
        repo = LearningRepository()
        report = execute_learning_tool(
            "get_learning_progress",
            user_id=self.user_id,
            conversation_id=self.conversation_id,
            arguments={},
            log_tool_call=False,
        )
        return {
            "active_path": repo.get_active_path(self.user_id),
            "progress": repo.list_progress(self.user_id),
            "calculated_results": report["calculated_results"],
            "chatbot_components": report["chatbot_components"],
        }

    def get_investment_fears(self) -> dict[str, Any]:
        return {"fears": FearRepository().list_for_user(self.user_id, limit=5)}

    def get_financial_goals(self) -> dict[str, Any]:
        return {"goals": GoalRepository().list_for_user(self.user_id)}

    def get_simulation_history(self, simulation_type: str | None = None, limit: int = 5) -> dict[str, Any]:
        return {"simulations": SimulationRepository().list_for_user(self.user_id, simulation_type=simulation_type, limit=min(limit, 20))}

    def get_active_simulation(self) -> dict[str, Any]:
        return {"active_life_session": LifeSimulationRepository().get_active_session(self.user_id)}

    def get_assessment_progress(self) -> dict[str, Any]:
        return {"sessions": AssessmentRepository().list_sessions(self.user_id, limit=5)}

    def get_virtual_portfolio(self) -> dict[str, Any]:
        return {
            "wallet": VirtualWalletRepository().get_or_create_wallet(self.user_id),
            "holdings": PortfolioRepository().list_holdings(self.user_id),
        }

    def get_adaptive_sip_plan(self) -> dict[str, Any]:
        repo = AdaptiveSIPRepository()
        return {"plan": repo.get_active_plan(self.user_id), "history": repo.list_history(self.user_id, limit=6)}

    def get_financial_insights(self) -> dict[str, Any]:
        return {"insights": InsightRepository().list_for_user(self.user_id, limit=10)}

    # --- Reviewed FAQ Tool ---
    def get_financial_faq(self, **kwargs: Any) -> dict[str, Any]:
        validated = GetFinancialFaqArgs.model_validate(kwargs)
        faqs = load_json_dataset("financial_faqs.json")
        q_tokens = {w for w in validated.query.lower().replace("?", "").split() if len(w) > 2}
        matches = []
        for item in faqs:
            if validated.topic and validated.topic.lower() not in item.get("topic", "").lower():
                continue
            hay = f"{item.get('topic', '')} {item.get('question', '')} {item.get('answer', '')}".lower()
            score = sum(1 for tok in q_tokens if tok in hay)
            if score > 0 or validated.topic:
                matches.append((score, item))
        matches.sort(key=lambda pair: pair[0], reverse=True)
        selected = [m[1] for m in matches[:3]] or faqs[:2]
        return {
            "feature": "financial_faq",
            "status": "success",
            "calculated_results": {"faqs": selected, "match_count": len(selected)},
            "educational_explanation": selected[0]["answer"] if selected else "No matching FAQ found.",
        }

    # --- Live NSE/BSE Market Snapshot Tool (informational only, no advice) ---
    def get_live_market_trends(self, **kwargs: Any) -> dict[str, Any]:
        import urllib.request
        import urllib.parse
        import json as _json
        from datetime import datetime, timezone

        validated = GetLiveMarketTrendsArgs.model_validate(kwargs)
        lookback = validated.range if validated.range in ("5d", "1mo", "3mo", "6mo") else "1mo"
        benchmarks = [
            ("NIFTY 50 (NSE)", "^NSEI"),
            ("SENSEX (BSE)", "^BSESN"),
            ("NIFTY Bank (NSE)", "^NSEBANK"),
        ]
        indices: list[dict[str, Any]] = []
        errors: list[str] = []

        for label, symbol in benchmarks:
            try:
                encoded = urllib.parse.quote(symbol, safe="")
                url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?interval=1d&range={lookback}"
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=5) as resp:
                    payload = _json.loads(resp.read().decode("utf-8"))
                result = payload["chart"]["result"][0]
                meta = result["meta"]
                closes = [c for c in result["indicators"]["quote"][0]["close"] if c is not None]
                price = round(float(meta.get("regularMarketPrice") or closes[-1]), 2)
                prev_day = round(float(closes[-2] if len(closes) >= 2 else meta.get("chartPreviousClose", price)), 2)
                prev_week = round(float(closes[-6] if len(closes) >= 6 else closes[0]), 2)
                start_val = round(float(closes[0] if closes else meta.get("chartPreviousClose", price)), 2)

                day_chg = round(price - prev_day, 2)
                day_pct = round((day_chg / prev_day) * 100, 2) if prev_day else 0.0
                week_chg = round(price - prev_week, 2)
                week_pct = round((week_chg / prev_week) * 100, 2) if prev_week else 0.0
                period_chg = round(price - start_val, 2)
                period_pct = round((period_chg / start_val) * 100, 2) if start_val else 0.0

                high = round(float(max(closes)), 2) if closes else price
                low = round(float(min(closes)), 2) if closes else price
                trend = "Upward" if period_pct > 1.0 else "Downward" if period_pct < -1.0 else "Sideways / Mixed"
                mkt_ts = meta.get("regularMarketTime")
                as_of = (
                    datetime.fromtimestamp(mkt_ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                    if mkt_ts else datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                )
                indices.append({
                    "name": label,
                    "symbol": symbol,
                    "latest_price": price,
                    "day_change": day_chg,
                    "day_change_pct": day_pct,
                    "week_change": week_chg,
                    "week_change_pct": week_pct,
                    "period_range": lookback,
                    "period_change": period_chg,
                    "period_change_pct": period_pct,
                    "period_high": high,
                    "period_low": low,
                    "trend": trend,
                    "as_of": as_of,
                })
            except Exception as exc:
                errors.append(f"{label}: {type(exc).__name__}")

        if not indices:
            return {
                "feature": "live_market_trends",
                "status": "unavailable",
                "calculated_results": {"indices": [], "errors": errors},
                "educational_explanation": "Live NSE/BSE market data is temporarily unreachable. Please retry shortly or check NSE/BSE official sites.",
            }

        summary_lines = [
            f"{item['name']}: {item['latest_price']} ({item['day_change_pct']:+.2f}% 1D, {item['period_change_pct']:+.2f}% over {lookback}, trend: {item['trend']})"
            for item in indices
        ]
        return {
            "feature": "live_market_trends",
            "status": "success",
            "source": "Yahoo Finance (delayed NSE/BSE index feed)",
            "calculated_results": {
                "indices": indices,
                "range": lookback,
                "as_of": indices[0]["as_of"],
                "disclaimer": "Informational market snapshot only — not investment advice or a prediction of future returns.",
            },
            "educational_explanation": " | ".join(summary_lines),
        }

    # --- Live Gold, Silver, Metals & Indicative Indian FD Rates Tool ---
    def get_live_commodities_and_fd_rates(self, **kwargs: Any) -> dict[str, Any]:
        import concurrent.futures
        import json as _json
        import urllib.parse
        import urllib.request
        from datetime import datetime, timezone

        validated = GetCommoditiesAndFdArgs.model_validate(kwargs)
        city = validated.city.strip() if validated.city else None
        asset = (validated.asset or "all").strip().lower()

        symbols = [
            "INR=X",
            "GC=F",
            "SI=F",
            "PL=F",
            "HG=F",
            "GOLDBEES.NS",
            "SILVERBEES.NS",
        ]

        def _fetch(sym: str) -> tuple[str, dict[str, Any] | None, str | None]:
            try:
                encoded = urllib.parse.quote(sym, safe="")
                url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?interval=1d&range=5d"
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=5) as resp:
                    payload = _json.loads(resp.read().decode("utf-8"))
                result = payload["chart"]["result"][0]
                meta = result["meta"]
                closes = [c for c in result["indicators"]["quote"][0]["close"] if c is not None]
                price = float(meta.get("regularMarketPrice") or closes[-1])
                prev_day = float(closes[-2] if len(closes) >= 2 else meta.get("chartPreviousClose", price))
                day_chg_pct = round(((price - prev_day) / prev_day) * 100, 2) if prev_day else 0.0
                mkt_ts = meta.get("regularMarketTime")
                as_of = (
                    datetime.fromtimestamp(mkt_ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                    if mkt_ts else datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                )
                return sym, {"price": price, "day_change_pct": day_chg_pct, "as_of": as_of}, None
            except Exception as exc:
                return sym, None, type(exc).__name__

        quotes: dict[str, dict[str, Any]] = {}
        errors: dict[str, str] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=7) as pool:
            for sym, data, err in pool.map(_fetch, symbols):
                if data is not None:
                    quotes[sym] = data
                elif err:
                    errors[sym] = err

        usd_inr = round(quotes["INR=X"]["price"], 4) if "INR=X" in quotes else 86.0
        usd_inr_is_live = "INR=X" in quotes
        troy_oz_grams = 31.1034768
        lb_kg = 0.45359237
        duty_gst_multiplier = 1.06 * 1.03

        as_of_ts = (
            next((quotes[s]["as_of"] for s in ("GC=F", "SI=F", "INR=X", "GOLDBEES.NS") if s in quotes), None)
            or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        )

        metals: dict[str, Any] = {}
        if "GC=F" in quotes:
            gc_usd = quotes["GC=F"]["price"]
            spot_10g = round(gc_usd * usd_inr / troy_oz_grams * 10, 2)
            retail_24k = round(spot_10g * duty_gst_multiplier, 2)
            retail_22k = round(retail_24k * (22 / 24), 2)
            metals["gold"] = {
                "name": "Gold",
                "international_usd_per_oz": round(gc_usd, 2),
                "spot_inr_per_10g": spot_10g,
                "estimated_india_retail_24k_per_10g": retail_24k,
                "estimated_india_retail_22k_per_10g": retail_22k,
                "day_change_pct": quotes["GC=F"]["day_change_pct"],
                "etf_nse_symbol": "GOLDBEES.NS",
                "etf_price_inr": round(quotes["GOLDBEES.NS"]["price"], 2) if "GOLDBEES.NS" in quotes else None,
                "etf_day_change_pct": quotes["GOLDBEES.NS"]["day_change_pct"] if "GOLDBEES.NS" in quotes else None,
            }
        elif "GOLDBEES.NS" in quotes:
            metals["gold"] = {
                "name": "Gold",
                "etf_nse_symbol": "GOLDBEES.NS",
                "etf_price_inr": round(quotes["GOLDBEES.NS"]["price"], 2),
                "etf_day_change_pct": quotes["GOLDBEES.NS"]["day_change_pct"],
            }

        if "SI=F" in quotes:
            si_usd = quotes["SI=F"]["price"]
            spot_kg = round(si_usd * usd_inr / troy_oz_grams * 1000, 2)
            retail_kg = round(spot_kg * duty_gst_multiplier, 2)
            metals["silver"] = {
                "name": "Silver",
                "international_usd_per_oz": round(si_usd, 2),
                "spot_inr_per_kg": spot_kg,
                "estimated_india_retail_per_kg": retail_kg,
                "day_change_pct": quotes["SI=F"]["day_change_pct"],
                "etf_nse_symbol": "SILVERBEES.NS",
                "etf_price_inr": round(quotes["SILVERBEES.NS"]["price"], 2) if "SILVERBEES.NS" in quotes else None,
                "etf_day_change_pct": quotes["SILVERBEES.NS"]["day_change_pct"] if "SILVERBEES.NS" in quotes else None,
            }
        elif "SILVERBEES.NS" in quotes:
            metals["silver"] = {
                "name": "Silver",
                "etf_nse_symbol": "SILVERBEES.NS",
                "etf_price_inr": round(quotes["SILVERBEES.NS"]["price"], 2),
                "etf_day_change_pct": quotes["SILVERBEES.NS"]["day_change_pct"],
            }

        if "PL=F" in quotes:
            pl_usd = quotes["PL=F"]["price"]
            metals["platinum"] = {
                "name": "Platinum",
                "international_usd_per_oz": round(pl_usd, 2),
                "spot_inr_per_10g": round(pl_usd * usd_inr / troy_oz_grams * 10, 2),
                "day_change_pct": quotes["PL=F"]["day_change_pct"],
            }

        if "HG=F" in quotes:
            hg_usd = quotes["HG=F"]["price"]
            metals["copper"] = {
                "name": "Copper",
                "international_usd_per_lb": round(hg_usd, 4),
                "spot_inr_per_kg": round(hg_usd * usd_inr / lb_kg, 2),
                "day_change_pct": quotes["HG=F"]["day_change_pct"],
            }

        reference_fd_rates_india = {
            "label": "Indicative public reference ranges (not guaranteed live bank quotes)",
            "major_banks": {
                "examples": "SBI, HDFC Bank, ICICI Bank, Axis Bank",
                "1_year": "6.25% – 7.00% p.a. (Senior citizens: ~6.75% – 7.50% p.a.)",
                "2_to_3_years": "6.50% – 7.25% p.a. (Senior citizens: ~7.00% – 7.75% p.a.)",
                "5_year_tax_saving": "6.25% – 7.00% p.a. (Senior citizens: ~6.75% – 7.50% p.a.)",
            },
            "small_finance_banks": "7.50% – 8.50% p.a. (Senior citizens: up to ~9.00% p.a.; higher risk/return profile)",
            "post_office_time_deposit_5yr": "7.50% p.a. (Government-backed, revised quarterly)",
            "dicgc_insurance_note": "Bank FDs are insured by DICGC up to ₹5 lakh per depositor per bank (principal + interest).",
            "verify_note": "Verify exact current rates and premature withdrawal rules on the bank's official website.",
        }

        summary_parts: list[str] = []
        if "gold" in metals and "estimated_india_retail_24k_per_10g" in metals["gold"]:
            g = metals["gold"]
            summary_parts.append(
                f"Gold (est. India retail): 24K ₹{g['estimated_india_retail_24k_per_10g']:,.2f}/10g, "
                f"22K ₹{g['estimated_india_retail_22k_per_10g']:,.2f}/10g ({g['day_change_pct']:+.2f}% 1D)"
            )
        if "silver" in metals and "estimated_india_retail_per_kg" in metals["silver"]:
            s = metals["silver"]
            summary_parts.append(
                f"Silver (est. India retail): ₹{s['estimated_india_retail_per_kg']:,.2f}/kg ({s['day_change_pct']:+.2f}% 1D)"
            )
        if "platinum" in metals:
            p = metals["platinum"]
            summary_parts.append(f"Platinum (spot): ₹{p['spot_inr_per_10g']:,.2f}/10g ({p['day_change_pct']:+.2f}% 1D)")
        if "copper" in metals:
            c = metals["copper"]
            summary_parts.append(f"Copper (spot): ₹{c['spot_inr_per_kg']:,.2f}/kg ({c['day_change_pct']:+.2f}% 1D)")
        summary_parts.append("Major bank 1Y FD reference range: ~6.25% – 7.00% p.a.")

        city_note = (
            f"Local city retail jewellery rates in {city} (e.g. IBJA / local bullion market) may vary slightly due to city bullion premiums, taxes, and making charges."
            if city else
            "Local city retail jewellery rates (e.g. IBJA / Mumbai / Delhi) may vary slightly due to local bullion premiums, taxes, and making charges."
        )

        return {
            "feature": "live_commodities_and_fd_rates",
            "status": "success" if metals else "partial",
            "source": "Yahoo Finance live international bullion/metal futures + live USD/INR + NSE ETFs; indicative Indian FD reference ranges",
            "calculated_results": {
                "city_requested": city,
                "asset_requested": asset,
                "usd_inr_rate": usd_inr,
                "usd_inr_is_live": usd_inr_is_live,
                "duty_gst_assumption": "Approx. 6% customs duty + 3% GST applied to spot gold/silver for estimated India retail prices",
                "metals": metals,
                "reference_fd_rates_india": reference_fd_rates_india,
                "as_of": as_of_ts,
                "city_rate_note": city_note,
                "errors": errors or None,
                "disclaimer": "Indicative informational snapshot only — not investment advice, a binding retail quote, or a prediction of future returns.",
            },
            "educational_explanation": " | ".join(summary_parts),
        }

    # --- Feature 1–12 Callable Tools ---
    def detect_investment_fear(self, **kwargs: Any) -> dict[str, Any]:
        return execute_detect_investment_fear_tool(
            user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def get_financial_lesson(self, **kwargs: Any) -> dict[str, Any]:
        return execute_education_tool(
            "get_financial_lesson", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def personalise_lesson(self, **kwargs: Any) -> dict[str, Any]:
        return self.personalise_financial_lesson(**kwargs)

    def personalise_financial_lesson(self, **kwargs: Any) -> dict[str, Any]:
        return execute_education_tool(
            "personalise_financial_lesson", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def explain_financial_concept(self, **kwargs: Any) -> dict[str, Any]:
        return execute_education_tool(
            "explain_financial_concept", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def generate_learning_path(self, **kwargs: Any) -> dict[str, Any]:
        return execute_learning_tool(
            "generate_learning_path", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def select_next_lesson(self, **kwargs: Any) -> dict[str, Any]:
        return execute_learning_tool(
            "select_next_lesson", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def simulate_financial_emergency(self, **kwargs: Any) -> dict[str, Any]:
        return execute_emergency_tool(
            "simulate_financial_emergency", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def _run_emergency_variant(self, emergency_type: str, kwargs: dict[str, Any]) -> dict[str, Any]:
        validated = SimulateEmergencyVariantArgs.model_validate(kwargs)
        base = self._resolve_emergency_defaults(validated)
        req_payload: dict[str, Any] = {
            **base,
            "emergency_type": emergency_type,
            "conversation_id": self.conversation_id,
        }
        if emergency_type == "medical_emergency":
            req_payload["emergency_cost"] = validated.medical_cost
        elif emergency_type == "salary_reduction":
            req_payload["salary_reduction_pct"] = validated.salary_reduction_pct
        elif emergency_type == "inflation":
            req_payload["inflation_rate_pct"] = validated.inflation_rate_pct
        return run_emergency_simulation(
            EmergencySimulationRequest(**req_payload),
            authenticated_user_id=self.user_id,
            gemini_client=self._tool_gemini,
        ).model_dump()

    def simulate_job_loss(self, **kwargs: Any) -> dict[str, Any]:
        return self._run_emergency_variant("job_loss", kwargs)

    def simulate_medical_emergency(self, **kwargs: Any) -> dict[str, Any]:
        return self._run_emergency_variant("medical_emergency", kwargs)

    def simulate_inflation(self, **kwargs: Any) -> dict[str, Any]:
        return self._run_emergency_variant("inflation", kwargs)

    def simulate_salary_reduction(self, **kwargs: Any) -> dict[str, Any]:
        return self._run_emergency_variant("salary_reduction", kwargs)

    def compare_emergency_scenarios(self, **kwargs: Any) -> dict[str, Any]:
        return execute_emergency_tool(
            "compare_emergency_scenarios", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def simulate_market_crash(self, **kwargs: Any) -> dict[str, Any]:
        return execute_panic_tool(
            "simulate_market_crash", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def simulate_market_paths(self, **kwargs: Any) -> dict[str, Any]:
        validated = SimulateMarketPathsArgs.model_validate(kwargs)
        loss = _calc_loss(validated.portfolio_initial_value, validated.crash_percentage)
        rec = _calc_recovery(validated.crash_percentage)
        paths = _simulate_market_paths_service(
            loss["crashed_value"],
            decision=validated.decision,
            additional_investment=validated.additional_investment,
            monthly_sip=validated.monthly_sip,
            horizon_months=validated.horizon_months,
            transaction_cost_pct=validated.transaction_cost_pct,
        )
        return {
            "feature": "panic_simulator",
            "status": "success",
            "is_simulation": True,
            "simulation": True,
            "calculated_results": {
                "loss_summary": loss,
                "recovery_requirement": rec,
                "paths_summary": paths,
            },
            "chart_data": {"paths": {k: v.get("timeline", []) for k, v in paths.items() if isinstance(v, dict)}},
            "educational_explanation": (
                f"After a hypothetical {validated.crash_percentage}% drop on ₹{validated.portfolio_initial_value:,.0f}, "
                f"portfolio value becomes ₹{loss['crashed_value']:,.0f}, requiring a {rec['required_gain_pct_to_recover']}% "
                "gain to recover. Recovery is never guaranteed."
            ),
        }

    def evaluate_panic_decision(self, **kwargs: Any) -> dict[str, Any]:
        return execute_panic_tool(
            "evaluate_panic_decision", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def compare_parallel_lives(self, **kwargs: Any) -> dict[str, Any]:
        return execute_parallel_tool(
            "compare_parallel_lives", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def simulate_return_scenarios(self, **kwargs: Any) -> dict[str, Any]:
        return execute_parallel_tool(
            "simulate_return_scenarios", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def start_life_simulation(self, **kwargs: Any) -> dict[str, Any]:
        return execute_life_tool(
            "start_life_simulation", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def apply_financial_decision(self, **kwargs: Any) -> dict[str, Any]:
        return self.apply_life_decision(**kwargs)

    def apply_life_decision(self, **kwargs: Any) -> dict[str, Any]:
        return execute_life_tool(
            "apply_life_decision", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def get_life_simulation_report(self, **kwargs: Any) -> dict[str, Any]:
        return execute_life_tool(
            "get_life_simulation_report", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def analyse_suspicious_message(self, **kwargs: Any) -> dict[str, Any]:
        return execute_scam_tool(
            "analyse_suspicious_message", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def evaluate_scam_decision(self, **kwargs: Any) -> dict[str, Any]:
        return execute_scam_tool(
            "evaluate_scam_decision", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def get_scam_scenario(self, **kwargs: Any) -> dict[str, Any]:
        return execute_scam_tool(
            "get_scam_scenario", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def calculate_goal_cost(self, **kwargs: Any) -> dict[str, Any]:
        validated = CalculateGoalCostArgs.model_validate(kwargs)
        cost = _calculate_goal_cost_service(
            validated.target_amount,
            validated.assumed_inflation_pct,
            validated.target_duration_years,
        )
        return {
            "feature": "goal_planning",
            "status": "success",
            "is_simulation": True,
            "simulation": True,
            "calculated_results": cost,
            "educational_explanation": (
                f"At {validated.assumed_inflation_pct}% assumed inflation over {validated.target_duration_years} years, "
                f"a goal costing ₹{cost['present_goal_cost']:,.0f} today could require "
                f"approximately ₹{cost['future_inflation_adjusted_cost']:,.0f}."
            ),
        }

    def calculate_required_contribution(self, **kwargs: Any) -> dict[str, Any]:
        validated = CalculateRequiredContributionArgs.model_validate(kwargs)
        req_monthly = _calculate_required_contribution_service(
            validated.future_goal_cost,
            validated.existing_savings,
            validated.hypothetical_return_pct,
            validated.target_duration_years,
        )
        return {
            "feature": "goal_planning",
            "status": "success",
            "is_simulation": True,
            "simulation": True,
            "calculated_results": {
                "required_monthly_contribution": req_monthly,
                "future_goal_cost": validated.future_goal_cost,
                "existing_savings": validated.existing_savings,
                "hypothetical_return_pct": validated.hypothetical_return_pct,
                "target_duration_years": validated.target_duration_years,
            },
            "educational_explanation": (
                f"To reach ₹{validated.future_goal_cost:,.0f} in {validated.target_duration_years} years "
                f"with ₹{validated.existing_savings:,.0f} saved and a hypothetical {validated.hypothetical_return_pct}% "
                f"annual return, the estimated monthly contribution is ₹{req_monthly:,.0f}. Returns are not guaranteed."
            ),
        }

    def simulate_goal_plan(self, **kwargs: Any) -> dict[str, Any]:
        return execute_goal_tool(
            "simulate_goal_plan", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def compare_goal_scenarios(self, **kwargs: Any) -> dict[str, Any]:
        return execute_goal_tool(
            "compare_goal_scenarios", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def create_financial_goal(self, **kwargs: Any) -> dict[str, Any]:
        return execute_goal_tool(
            "create_financial_goal", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def analyse_transactions(self, **kwargs: Any) -> dict[str, Any]:
        validated = AnalyseTransactionsArgs.model_validate(kwargs)
        if not validated.use_synthetic_demo and not validated.consent_given:
            raise ConsentRequiredError("Explicit user consent is required before analysing real transactions.")
        from app.database.supabase_client import DEMO_USER_ID
        from app.database.repositories import ProfileRepository
        profile = ProfileRepository().get_by_id(self.user_id) or {}
        if self.user_id == DEMO_USER_ID or profile.get("financial_data_consent"):
            rows = TransactionRepository().list_for_user(self.user_id, limit=500)
            txns = [{"date": str(t["transaction_at"])[:10], "type": t["transaction_type"],
                     "description": t.get("merchant_name") or "", "amount": t["amount"],
                     "category": t["category"]} for t in rows]
            source = "synthetic" if self.user_id == DEMO_USER_ID else "saved"
            if not txns:
                return {"educational_explanation": "No recorded transactions yet."}
        elif validated.use_synthetic_demo:
            dataset = load_json_dataset("synthetic_transactions.json")
            if isinstance(dataset, dict):
                txns = dataset.get(validated.synthetic_persona) or next(iter(dataset.values()), [])
            else:
                txns = dataset
            source = "synthetic"
        else:
            raise ConsentRequiredError("Enable transaction analysis in your profile first.")
        result = _analyse_transactions_service(txns, round_up_unit=validated.round_up_unit)
        income = result["total_income"]
        net = income - result["total_expenses"]
        result["savings_ratio_pct"] = round(net / income * 100, 2) if income else "undefined"
        result["monthly_surplus"] = round(net / result["month_count"], 2)
        largest = max(result["spending_categories"], key=lambda c: c["total_amount"], default=None)
        highlight = (f"Largest spending category: {largest['category']} (INR {largest['total_amount']:,.2f}). "
                     if largest else "No recorded spending. ")
        return {
            "feature": "financial_insights",
            "status": "success",
            "is_simulation": source == "synthetic",
            "simulation": source == "synthetic",
            "data_source": source,
            "calculated_results": result,
            "educational_explanation": (
                highlight + f"Analysed {source} transactions (transfers, refunds, and duplicates excluded). "
                "Unusual spending flags are statistical indicators, not fraud determinations."
            ),
        }

    def generate_financial_insights(self, **kwargs: Any) -> dict[str, Any]:
        return execute_insights_tool(
            "generate_financial_insights", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def get_insights_summary(self, **kwargs: Any) -> dict[str, Any]:
        return execute_insights_tool(
            "get_insights_summary", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def generate_assessment(self, **kwargs: Any) -> dict[str, Any]:
        return self.start_financial_assessment(**kwargs)

    def start_financial_assessment(self, **kwargs: Any) -> dict[str, Any]:
        return execute_assessment_tool(
            "start_financial_assessment", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def evaluate_answer(self, **kwargs: Any) -> dict[str, Any]:
        return self.submit_assessment_answer(**kwargs)

    def submit_assessment_answer(self, **kwargs: Any) -> dict[str, Any]:
        return execute_assessment_tool(
            "submit_assessment_answer", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def get_assessment_results(self, **kwargs: Any) -> dict[str, Any]:
        return execute_assessment_tool(
            "get_assessment_results", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, gemini_client=self._tool_gemini,
            log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def detect_language(self, **kwargs: Any) -> dict[str, Any]:
        return execute_multilingual_tool(
            "detect_language", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def translate_financial_text(self, **kwargs: Any) -> dict[str, Any]:
        return execute_multilingual_tool(
            "translate_financial_text", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    def process_multilingual_message(self, **kwargs: Any) -> dict[str, Any]:
        return execute_multilingual_tool(
            "process_multilingual_message", user_id=self.user_id, conversation_id=self.conversation_id,
            arguments=kwargs, log_tool_call=bool(kwargs.pop("log_tool_call", False)),
        )

    # --- 7 Core Persistence Write Tools ---
    def save_investment_fear(self, **kwargs: Any) -> dict[str, Any]:
        kwargs["conversation_id"] = self.conversation_id
        return {"saved_fear": FearRepository().save(self.user_id, kwargs)}

    def save_simulation_result(self, **kwargs: Any) -> dict[str, Any]:
        kwargs["conversation_id"] = self.conversation_id
        return {"saved_simulation": SimulationRepository().save(self.user_id, kwargs)}

    def save_learning_progress(
        self,
        *,
        learning_path_id: str,
        lesson_id: str,
        status: str = "completed",
        completion_percentage: int = 100,
        assessment_score: float | None = None,
        knowledge_gaps: list[str] | None = None,
    ) -> dict[str, Any]:
        saved = LearningRepository().upsert_progress(
            user_id=self.user_id,
            learning_path_id=learning_path_id,
            lesson_id=lesson_id,
            status=status,
            completion_percentage=completion_percentage,
            assessment_score=assessment_score,
            knowledge_gaps=knowledge_gaps,
        )
        return {"saved_progress": saved}

    def save_assessment_answer(
        self,
        *,
        session_id: str,
        question_id: str,
        presented_question: dict[str, Any],
        user_answer: Any,
        is_correct: bool,
        ai_feedback: str = "",
    ) -> dict[str, Any]:
        return AssessmentRepository().save_answer_and_rescore(
            session_id=session_id,
            user_id=self.user_id,
            question_id=question_id,
            presented_question=presented_question,
            user_answer=user_answer,
            is_correct=is_correct,
            ai_feedback=ai_feedback,
        )

    def save_financial_goal(self, **kwargs: Any) -> dict[str, Any]:
        return {"saved_goal": GoalRepository().create(self.user_id, kwargs)}

    def save_financial_insight(self, **kwargs: Any) -> dict[str, Any]:
        kwargs["conversation_id"] = self.conversation_id
        return {"saved_insight": InsightRepository().save(self.user_id, kwargs)}

    def save_life_simulation_decision(self, **kwargs: Any) -> dict[str, Any]:
        kwargs["user_id"] = self.user_id
        return {"saved_decision": LifeSimulationRepository().apply_decision_atomic(**kwargs)}
