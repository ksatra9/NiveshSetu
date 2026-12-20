"""Independent Parallel Financial Lives Simulator module exports."""

from app.services.parallel_lives.service import (
    calculate_real_value,
    compare_parallel_lives,
    get_parallel_history,
    simulate_cash_savings,
    simulate_fd_growth,
    simulate_gold_growth,
    simulate_mutual_fund_growth,
    simulate_return_scenarios,
)
from app.services.parallel_lives.tools import execute_parallel_tool, get_parallel_tool_declarations

__all__ = [
    "simulate_cash_savings",
    "simulate_fd_growth",
    "simulate_gold_growth",
    "simulate_mutual_fund_growth",
    "calculate_real_value",
    "compare_parallel_lives",
    "simulate_return_scenarios",
    "get_parallel_history",
    "get_parallel_tool_declarations",
    "execute_parallel_tool",
]
