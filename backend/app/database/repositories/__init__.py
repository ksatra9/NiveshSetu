"""All 20 Supabase-backed repository classes for NiveshSetu AI."""

from app.database.repositories.adaptive_sip_repository import AdaptiveSIPRepository
from app.database.repositories.analytics_repository import AnalyticsRepository
from app.database.repositories.assessment_repository import AssessmentRepository
from app.database.repositories.conversation_repository import ConversationRepository
from app.database.repositories.education_repository import EducationRepository
from app.database.repositories.fear_repository import FearRepository
from app.database.repositories.financial_profile_repository import FinancialProfileRepository
from app.database.repositories.goal_repository import GoalRepository
from app.database.repositories.insight_repository import InsightRepository
from app.database.repositories.learning_repository import LearningRepository
from app.database.repositories.life_simulation_repository import LifeSimulationRepository
from app.database.repositories.message_repository import MessageRepository
from app.database.repositories.portfolio_repository import PortfolioRepository
from app.database.repositories.profile_repository import ProfileRepository
from app.database.repositories.readiness_repository import ReadinessRepository
from app.database.repositories.scam_repository import ScamRepository
from app.database.repositories.simulation_repository import SimulationRepository
from app.database.repositories.tool_call_repository import ToolCallRepository
from app.database.repositories.transaction_repository import TransactionRepository
from app.database.repositories.virtual_wallet_repository import VirtualWalletRepository

__all__ = [
    "AdaptiveSIPRepository",
    "AnalyticsRepository",
    "AssessmentRepository",
    "ConversationRepository",
    "EducationRepository",
    "FearRepository",
    "FinancialProfileRepository",
    "GoalRepository",
    "InsightRepository",
    "LearningRepository",
    "LifeSimulationRepository",
    "MessageRepository",
    "PortfolioRepository",
    "ProfileRepository",
    "ReadinessRepository",
    "ScamRepository",
    "SimulationRepository",
    "ToolCallRepository",
    "TransactionRepository",
    "VirtualWalletRepository",
]
