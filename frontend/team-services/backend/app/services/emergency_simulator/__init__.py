"""Independent Financial Emergency Simulator module exports."""

from app.services.emergency_simulator.service import (
    compare_emergency_scenarios,
    get_emergency_history,
    list_emergency_scenarios,
    run_emergency_simulation,
    simulate_business_income_reduction,
    simulate_combined_crisis,
    simulate_inflation,
    simulate_job_loss,
    simulate_medical_emergency,
    simulate_salary_reduction,
    simulate_unexpected_expense,
)
from app.services.emergency_simulator.tools import execute_emergency_tool, get_emergency_tool_declarations

__all__ = [
    "list_emergency_scenarios",
    "simulate_job_loss",
    "simulate_medical_emergency",
    "simulate_salary_reduction",
    "simulate_inflation",
    "simulate_unexpected_expense",
    "simulate_business_income_reduction",
    "simulate_combined_crisis",
    "run_emergency_simulation",
    "compare_emergency_scenarios",
    "get_emergency_history",
    "get_emergency_tool_declarations",
    "execute_emergency_tool",
]
