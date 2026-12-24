"""Authenticated adapters for the existing workspace."""
from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, UploadFile, Form
from pydantic import BaseModel, Field
from app.database.auth import AuthenticatedUser, get_current_user
from app.database.repositories import (FinancialProfileRepository, ProfileRepository,
    GoalRepository, SimulationRepository, TransactionRepository, LearningRepository)
from app.services.dashboards.service import (compute_financial_readiness,
    get_shadow_wallet_overview, get_adaptive_sip_overview)
from app.schemas.auth import FinancialProfileUpsertRequest
from app.ai.sarvam_client import get_sarvam_client

router = APIRouter(prefix="/api/workspace", tags=["Workspace"])
User = Depends(get_current_user)


@router.get("")
def workspace(user: AuthenticatedUser = User):
    from app.services.financial_insights.service import detect_spending_anomalies
    uid = user.user_id
    fp = FinancialProfileRepository().get_by_user(uid)
    txs = TransactionRepository().list_for_user(uid, limit=500)
    rows = [{"date":str(t["transaction_at"])[:10], "amount":t["amount"], "type":t["transaction_type"],
             "category":t["category"], "description":t.get("merchant_name") or ""} for t in txs]
    return {
        "reading": reading_progress(uid),
        "profile": ProfileRepository().get_by_id(uid),
        "financial": fp,
        "readiness": compute_financial_readiness(uid) if fp and fp["monthly_income"] > 0 else None,
        "wallet": get_shadow_wallet_overview(uid),
        "sip": get_adaptive_sip_overview(uid),
        "transactions": txs,
        "anomalies": detect_spending_anomalies(rows),
        "goals": GoalRepository().list_for_user(uid, status="active"),
        "simulations": SimulationRepository().list_for_user(uid, limit=10),
    }


