"""Repository for Tables 8 & 9: life_simulation_sessions and life_simulation_decisions."""

from typing import Any
from app.core.exceptions import InvalidInputError, ResourceNotFoundError
from app.database.repositories.base import BaseRepository
from app.database.supabase_client import utcnow_iso


class LifeSimulationRepository(BaseRepository):
    table_name = "life_simulation_sessions"

    def create_session(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        initial = {
            "virtual_income": data.get("virtual_income", 35000.0),
            "virtual_expenses": data.get("virtual_expenses", 22000.0),
            "virtual_cash": data.get("virtual_cash", 12000.0),
            "virtual_emergency_fund": data.get("virtual_emergency_fund", 50000.0),
            "virtual_investments": data.get("virtual_investments", 0.0),
            "virtual_debt": data.get("virtual_debt", 0.0),
            "current_month": 1,
        }
        return self._insert(
            {
                "user_id": user_id,
                "conversation_id": data.get("conversation_id"),
                **initial,
                "current_scenario": data.get("current_scenario"),
                "initial_state": initial,
                "final_report": None,
                "state_version": 1,
                "status": "active",
                "started_at": utcnow_iso(),
            },
            actor_id=user_id,
            is_service_role=True,
        )

    def get_owned_session(self, session_id: str, user_id: str) -> dict[str, Any]:
        rows = self._select(filters={"id": session_id, "user_id": user_id}, limit=1)
        if not rows:
            raise ResourceNotFoundError(f"Life simulation session '{session_id}' not found.")
        return rows[0]

    def get_active_session(self, user_id: str) -> dict[str, Any] | None:
        rows = self._select(filters={"user_id": user_id, "status": "active"}, order_by="started_at", desc=True, limit=1)
        return rows[0] if rows else None

    def apply_decision_atomic(
        self,
        *,
        session_id: str,
        user_id: str,
        expected_version: int,
        month_number: int,
        scenario_title: str,
        scenario_description: str,
        available_options: list[dict[str, Any]],
        selected_option: str,
        state_after: dict[str, Any],
        financial_impact: dict[str, Any],
        ai_feedback: str,
        learning_outcome: str,
        idempotency_key: str,
        next_scenario: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if self.gateway.is_live:
            res = self.gateway.raw_client.rpc(
                "apply_life_simulation_decision_atomic",
                {
                    "p_session_id": session_id,
                    "p_user_id": user_id,
                    "p_expected_version": expected_version,
                    "p_month_number": month_number,
                    "p_scenario_title": scenario_title,
                    "p_scenario_description": scenario_description,
                    "p_available_options": available_options,
                    "p_selected_option": selected_option,
                    "p_state_after": state_after,
                    "p_financial_impact": financial_impact,
                    "p_ai_feedback": ai_feedback,
                    "p_learning_outcome": learning_outcome,
                    "p_idempotency_key": idempotency_key,
                    "p_next_scenario": next_scenario,
                },
            ).execute()
            return res.data if isinstance(res.data, dict) else res.data[0]

        store = self.gateway.memory_store
        session = self.get_owned_session(session_id, user_id)
        dup = store.select(
            "life_simulation_decisions",
            filters={"session_id": session_id, "idempotency_key": idempotency_key},
            is_service_role=True,
        )
        if dup:
            return dup[0]
        if session["status"] != "active":
            raise InvalidInputError("Life simulation session is not active.")
        if session["state_version"] != expected_version:
            raise InvalidInputError("Concurrent state modification detected.")

        before = {k: session[k] for k in ("virtual_income", "virtual_expenses", "virtual_cash", "virtual_emergency_fund", "virtual_investments", "virtual_debt", "current_month")}
        dec = store.insert(
            "life_simulation_decisions",
            {
                "session_id": session_id,
                "month_number": month_number,
                "scenario_title": scenario_title,
                "scenario_description": scenario_description,
                "available_options": available_options,
                "selected_option": selected_option,
                "state_before": before,
                "state_after": state_after,
                "financial_impact": financial_impact,
                "ai_feedback": ai_feedback,
                "learning_outcome": learning_outcome,
                "idempotency_key": idempotency_key,
            },
            is_service_role=True,
        )
        status = "completed" if month_number >= 12 else "active"
        store.update(
            "life_simulation_sessions",
            {"id": session_id},
            {
                **state_after,
                "current_month": min(12, month_number + 1),
                "current_scenario": next_scenario,
                "state_version": expected_version + 1,
                "status": status,
                "completed_at": utcnow_iso() if status == "completed" else None,
            },
            is_service_role=True,
        )
        return dec

    def list_decisions(self, session_id: str, user_id: str) -> list[dict[str, Any]]:
        self.get_owned_session(session_id, user_id)
        if self.gateway.is_live:
            return list(
                self.gateway.raw_client.table("life_simulation_decisions")
                .select("*")
                .eq("session_id", session_id)
                .order("month_number", desc=False)
                .execute()
                .data
                or []
            )
        return self.gateway.memory_store.select(
            "life_simulation_decisions",
            filters={"session_id": session_id},
            order_by="month_number",
            desc=False,
            actor_id=user_id,
            is_service_role=True,
        )

    def mark_restarted(self, session_id: str, user_id: str) -> dict[str, Any]:
        self.get_owned_session(session_id, user_id)
        updated = self._update(
            {"id": session_id, "user_id": user_id},
            {"status": "archived", "completed_at": utcnow_iso()},
            actor_id=user_id,
            is_service_role=True,
        )
        return updated[0] if updated else {}
