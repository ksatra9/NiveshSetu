"""Repository for Tables 14, 15, 16: assessment_questions, assessment_sessions, assessment_answers."""

from typing import Any
from app.database.repositories.base import BaseRepository
from app.database.supabase_client import utcnow_iso


class AssessmentRepository(BaseRepository):
    table_name = "assessment_sessions"

    def list_public_questions(self, actor_id: str) -> list[dict[str, Any]]:
        if self.gateway.is_live:
            return list(self.gateway.raw_client.table("assessment_questions_public").select("*").execute().data or [])
        return self.gateway.memory_store.select_public_view("assessment_questions_public", actor_id=actor_id)

    def get_question_with_key(self, question_id: str) -> dict[str, Any] | None:
        if self.gateway.is_live:
            rows = self.gateway.raw_client.table("assessment_questions").select("*").eq("id", question_id).execute().data
            return rows[0] if rows else None
        rows = self.gateway.memory_store.select("assessment_questions", filters={"id": question_id}, is_service_role=True)
        return rows[0] if rows else None

    def create_session(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self._insert(
            {
                "user_id": user_id,
                "conversation_id": data.get("conversation_id"),
                "assessment_type": data.get("assessment_type", "adaptive_literacy"),
                "difficulty": data.get("difficulty"),
                "total_questions": data.get("total_questions", 0),
                "correct_answers": 0,
                "score": 0.0,
                "topic_wise_scores": {},
                "knowledge_gaps": [],
                "status": "in_progress",
                "started_at": utcnow_iso(),
            },
            actor_id=user_id,
            is_service_role=True,
        )

    def list_sessions(self, user_id: str, *, limit: int = 10) -> list[dict[str, Any]]:
        return self._select(filters={"user_id": user_id}, order_by="started_at", desc=True, limit=limit)

    def list_incorrect_answers_for_user(self, user_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
        """Retrieve incorrect assessment_answers belonging strictly to user_id's sessions."""
        sessions = self.list_sessions(user_id, limit=5)
        if not sessions:
            return []
        session_ids = [s["id"] for s in sessions if s.get("id")]
        incorrect: list[dict[str, Any]] = []
        if self.gateway.is_live:
            for sid in session_ids:
                rows = (
                    self.gateway.raw_client.table("assessment_answers")
                    .select("*")
                    .eq("session_id", sid)
                    .eq("is_correct", False)
                    .execute()
                    .data
                    or []
                )
                incorrect.extend(rows)
                if len(incorrect) >= limit:
                    break
            return incorrect[:limit]

        store = self.gateway.memory_store
        for sid in session_ids:
            rows = store.select(
                "assessment_answers",
                filters={"session_id": sid, "is_correct": False},
                actor_id=user_id,
                is_service_role=True,
            )
            incorrect.extend(rows)
            if len(incorrect) >= limit:
                break
        return incorrect[:limit]

    def save_answer_and_rescore(
        self,
        *,
        session_id: str,
        user_id: str,
        question_id: str,
        presented_question: dict[str, Any],
        user_answer: Any,
        is_correct: bool,
        ai_feedback: str = "",
    ) -> dict[str, Any]:
        if self.gateway.is_live:
            ans = self.gateway.raw_client.table("assessment_answers").insert({
                "session_id": session_id,
                "question_id": question_id,
                "presented_question": presented_question,
                "user_answer": {"value": user_answer},
                "is_correct": is_correct,
                "ai_feedback": ai_feedback,
            }).execute().data[0]
            sess = self.gateway.raw_client.rpc("recalculate_assessment_session_score", {"p_session_id": session_id}).execute().data
            return {"answer": ans, "session": sess}

        store = self.gateway.memory_store
        ans = store.insert(
            "assessment_answers",
            {
                "session_id": session_id,
                "question_id": question_id,
                "presented_question": presented_question,
                "user_answer": {"value": user_answer},
                "is_correct": is_correct,
                "ai_feedback": ai_feedback,
                "answered_at": utcnow_iso(),
            },
            is_service_role=True,
        )
        all_ans = store.select("assessment_answers", filters={"session_id": session_id}, is_service_role=True)
        correct = sum(1 for a in all_ans if a["is_correct"])
        total = len(all_ans)
        score = round((correct / total) * 100.0, 2) if total > 0 else 0.0
        sess = store.update(
            "assessment_sessions",
            {"id": session_id, "user_id": user_id},
            {"correct_answers": correct, "score": score,
             **({"status": "completed", "completed_at": utcnow_iso()} if total == self._select(
                 filters={"id": session_id, "user_id": user_id}, limit=1)[0]["total_questions"] else {})},
            is_service_role=True,
        )[0]
        return {"answer": ans, "session": sess}
