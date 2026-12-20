"""Independent Personalised Financial Education module exports."""

from app.services.financial_education.gemini_tools import (
    TOOL_SPECS,
    execute_education_tool,
    get_education_gemini_tool,
    get_education_tool_declarations,
    get_education_tool_schemas,
)
from app.services.financial_education.service import (
    explain_financial_concept,
    generate_knowledge_check,
    generate_personalised_example,
    get_financial_lesson,
    get_financial_topics,
    get_related_simulation,
    list_education_topics,
    personalise_financial_lesson,
    personalise_lesson,
)

__all__ = [
    "TOOL_SPECS",
    "get_financial_topics",
    "list_education_topics",
    "get_financial_lesson",
    "personalise_financial_lesson",
    "personalise_lesson",
    "explain_financial_concept",
    "generate_personalised_example",
    "get_related_simulation",
    "generate_knowledge_check",
    "get_education_tool_schemas",
    "get_education_tool_declarations",
    "get_education_gemini_tool",
    "execute_education_tool",
]
