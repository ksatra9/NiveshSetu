"""Tests for persistent chatbot history, cursor pagination, SSE streaming, tool agent, and voice."""

import uuid
import pytest
from app.ai.tool_registry import AgentToolRegistry, REQUIRED_AGENT_TOOLS
from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway

AUTH_A = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}
AUTH_B = {"Authorization": "Bearer demo_token:99999999-0000-4000-8000-000000000099"}


def test_conversation_lifecycle_idempotency_and_isolation(client):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        # 1. Create conversation
        c_resp = client.post("/api/conversations", json={"title": "My Money Chat", "language": "hinglish"}, headers=AUTH_A)
        assert c_resp.status_code == 200
        conv_id = c_resp.json()["conversation"]["id"]

        # 2. Send persistent chat message triggering emergency simulation + tool calls
        cid = str(uuid.uuid4())
        chat1 = client.post(
            "/api/chat",
            json={"conversation_id": conv_id, "message": "Simulate a 3 month job loss emergency", "language": "en", "client_message_id": cid},
            headers=AUTH_A,
        )
        assert chat1.status_code == 200
        d1 = chat1.json()
        assert d1["deduplicated"] is False
        assert d1["assistant_message"]["components"]
        assert d1["tool_calls_recorded"] >= 2

        # 3. Retry with SAME client_message_id MUST NOT duplicate messages
        chat_dup = client.post(
            "/api/chat",
            json={"conversation_id": conv_id, "message": "Simulate a 3 month job loss emergency", "language": "en", "client_message_id": cid},
            headers=AUTH_A,
        )
        assert chat_dup.status_code == 200
        assert chat_dup.json()["deduplicated"] is True

        # 4. Cursor pagination check
        m_resp = client.get(f"/api/conversations/{conv_id}/messages?limit=1", headers=AUTH_A)
        assert m_resp.status_code == 200
        assert len(m_resp.json()["messages"]) == 1
        assert m_resp.json()["has_more"] is True
        cursor = m_resp.json()["next_cursor"]
        prev_resp = client.get(f"/api/conversations/{conv_id}/messages?cursor_seq={cursor}&limit=10", headers=AUTH_A)
        assert prev_resp.status_code == 200
        assert len(prev_resp.json()["messages"]) == 1

        # 5. User B CANNOT read, rename, or delete User A's conversation
        assert client.get(f"/api/conversations/{conv_id}", headers=AUTH_B).status_code == 404
        assert client.patch(f"/api/conversations/{conv_id}", json={"title": "Hacked"}, headers=AUTH_B).status_code == 404
        assert client.delete(f"/api/conversations/{conv_id}", headers=AUTH_B).status_code == 404

        # 6. Rename & inspect tool calls
        upd = client.patch(f"/api/conversations/{conv_id}", json={"title": "Renamed Drill"}, headers=AUTH_A)
        assert upd.status_code == 200
        assert upd.json()["conversation"]["title"] == "Renamed Drill"

        detail = client.get(f"/api/conversations/{conv_id}", headers=AUTH_A)
        assert detail.status_code == 200
        assert len(detail.json()["tool_calls"]) >= 2

        # 7. Delete conversation cascades messages
        deleted = client.delete(f"/api/conversations/{conv_id}", headers=AUTH_A)
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True
    finally:
        set_supabase_gateway(None)


def test_sse_stream_and_voice_storage_no_base64_in_db(client):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        stream_resp = client.post(
            "/api/chat/stream",
            json={"message": "Compare FD vs Gold vs Mutual Fund", "language": "en"},
            headers=AUTH_A,
        )
        assert stream_resp.status_code == 200
        text = stream_resp.text
        assert "event: message_start" in text
        assert "event: tool_started" in text
        assert "event: tool_completed" in text
        assert "event: text_delta" in text
        assert "event: component" in text
        assert "event: message_complete" in text

        voice_resp = client.post(
            "/api/chat/voice",
            files={"file": ("question.wav", b"RIFF0000WAVE", "audio/wav")},
            data={"language": "hi"},
            headers=AUTH_A,
        )
        assert voice_resp.status_code == 200
        vdata = voice_resp.json()
        assert vdata["audio_signed_url"] is not None
        assert vdata["assistant_message"]["audio_storage_path"].startswith(f"{DEMO_USER_ID}/")
        # Confirm NO raw base64 audio blob was stored inside PostgreSQL content
        assert len(vdata["assistant_message"]["content"]) < 2000
        assert "RIFF" not in vdata["assistant_message"]["content"]
    finally:
        set_supabase_gateway(None)


def test_tool_registry_blocks_non_allowlisted_sql():
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        reg = AgentToolRegistry(user_id=DEMO_USER_ID)
        decls = reg.get_gemini_tool_declarations()
        decl_names = {d.name for d in decls}
        for req_name in REQUIRED_AGENT_TOOLS:
            assert req_name in reg.allowlist, f"Missing allowlisted tool: {req_name}"
            assert req_name in decl_names, f"Missing Gemini declaration: {req_name}"
        assert len(reg.allowlist) == 62
        assert "get_financial_analytics" in reg.allowlist
        assert len(decls) >= 44
        assert "detect_investment_fear" in reg.allowlist
        assert "get_financial_lesson" in reg.allowlist
        assert "personalise_financial_lesson" in reg.allowlist
        assert "explain_financial_concept" in reg.allowlist
        assert "generate_learning_path" in reg.allowlist
        assert "select_next_lesson" in reg.allowlist
        assert "get_learning_progress" in reg.allowlist
        assert "simulate_financial_emergency" in reg.allowlist
        assert "simulate_market_crash" in reg.allowlist
        assert "compare_parallel_lives" in reg.allowlist
        assert "start_life_simulation" in reg.allowlist
        assert "analyse_suspicious_message" in reg.allowlist
        assert "create_financial_goal" in reg.allowlist
        assert "generate_financial_insights" in reg.allowlist
        assert "start_financial_assessment" in reg.allowlist
        assert "process_multilingual_message" in reg.allowlist
        with pytest.raises(PermissionError):
            reg.execute("execute_arbitrary_sql", {"query": "SELECT * FROM auth.users"})
        assert "financial_profile" in reg.execute("get_financial_profile")
    finally:
        set_supabase_gateway(None)
