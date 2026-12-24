"""Pydantic schemas for Supabase Authentication, Profiles, and Financial Profiles."""

from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field

LanguageCode = Literal["en", "hi", "mr", "hinglish", "gu", "ta", "bn", "te", "kn", "ml", "pa", "od"]
ExperienceLevel = Literal["beginner", "intermediate", "advanced"]
IncomeType = Literal["salaried", "irregular", "merchant", "freelancer", "other"]
RiskTolerance = Literal["conservative", "moderate", "growth"]
ThemePreference = Literal["light", "dark"]


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=120)
    preferred_language: LanguageCode = "en"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=16, max_length=4096)


class ResetPasswordRequest(BaseModel):
    email: EmailStr


class ResendConfirmationRequest(BaseModel):
    email: EmailStr


class UpdatePasswordRequest(BaseModel):
    password: str = Field(..., min_length=8, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=120)
    age: Optional[int] = Field(default=None, ge=13, le=120)
    occupation: Optional[str] = Field(default=None, max_length=120)
    preferred_language: Optional[LanguageCode] = None
    theme_preference: Optional[ThemePreference] = None
    investment_experience: Optional[ExperienceLevel] = None
    investment_preference: Optional[list[str]] = None
    onboarding_completed: Optional[bool] = None


class ConsentUpdateRequest(BaseModel):
    financial_data_consent: bool


class FinancialProfileUpsertRequest(BaseModel):
    monthly_income: float = Field(..., ge=0)
    monthly_essential_expenses: float = Field(..., ge=0)
    monthly_discretionary_expenses: float = Field(default=0, ge=0)
    monthly_emi: float = Field(default=0, ge=0)
    total_debt: float = Field(default=0, ge=0)
    emergency_fund: float = Field(default=0, ge=0)
    cash_savings: float = Field(default=0, ge=0, description="Excludes emergency_fund to prevent double counting.")
    fd_value: float = Field(default=0, ge=0)
    gold_value: float = Field(default=0, ge=0)
    mutual_fund_value: float = Field(default=0, ge=0)
    monthly_sip: float = Field(default=0, ge=0)
    income_type: IncomeType = "salaried"
    risk_tolerance: RiskTolerance = "conservative"
    data_source: Literal["manual_entry", "consented_statement", "synthetic"] = "manual_entry"