class Details(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    goal: str = Field(min_length=1, max_length=100)
    target: float = Field(gt=0, le=1e11)
    months: int = Field(ge=1, le=600)
    financial: FinancialProfileUpsertRequest
    transaction_consent: bool | None = None


@router.put("")
def update(details: Details, user: AuthenticatedUser = User):
    uid = user.user_id
    if not details.name.strip() or not details.goal.strip() or details.financial.monthly_income <= 0:
        raise HTTPException(422, "Enter name, goal and positive monthly income.")
    repo = GoalRepository()
    goals = repo.list_for_user(uid, status="active")
    today = date.today()
    year, month = divmod(today.month - 1 + details.months, 12)
    goal = dict(goal_name=details.goal, target_amount=details.target,
                target_date=date(today.year+year, month+1, 1).isoformat())
    ProfileRepository().upsert_profile(uid, {
        "full_name": details.name,
        "onboarding_completed": True,
    })
    if details.transaction_consent is not None:
        ProfileRepository().update_consent(uid, details.transaction_consent)
    FinancialProfileRepository().upsert_for_user(uid, details.financial.model_dump())
    if goals:
        repo.update_owned(goals[0]["id"], uid, goal)
    else:
        repo.create(uid, dict(**goal, goal_type="custom", status="active"))
    return {"saved": True}


Language = Literal["en", "hi", "mr", "hinglish", "gu", "ta", "bn", "te", "kn", "ml", "pa", "od"]
codes = {lang: lang + "-IN" for lang in ("en", "hi", "mr", "gu", "ta", "bn", "te", "kn", "ml", "pa", "od")}
codes["hinglish"] = "hi-IN"


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    language: Language


@router.post("/listen")
def listen(file: UploadFile, language: Language = Form(...), user: AuthenticatedUser = User):
    mime = (file.content_type or "").split(";")[0]
    if mime not in ("audio/wav", "audio/webm", "audio/mp4", "audio/ogg"):
        raise HTTPException(415, "Unsupported recording format.")
    audio = file.file.read(5000001)
    if not 0 < len(audio) <= 5000000:
        raise HTTPException(413, "Use a recording under 5 MB.")
    client = get_sarvam_client()
    if not client.is_live:
        raise HTTPException(503, "Speech is disabled. Type a question instead.")
    try:
        result = client.speech_to_text(audio, "speech."+mime.split("/")[1], mime,
                                       language_code="auto" if language=="hinglish" else codes[language])
        if result.get("mode") != "live" or not result.get("transcript", "").strip():
            raise ValueError("Transcription unavailable")
        return {"text": result["transcript"]}
    except Exception:
        raise HTTPException(502, "Transcription failed. Type your question instead.") from None


@router.post("/speak")
def speak(body: Speech, user: AuthenticatedUser = User):
    client = get_sarvam_client()
    if not client.is_live:
        raise HTTPException(503, "Speech is disabled. Use text or enable LIVE_AI.")
    try:
        result = client.text_to_speech(body.text, target_language_code=codes[body.language])
        if result.get("mode") != "live":
            raise ValueError("Speech unavailable")
        return {"audio": result["audios"][0]}
    except Exception:
        raise HTTPException(502, "Speech unavailable. The text is still available.") from None


class Scenario(BaseModel):
    loss: float = Field(ge=0, le=100)
    drop: float = Field(ge=0, le=100)
    cost: float = Field(ge=0, le=1e10)
    amount: float = Field(ge=0, le=1e10)
    duration: int = Field(ge=1, le=24)


@router.post("/scenario")
def save_scenario(body: Scenario, user: AuthenticatedUser = User):
    from decimal import Decimal
    fp = FinancialProfileRepository().get_by_user(user.user_id)
    if not fp:
        raise HTTPException(422, "Save a profile before simulating.")
    income = Decimal(str(fp["monthly_income"])) * (1 - Decimal(str(body.loss))/100)
    expenses = sum(Decimal(str(fp[k])) for k in ("monthly_essential_expenses", "monthly_discretionary_expenses", "monthly_emi"))
    cash = Decimal(str(fp["emergency_fund"])) - Decimal(str(body.cost))
    rows = []
    for month in range(1, body.duration + 1):
        cash += income - expenses
        rows.append({"month": month, "cash": round(float(max(0, cash)), 2), "gap": round(float(max(0, -cash)), 2)})
    return SimulationRepository().save(user.user_id, {
        "title": f"{body.duration} months · {body.loss:g}% income reduction · {body.drop:g}% market fall",
        "simulation_type": "financial_emergency", "financial_profile_snapshot": fp,
        "input_parameters": body.model_dump(), "simulation_results": {
            "months": rows, "virtual_value": round(body.amount*(1-body.drop/100), 2)},
    })


LESSONS = ("LES_SAVINGS", "LES_INFLATION", "LES_COMPOUNDING", "LES_FD", "LES_GOLD",
           "LES_MUTUAL_FUNDS", "LES_SIP", "LES_RISK_RETURN", "LES_EMERGENCY_FUND", "LES_FRAUD_PREVENTION")
PATH_NAME = "Learn Investing · reading progress"


class Reading(BaseModel):
    done: list[int] = Field(max_length=len(LESSONS))
    current: int = Field(ge=0, lt=len(LESSONS))


def reading_progress(uid, update=None):
    repo = LearningRepository()
    path = next((r for r in repo.list_paths(uid, limit=100) if r["path_title"] == PATH_NAME), None)
    if not path:
        if update is None:
            return {"current": 0, "done": []}
        path = repo.create_path(uid, {"path_title": PATH_NAME, "ordered_lesson_ids": LESSONS})
    ids = path["ordered_lesson_ids"]
    done = [ids.index(r["lesson_id"]) for r in repo.list_progress(uid)
            if r["learning_path_id"] == path["id"] and r["status"] == "completed" and r["lesson_id"] in ids]
    if update is None:
        return {"current": ids.index(path["current_lesson_id"]) if path["current_lesson_id"] in ids else 0, "done": done}
    for index in set(update.done).symmetric_difference(done):
        completed = index in update.done
        repo.upsert_progress(user_id=uid, learning_path_id=path["id"], lesson_id=ids[index],
            status="completed" if completed else "not_started", completion_percentage=100 if completed else 0)
    repo.update_path(path["id"], uid, {"current_lesson_id":ids[update.current]})
    return update


@router.put("/reading")
def save_reading(body: Reading, user: AuthenticatedUser = User):
    if any(not 0 <= i < len(LESSONS) for i in body.done):
        raise HTTPException(422, "Invalid lesson.")
    return reading_progress(user.user_id, body)
