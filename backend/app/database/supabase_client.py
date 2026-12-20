"""Supabase PostgreSQL gateway and faithful RLS-enforcing in-memory store.

When SUPABASE_URL and a key are configured, SupabaseGateway delegates calls to
the official supabase-py SDK (via threadpool offloading in async routes).
When SUPABASE_URL is unset or during automated unit tests, InMemorySupabaseStore
provides identical table schemas, constraints, RLS ownership isolation,
server-only write guards, idempotency, and atomic wallet ledger semantics.
"""

from __future__ import annotations

import copy
import logging
import re
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from app.config import get_settings
from app.core.data_loader import load_json_dataset
from app.core.exceptions import InvalidInputError, NiveshSetuError, ResourceNotFoundError

logger = logging.getLogger(__name__)

DEMO_USER_ID = "00000000-0000-4000-8000-000000000001"
_SCRIPT_RE = re.compile(r"<\s*script|javascript\s*:", re.IGNORECASE)


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_uuid() -> str:
    return str(uuid.uuid4())


class ForbiddenAccessError(NiveshSetuError):
    status_code = 403
    error_code = "FORBIDDEN_RLS"


class UnauthorizedError(NiveshSetuError):
    status_code = 401
    error_code = "UNAUTHORIZED"


class ConflictError(NiveshSetuError):
    status_code = 409
    error_code = "CONFLICT"


# Tables that authenticated frontend clients CANNOT directly write to
CLIENT_READ_ONLY_TABLES = frozenset({
    "chat_messages",
    "agent_tool_calls",
    "investment_fears",
    "learning_paths",
    "learning_progress",
    "simulations",
    "life_simulation_sessions",
    "life_simulation_decisions",
    "scam_attempts",
    "assessment_sessions",
    "assessment_answers",
    "financial_readiness_history",
    "virtual_wallets",
    "virtual_investments",
    "virtual_wallet_ledger",
    "adaptive_sip_history",
    "financial_analytics_snapshots",
    "financial_lessons",
    "scam_scenarios",
    "assessment_questions",
})

# Tables whose raw rows contain answer keys and are strictly backend-only
BACKEND_ONLY_TABLES = frozenset({"scam_scenarios", "assessment_questions"})

# Tables whose rows belong directly to a user_id (or id for profiles)
USER_SCOPED_TABLES = frozenset({
    "financial_profiles",
    "investment_fears",
    "learning_paths",
    "learning_progress",
    "simulations",
    "life_simulation_sessions",
    "scam_attempts",
    "financial_goals",
    "financial_insights",
    "assessment_sessions",
    "conversations",
    "transactions",
    "financial_readiness_history",
    "virtual_wallets",
    "virtual_investments",
    "virtual_wallet_ledger",
    "adaptive_sip_plans",
    "adaptive_sip_history",
    "financial_analytics_snapshots",
})

# Child tables validated via parent ownership
PARENT_OWNED_TABLES = {
    "chat_messages": ("conversation_id", "conversations"),
    "agent_tool_calls": ("conversation_id", "conversations"),
    "life_simulation_decisions": ("session_id", "life_simulation_sessions"),
    "assessment_answers": ("session_id", "assessment_sessions"),
}


