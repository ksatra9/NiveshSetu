"""Independent Personalised Financial Insights module exports."""

from app.services.financial_insights.service import (
    analyse_income_stability,
    analyse_savings_trends,
    analyse_spending_categories,
    analyse_transactions,
    calculate_financial_metrics,
    calculate_monthly_cashflow,
    calculate_savings_ratio,
    calculate_virtual_roundup_potential,
    detect_spending_anomalies,
    generate_financial_insights,
    get_insights_categories,
    get_insights_history,
    get_insights_summary,
)
from app.services.financial_insights.tools import execute_insights_tool, get_insights_tool_declarations

__all__ = [
    "analyse_transactions",
    "calculate_monthly_cashflow",
    "calculate_savings_ratio",
    "analyse_income_stability",
    "detect_spending_anomalies",
    "analyse_spending_categories",
    "calculate_virtual_roundup_potential",
    "calculate_financial_metrics",
    "analyse_savings_trends",
    "generate_financial_insights",
    "get_insights_summary",
    "get_insights_history",
    "get_insights_categories",
    "get_insights_tool_declarations",
    "execute_insights_tool",
]