class InMemorySupabaseStore:
    """Thread-safe, RLS-enforcing in-memory mirror of all 27 Supabase tables."""

    ALL_TABLES = (
        "profiles", "financial_profiles", "investment_fears", "financial_lessons",
        "learning_paths", "learning_progress", "simulations",
        "life_simulation_sessions", "life_simulation_decisions",
        "scam_scenarios", "scam_attempts", "financial_goals", "financial_insights",
        "assessment_questions", "assessment_sessions", "assessment_answers",
        "conversations", "chat_messages", "agent_tool_calls", "transactions",
        "financial_readiness_history", "virtual_wallets", "virtual_investments",
        "virtual_wallet_ledger", "adaptive_sip_plans", "adaptive_sip_history",
        "financial_analytics_snapshots",
    )

    def __init__(self, seed_demo: bool = True) -> None:
        self._lock = threading.RLock()
        self.tables: dict[str, list[dict[str, Any]]] = {t: [] for t in self.ALL_TABLES}
        self.storage_buckets: dict[str, dict[str, dict[str, Any]]] = {
            "voice-recordings": {},
            "generated-audio": {},
            "financial-reports": {},
        }
        self.auth_users: dict[str, dict[str, Any]] = {}
        self._seed_catalogs()
        if seed_demo:
            self._seed_demo_user()

    def _seed_catalogs(self) -> None:
        ns = uuid.UUID("11111111-2222-3333-4444-555555555555")
        lesson_map: dict[str, str] = {}
        for l in load_json_dataset("financial_lessons.json"):
            lid = str(uuid.uuid5(ns, f"lesson:{l['lesson_id']}"))
            lesson_map[l["lesson_id"]] = lid
            self.tables["financial_lessons"].append({
                "id": lid,
                "lesson_code": l["lesson_id"],
                "title": l["title"],
                "category": l.get("topic", "general"),
                "difficulty": l["difficulty"],
                "description": l["learning_objective"],
                "content": {
                    "reviewed_explanation": l["reviewed_explanation"],
                    "interactive_activity": l["interactive_activity"],
                    "knowledge_assessment": l["knowledge_assessment"],
                    "completion_criteria": l["completion_criteria"],
                },
                "learning_objectives": [l["learning_objective"]],
                "real_life_example": l["real_life_example"],
                "related_simulation": l["related_simulation"],
                "estimated_minutes": 6,
                "is_reviewed": False,
                "content_version": 1,
                "created_at": utcnow_iso(),
                "updated_at": utcnow_iso(),
            })

        for q in load_json_dataset("assessment_questions.json"):
            qid = str(uuid.uuid5(ns, f"question:{q['question_id']}"))
            self.tables["assessment_questions"].append({
                "id": qid,
                "lesson_id": lesson_map.get(q.get("lesson_id", "")),
                "topic": q["topic"],
                "difficulty": q["difficulty"],
                "question_type": q["type"],
                "question": q["question"],
                "options": q["options"],
                "correct_answer": {"answer": q["correct_answer"], "tolerance": q.get("numeric_tolerance", 0)},
                "explanation": q["explanation"],
                "is_reviewed": False,
                "created_at": utcnow_iso(),
            })

        for s in load_json_dataset("scam_scenarios.json"):
            sid = str(uuid.uuid5(ns, f"scam:{s['id']}"))
            correct_opt = next((o["id"] for o in s["safe_options"] if o["is_safe"]), s["safe_options"][0]["id"])
            self.tables["scam_scenarios"].append({
                "id": sid,
                "scam_type": s["category"],
                "title": s["title"],
                "scenario_description": s["sample_message"],
                "warning_signs": list(s["warning_signs"]),
                "options": copy.deepcopy(s["safe_options"]),
                "correct_option": correct_opt,
                "explanation": s["explanation"],
                "difficulty": "beginner" if s["risk_level"] == "high" else "intermediate",
                "is_reviewed": False,
                "created_at": utcnow_iso(),
            })

    def _seed_demo_user(self) -> None:
        now = utcnow_iso()
        self.auth_users["demo@niveshsetu.local"] = {
            "id": DEMO_USER_ID,
            "email": "demo@niveshsetu.local",
            "full_name": "Aarav Demo",
        }
        self.tables["profiles"].append({
            "id": DEMO_USER_ID,
            "full_name": "Aarav Demo",
            "age": 26,
            "occupation": "Salaried employee",
            "preferred_language": "hinglish",
            "investment_experience": "beginner",
            "investment_preference": ["FD", "Gold"],
            "onboarding_completed": True,
            "financial_data_consent": True,
            "consent_updated_at": now,
            "is_demo_user": True,
            "created_at": now,
            "updated_at": now,
        })
        self.tables["financial_profiles"].append({
            "id": new_uuid(),
            "user_id": DEMO_USER_ID,
            "monthly_income": 35000.00,
            "monthly_essential_expenses": 18000.00,
            "monthly_discretionary_expenses": 4000.00,
            "monthly_emi": 5000.00,
            "total_debt": 45000.00,
            "emergency_fund": 50000.00,
            "cash_savings": 12000.00,
            "fd_value": 30000.00,
            "gold_value": 20000.00,
            "mutual_fund_value": 0.00,
            "monthly_sip": 2000.00,
            "income_type": "salaried",
            "risk_tolerance": "conservative",
            "data_source": "synthetic",
            "created_at": now,
            "updated_at": now,
        })
        wallet_id = str(uuid.uuid5(uuid.UUID("11111111-2222-3333-4444-555555555555"), "demo-wallet-1"))
        self.tables["virtual_wallets"].append({
            "id": wallet_id,
            "user_id": DEMO_USER_ID,
            "virtual_cash_balance": 2176.00,
            "total_virtual_contributions": 2376.00,
            "currency": "INR",
            "is_virtual": True,
            "created_at": now,
            "updated_at": now,
        })
        inv_id = str(uuid.uuid5(uuid.UUID("11111111-2222-3333-4444-555555555555"), "demo-virtual-inv-1"))
        self.tables["virtual_investments"].append({
            "id": inv_id,
            "user_id": DEMO_USER_ID,
            "wallet_id": wallet_id,
            "asset_type": "index_basket",
            "asset_name": "Virtual Broad Index Basket (Synthetic)",
            "invested_amount": 200.00,
            "virtual_units": 2.0,
            "purchase_price": 100.0,
            "current_price": 103.5,
            "current_value": 207.00,
            "price_as_of": now,
            "price_source": "synthetic_demo",
            "is_virtual": True,
            "created_at": now,
            "updated_at": now,
        })
        self.tables["virtual_wallet_ledger"].extend([
            {
                "id": new_uuid(), "wallet_id": wallet_id, "user_id": DEMO_USER_ID,
                "transaction_id": None, "investment_id": None, "entry_type": "virtual_deposit",
                "amount": 2000.00, "balance_after": 2000.00, "idempotency_key": "seed_deposit_1",
                "metadata": {"note": "Synthetic demo starter deposit"}, "created_at": now,
            },
            {
                "id": new_uuid(), "wallet_id": wallet_id, "user_id": DEMO_USER_ID,
                "transaction_id": None, "investment_id": None, "entry_type": "roundup_credit",
                "amount": 376.00, "balance_after": 2376.00, "idempotency_key": "seed_roundups_batch_1",
                "metadata": {"synthetic_tx_count": 97}, "created_at": now,
            },
            {
                "id": new_uuid(), "wallet_id": wallet_id, "user_id": DEMO_USER_ID,
                "transaction_id": None, "investment_id": inv_id, "entry_type": "virtual_investment",
                "amount": -200.00, "balance_after": 2176.00, "idempotency_key": "seed_virtual_inv_1",
                "metadata": {"asset": "index_basket"}, "created_at": now,
            },
        ])
        self.tables["financial_goals"].append({
            "id": new_uuid(), "user_id": DEMO_USER_ID, "goal_name": "Education",
            "target_amount": 200000, "target_date": f"{datetime.now().year + 3}-12-01",
            "current_savings": 0, "goal_type": "education", "status": "active",
        })
        # Seed sample synthetic transactions from JSON
        for idx, tx in enumerate(load_json_dataset("synthetic_transactions.json")["salaried_starter"]):
            self.tables["transactions"].append({
                "id": new_uuid(),
                "user_id": DEMO_USER_ID,
                "external_event_id": f"SEED_TX_{idx+1:03d}",
                "amount": float(tx["amount"]),
                "transaction_type": tx["type"],
                "category": tx["category"],
                "merchant_name": tx["description"],
                "payment_method": tx.get("channel", "upi"),
                "transaction_status": "completed",
                "source": "synthetic",
                "virtual_roundup_amount": 0.0,
                "is_verified": False,
                "is_synthetic": True,
                "transaction_at": f"{tx['date']}T10:00:00+00:00",
                "created_at": now,
            })

    # --- Internal RLS & constraint helpers ---

    def _owns_parent(self, table: str, row: dict[str, Any], user_id: str) -> bool:
        fk_col, parent_table = PARENT_OWNED_TABLES[table]
        parent_id = row.get(fk_col)
        return any(
            p.get("id") == parent_id and p.get("user_id") == user_id
            for p in self.tables[parent_table]
        )

    def _check_read_rls(self, table: str, row: dict[str, Any], *, actor_id: str | None, is_service_role: bool) -> bool:
        if is_service_role:
            return True
        if actor_id is None:
            return False
        if table in BACKEND_ONLY_TABLES:
            return False
        if table == "financial_lessons":
            return bool(row.get("is_reviewed") is True)
        if table == "profiles":
            return row.get("id") == actor_id
        if table in USER_SCOPED_TABLES:
            return row.get("user_id") == actor_id
        if table in PARENT_OWNED_TABLES:
            return self._owns_parent(table, row, actor_id)
        return False

    def _validate_constraints(self, table: str, row: dict[str, Any], *, is_service_role: bool, actor_id: str | None) -> None:
        if not is_service_role:
            if actor_id is None:
                raise UnauthorizedError("Authentication required.")
            if table in CLIENT_READ_ONLY_TABLES:
                raise ForbiddenAccessError(f"Direct client writes to '{table}' are forbidden.")

        if table == "transactions":
            if row.get("source") == "paytm_notification" and row.get("is_verified") is True:
                raise InvalidInputError("Notification-reported transactions cannot be marked as bank-verified.")
            ext_id = row.get("external_event_id")
            if ext_id is not None:
                for ex in self.tables["transactions"]:
                    if (
                        ex.get("id") != row.get("id")
                        and ex.get("user_id") == row.get("user_id")
                        and ex.get("source") == row.get("source")
                        and ex.get("external_event_id") == ext_id
                    ):
                        raise ConflictError("Duplicate transaction detected for (user_id, source, external_event_id).")

        if table == "chat_messages":
            comp_str = str(row.get("components", []))
            if _SCRIPT_RE.search(comp_str):
                raise InvalidInputError("Executable HTML/JavaScript is forbidden in chat_messages.components.")

        if table == "simulations":
            if row.get("is_hypothetical") is False:
                raise InvalidInputError("All simulations must be marked is_hypothetical=True.")

        if table in ("virtual_wallets", "virtual_investments", "adaptive_sip_plans"):
            if row.get("is_virtual") is False:
                raise InvalidInputError(f"Table '{table}' only allows is_virtual=True.")

        # Cross-table ownership verification for conversation_id
        if row.get("conversation_id") is not None and "user_id" in row:
            conv = next((c for c in self.tables["conversations"] if c["id"] == row["conversation_id"]), None)
            if conv is None or conv["user_id"] != row["user_id"]:
                raise ForbiddenAccessError("Cross-table ownership violation: conversation belongs to another user.")

        # Cross-table ownership for wallet_id / plan_id / learning_path_id
        if table in ("virtual_investments", "virtual_wallet_ledger") and row.get("wallet_id"):
            w = next((x for x in self.tables["virtual_wallets"] if x["id"] == row["wallet_id"]), None)
            if w is None or w["user_id"] != row.get("user_id"):
                raise ForbiddenAccessError("Cross-table ownership violation: wallet belongs to another user.")

        if table == "adaptive_sip_history" and row.get("plan_id"):
            p = next((x for x in self.tables["adaptive_sip_plans"] if x["id"] == row["plan_id"]), None)
            if p is None or p["user_id"] != row.get("user_id"):
                raise ForbiddenAccessError("Cross-table ownership violation: adaptive SIP plan belongs to another user.")

        if table == "learning_progress" and row.get("learning_path_id"):
            lp = next((x for x in self.tables["learning_paths"] if x["id"] == row["learning_path_id"]), None)
            if lp is None or lp["user_id"] != row.get("user_id"):
                raise ForbiddenAccessError("Cross-table ownership violation: learning path belongs to another user.")

    # --- CRUD Operations ---

    def select(
        self,
        table: str,
        *,
        filters: dict[str, Any] | None = None,
        order_by: str | None = None,
        desc: bool = False,
        limit: int | None = None,
        offset: int = 0,
        actor_id: str | None = None,
        is_service_role: bool = False,
    ) -> list[dict[str, Any]]:
        with self._lock:
            if not is_service_role and table in BACKEND_ONLY_TABLES:
                raise ForbiddenAccessError(f"Direct access to answer-key table '{table}' is forbidden.")
            rows = [
                copy.deepcopy(r)
                for r in self.tables[table]
                if self._check_read_rls(table, r, actor_id=actor_id, is_service_role=is_service_role)
            ]
            if filters:
                for k, v in filters.items():
                    rows = [r for r in rows if r.get(k) == v]
            if order_by:
                rows.sort(key=lambda r: (r.get(order_by) is None, r.get(order_by)), reverse=desc)
            if offset:
                rows = rows[offset:]
            if limit is not None:
                rows = rows[:limit]
            return rows

    def select_public_view(self, view_name: str, *, actor_id: str | None = None) -> list[dict[str, Any]]:
        if actor_id is None:
            raise UnauthorizedError("Authentication required.")
        with self._lock:
            if view_name == "scam_scenarios_public":
                return [
                    {k: copy.deepcopy(v) for k, v in r.items() if k not in ("correct_option", "explanation")}
                    for r in self.tables["scam_scenarios"]
                ]
            if view_name == "assessment_questions_public":
                return [
                    {k: copy.deepcopy(v) for k, v in r.items() if k not in ("correct_answer", "explanation")}
                    for r in self.tables["assessment_questions"]
                ]
            raise ResourceNotFoundError(f"Unknown view '{view_name}'.")

    def insert(
        self,
        table: str,
        data: dict[str, Any],
        *,
        actor_id: str | None = None,
        is_service_role: bool = False,
    ) -> dict[str, Any]:
        with self._lock:
            row = copy.deepcopy(data)
            now = utcnow_iso()
            row.setdefault("id", new_uuid())
            row.setdefault("created_at", now)
            if table in (
                "profiles", "financial_profiles", "conversations", "chat_messages",
                "financial_lessons", "learning_paths", "learning_progress",
                "simulations", "financial_goals", "virtual_wallets",
                "virtual_investments", "adaptive_sip_plans",
            ):
                row.setdefault("updated_at", now)

            if not is_service_role and table in USER_SCOPED_TABLES:
                if actor_id is None:
                    raise UnauthorizedError("Authentication required.")
                if row.get("user_id") != actor_id:
                    raise ForbiddenAccessError("Cannot insert record for another user.")

            self._validate_constraints(table, row, is_service_role=is_service_role, actor_id=actor_id)
            if table == "virtual_wallets":
                if any(w["user_id"] == row.get("user_id") for w in self.tables["virtual_wallets"]):
                    raise ConflictError("Virtual wallet already exists for user.")
            if table == "financial_profiles":
                if any(fp["user_id"] == row.get("user_id") for fp in self.tables["financial_profiles"]):
                    raise ConflictError("Financial profile already exists for user.")

            self.tables[table].append(row)
            return copy.deepcopy(row)

    def update(
        self,
        table: str,
        filters: dict[str, Any],
        patch: dict[str, Any],
        *,
        actor_id: str | None = None,
        is_service_role: bool = False,
    ) -> list[dict[str, Any]]:
        with self._lock:
            if table == "virtual_wallet_ledger":
                raise ForbiddenAccessError("virtual_wallet_ledger is append-only; UPDATE is forbidden.")
            if not is_service_role:
                if actor_id is None:
                    raise UnauthorizedError("Authentication required.")
                if table in CLIENT_READ_ONLY_TABLES:
                    raise ForbiddenAccessError(f"Direct client updates to '{table}' are forbidden.")

            updated: list[dict[str, Any]] = []
            for r in self.tables[table]:
                if not all(r.get(k) == v for k, v in filters.items()):
                    continue
                if not self._check_read_rls(table, r, actor_id=actor_id, is_service_role=is_service_role):
                    continue
                if table == "profiles" and not is_service_role:
                    if "is_demo_user" in patch and patch["is_demo_user"] != r.get("is_demo_user"):
                        raise ForbiddenAccessError("Cannot modify server-controlled field is_demo_user.")
                candidate = {**r, **copy.deepcopy(patch), "updated_at": utcnow_iso()}
                self._validate_constraints(table, candidate, is_service_role=is_service_role, actor_id=actor_id)
                r.update(candidate)
                updated.append(copy.deepcopy(r))
            return updated

    def delete(
        self,
        table: str,
        filters: dict[str, Any],
        *,
        actor_id: str | None = None,
        is_service_role: bool = False,
    ) -> int:
        with self._lock:
            if table == "virtual_wallet_ledger":
                raise ForbiddenAccessError("virtual_wallet_ledger is append-only; DELETE is forbidden.")
            if not is_service_role:
                if actor_id is None:
                    raise UnauthorizedError("Authentication required.")
                if table in CLIENT_READ_ONLY_TABLES:
                    raise ForbiddenAccessError(f"Direct client deletes on '{table}' are forbidden.")

            keep: list[dict[str, Any]] = []
            removed = 0
            for r in self.tables[table]:
                matches = all(r.get(k) == v for k, v in filters.items())
                allowed = self._check_read_rls(table, r, actor_id=actor_id, is_service_role=is_service_role)
                if matches and allowed:
                    removed += 1
                    # Cascade deletes for key parent tables
                    if table == "conversations":
                        cid = r["id"]
                        self.tables["chat_messages"] = [m for m in self.tables["chat_messages"] if m["conversation_id"] != cid]
                        self.tables["agent_tool_calls"] = [t for t in self.tables["agent_tool_calls"] if t["conversation_id"] != cid]
                else:
                    keep.append(r)
            self.tables[table] = keep
            return removed

    # --- Atomic RPC Equivalents ---

    def append_chat_message_atomic(
        self,
        *,
        conversation_id: str,
        role: str,
        content: str,
        message_type: str = "text",
        language: str = "en",
        client_message_id: str | None = None,
        original_text: str | None = None,
        translated_text: str | None = None,
        audio_storage_path: str | None = None,
        components: list[dict[str, Any]] | None = None,
        suggested_questions: list[str] | None = None,
        warnings: list[str] | None = None,
        feature_type: str | None = None,
        model_name: str | None = None,
        metadata: dict[str, Any] | None = None,
        status: str = "completed",
    ) -> dict[str, Any]:
        with self._lock:
            conv = next((c for c in self.tables["conversations"] if c["id"] == conversation_id), None)
            if conv is None:
                raise ResourceNotFoundError(f"Conversation '{conversation_id}' not found.")

            if client_message_id:
                existing = next(
                    (
                        m for m in self.tables["chat_messages"]
                        if m["conversation_id"] == conversation_id and m.get("client_message_id") == client_message_id
                    ),
                    None,
                )
                if existing is not None:
                    return copy.deepcopy(existing)

            conv_msgs = [m for m in self.tables["chat_messages"] if m["conversation_id"] == conversation_id]
            next_seq = max((m["sequence_number"] for m in conv_msgs), default=0) + 1
            now = utcnow_iso()
            row = {
                "id": new_uuid(),
                "conversation_id": conversation_id,
                "sequence_number": next_seq,
                "client_message_id": client_message_id,
                "role": role,
                "content": content,
                "message_type": message_type,
                "language": language,
                "original_text": original_text,
                "translated_text": translated_text,
                "audio_storage_path": audio_storage_path,
                "components": copy.deepcopy(components or []),
                "suggested_questions": list(suggested_questions or []),
                "warnings": list(warnings or []),
                "feature_type": feature_type,
                "model_name": model_name,
                "metadata": copy.deepcopy(metadata or {}),
                "status": status,
                "created_at": now,
                "updated_at": now,
            }
            self._validate_constraints("chat_messages", row, is_service_role=True, actor_id=None)
            self.tables["chat_messages"].append(row)
            conv["updated_at"] = now
            return copy.deepcopy(row)

    def record_virtual_wallet_entry(
        self,
        *,
        wallet_id: str,
        user_id: str,
        entry_type: str,
        amount: float | Decimal,
        idempotency_key: str,
        transaction_id: str | None = None,
        investment_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            wallet = next(
                (w for w in self.tables["virtual_wallets"] if w["id"] == wallet_id and w["user_id"] == user_id),
                None,
            )
            if wallet is None:
                raise ForbiddenAccessError("Virtual wallet not found or unauthorized.")

            existing = next(
                (
                    e for e in self.tables["virtual_wallet_ledger"]
                    if e["wallet_id"] == wallet_id and e["idempotency_key"] == idempotency_key
                ),
                None,
            )
            if existing is not None:
                return copy.deepcopy(existing)

            if entry_type == "roundup_credit" and transaction_id:
                dup_ru = next(
                    (
                        e for e in self.tables["virtual_wallet_ledger"]
                        if e["wallet_id"] == wallet_id and e["entry_type"] == "roundup_credit" and e.get("transaction_id") == transaction_id
                    ),
                    None,
                )
                if dup_ru is not None:
                    return copy.deepcopy(dup_ru)

            delta = Decimal(str(amount)).quantize(Decimal("0.01"))
            cur_bal = Decimal(str(wallet["virtual_cash_balance"])).quantize(Decimal("0.01"))
            new_bal = (cur_bal + delta).quantize(Decimal("0.01"))
            if new_bal < Decimal("0.00"):
                raise InvalidInputError(
                    f"Insufficient virtual wallet balance (available: {cur_bal}, delta: {delta})."
                )

            wallet["virtual_cash_balance"] = float(new_bal)
            if entry_type in ("roundup_credit", "virtual_deposit") and delta > 0:
                wallet["total_virtual_contributions"] = float(
                    (Decimal(str(wallet["total_virtual_contributions"])) + delta).quantize(Decimal("0.01"))
                )
            wallet["updated_at"] = utcnow_iso()

            entry = {
                "id": new_uuid(),
                "wallet_id": wallet_id,
                "user_id": user_id,
                "transaction_id": transaction_id,
                "investment_id": investment_id,
                "entry_type": entry_type,
                "amount": float(delta),
                "balance_after": float(new_bal),
                "idempotency_key": idempotency_key,
                "metadata": copy.deepcopy(metadata or {}),
                "created_at": utcnow_iso(),
            }
            self.tables["virtual_wallet_ledger"].append(entry)
            return copy.deepcopy(entry)

    def delete_user_owned_data(self, user_id: str) -> None:
        with self._lock:
            conv_ids = {c["id"] for c in self.tables["conversations"] if c["user_id"] == user_id}
            self.tables["chat_messages"] = [m for m in self.tables["chat_messages"] if m["conversation_id"] not in conv_ids]
            self.tables["agent_tool_calls"] = [t for t in self.tables["agent_tool_calls"] if t["conversation_id"] not in conv_ids]
            for tbl in (
                "conversations", "investment_fears", "learning_paths", "learning_progress",
                "simulations", "life_simulation_sessions", "scam_attempts", "financial_goals",
                "financial_insights", "assessment_sessions", "transactions",
                "financial_readiness_history", "adaptive_sip_plans", "adaptive_sip_history",
                "financial_analytics_snapshots", "financial_profiles",
            ):
                self.tables[tbl] = [r for r in self.tables[tbl] if r.get("user_id") != user_id]


class SupabaseGateway:
    """Unified gateway exposing live supabase-py client or InMemorySupabaseStore fallback."""

    def __init__(self, *, force_in_memory: bool = False) -> None:
        settings = get_settings()
        self.url = settings.SUPABASE_URL
        self.publishable_key = settings.SUPABASE_PUBLISHABLE_KEY
        self.service_role_key = settings.supabase_backend_key
        self._live_client: Any = None
        self.memory_store = InMemorySupabaseStore(seed_demo=True)

        if not force_in_memory and not settings.DEMO_MODE:
            if not self.url or not self.service_role_key:
                raise RuntimeError("Live mode requires Supabase URL and server credentials.")
            try:
                from supabase import create_client

                self._live_client = create_client(self.url, self.service_role_key)
            except Exception as exc:
                raise RuntimeError("Unable to initialize Supabase") from None

    @property
    def is_live(self) -> bool:
        return self._live_client is not None

    @property
    def raw_client(self) -> Any:
        return self._live_client


_gateway_instance: SupabaseGateway | None = None


def get_supabase_gateway() -> SupabaseGateway:
    global _gateway_instance
    if _gateway_instance is None:
        _gateway_instance = SupabaseGateway()
    return _gateway_instance


def set_supabase_gateway(gateway: SupabaseGateway | None) -> None:
    global _gateway_instance
    _gateway_instance = gateway


def get_store() -> InMemorySupabaseStore:
    return get_supabase_gateway().memory_store


def get_supabase_client() -> Any:
    return get_supabase_gateway().raw_client
