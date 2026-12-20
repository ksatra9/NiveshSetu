"""Security & RLS tests verifying User A vs User B isolation, immutability, and Storage auth."""

import pytest
from app.core.exceptions import InvalidInputError
from app.database.auth import verify_supabase_token
from app.database.storage import StorageService
from app.database.supabase_client import (
    ConflictError,
    ForbiddenAccessError,
    InMemorySupabaseStore,
    SupabaseGateway,
    UnauthorizedError,
    set_supabase_gateway,
)
from app.database.repositories import VirtualWalletRepository

USER_A = "10000000-0000-4000-8000-00000000000a"
USER_B = "20000000-0000-4000-8000-00000000000b"


def _fresh_store() -> InMemorySupabaseStore:
    store = InMemorySupabaseStore(seed_demo=False)
    for uid, name in ((USER_A, "Alice"), (USER_B, "Bob")):
        store.insert("profiles", {"id": uid, "full_name": name, "is_demo_user": False}, is_service_role=True)
        store.insert("financial_profiles", {"user_id": uid, "monthly_income": 40000.0}, is_service_role=True)
        store.insert("virtual_wallets", {"user_id": uid, "virtual_cash_balance": 1000.0, "total_virtual_contributions": 1000.0, "is_virtual": True}, is_service_role=True)
    return store


def test_user_isolation_and_anonymous_blocked():
    store = _fresh_store()
    conv_a = store.insert("conversations", {"user_id": USER_A, "title": "Alice private chat"}, is_service_role=True)
    store.append_chat_message_atomic(conversation_id=conv_a["id"], role="user", content="Secret Alice note")
    store.insert("financial_goals", {"user_id": USER_A, "goal_name": "Alice House", "goal_type": "house", "target_amount": 500000, "target_date": "2030-01-01"}, is_service_role=True)
    store.insert("simulations", {"user_id": USER_A, "conversation_id": conv_a["id"], "simulation_type": "financial_emergency", "title": "Alice sim"}, is_service_role=True)
    store.insert("transactions", {"user_id": USER_A, "amount": 250, "transaction_type": "debit", "category": "food", "source": "synthetic"}, is_service_role=True)

    # Anonymous user cannot read private tables
    assert store.select("financial_profiles", actor_id=None, is_service_role=False) == []
    assert store.select("conversations", actor_id=None, is_service_role=False) == []
    assert store.select("chat_messages", actor_id=None, is_service_role=False) == []

    # User B cannot read ANY of User A's records
    assert store.select("conversations", actor_id=USER_B, is_service_role=False) == []
    assert store.select("chat_messages", actor_id=USER_B, is_service_role=False) == []
    assert store.select("financial_goals", actor_id=USER_B, is_service_role=False) == []
    assert store.select("simulations", actor_id=USER_B, is_service_role=False) == []
    assert store.select("transactions", actor_id=USER_B, is_service_role=False) == []
    assert len(store.select("financial_profiles", actor_id=USER_B, is_service_role=False)) == 1
    assert store.select("financial_profiles", actor_id=USER_B, is_service_role=False)[0]["user_id"] == USER_B


def test_clients_cannot_write_assistant_messages_scores_or_wallet_ledger():
    store = _fresh_store()
    conv_a = store.insert("conversations", {"user_id": USER_A, "title": "Chat"}, is_service_role=True)

    with pytest.raises(ForbiddenAccessError):
        store.insert("chat_messages", {"conversation_id": conv_a["id"], "sequence_number": 1, "role": "assistant", "content": "fake"}, actor_id=USER_A, is_service_role=False)
    with pytest.raises(ForbiddenAccessError):
        store.insert("simulations", {"user_id": USER_A, "simulation_type": "inflation", "title": "tampered"}, actor_id=USER_A, is_service_role=False)
    with pytest.raises(ForbiddenAccessError):
        store.insert("financial_readiness_history", {"user_id": USER_A, "readiness_score": 100}, actor_id=USER_A, is_service_role=False)
    with pytest.raises(ForbiddenAccessError):
        store.insert("agent_tool_calls", {"conversation_id": conv_a["id"], "tool_call_identifier": "t1", "tool_name": "evil"}, actor_id=USER_A, is_service_role=False)
    with pytest.raises(ForbiddenAccessError):
        store.update("virtual_wallets", {"user_id": USER_A}, {"virtual_cash_balance": 999999}, actor_id=USER_A, is_service_role=False)
    with pytest.raises(ForbiddenAccessError):
        store.update("profiles", {"id": USER_A}, {"is_demo_user": True}, actor_id=USER_A, is_service_role=False)


def test_answer_keys_hidden_and_cross_table_ownership_enforced():
    store = _fresh_store()
    with pytest.raises(ForbiddenAccessError):
        store.select("scam_scenarios", actor_id=USER_A, is_service_role=False)
    with pytest.raises(ForbiddenAccessError):
        store.select("assessment_questions", actor_id=USER_A, is_service_role=False)

    pub_scams = store.select_public_view("scam_scenarios_public", actor_id=USER_A)
    assert len(pub_scams) == 10
    assert all("correct_option" not in s and "explanation" not in s for s in pub_scams)

    pub_qs = store.select_public_view("assessment_questions_public", actor_id=USER_A)
    assert len(pub_qs) == 25
    assert all("correct_answer" not in q and "explanation" not in q for q in pub_qs)

    # Cross-table ownership: User B cannot attach a simulation to User A's conversation
    conv_a = store.insert("conversations", {"user_id": USER_A, "title": "Alice Conv"}, is_service_role=True)
    with pytest.raises(ForbiddenAccessError):
        store.insert("simulations", {"user_id": USER_B, "conversation_id": conv_a["id"], "simulation_type": "inflation", "title": "Hijack"}, is_service_role=True)


def test_virtual_wallet_append_only_idempotency_and_reconciliation():
    store = _fresh_store()
    gw = SupabaseGateway(force_in_memory=True)
    gw.memory_store = store
    set_supabase_gateway(gw)
    try:
        repo = VirtualWalletRepository(gw)
        wallet = repo.get_or_create_wallet(USER_A)
        # Seed initial balance delta entry
        store.tables["virtual_wallets"][0]["virtual_cash_balance"] = 0.0
        store.tables["virtual_wallets"][0]["total_virtual_contributions"] = 0.0

        repo.record_entry(user_id=USER_A, entry_type="virtual_deposit", amount=500, idempotency_key="dep_1")
        # Duplicate idempotency key MUST NOT double credit
        repo.record_entry(user_id=USER_A, entry_type="virtual_deposit", amount=500, idempotency_key="dep_1")
        repo.record_entry(user_id=USER_A, entry_type="roundup_credit", amount=25.5, idempotency_key="ru_1", transaction_id="tx_1")
        # Duplicate roundup for same transaction MUST NOT double credit
        repo.record_entry(user_id=USER_A, entry_type="roundup_credit", amount=25.5, idempotency_key="ru_2", transaction_id="tx_1")
        repo.record_entry(user_id=USER_A, entry_type="virtual_investment", amount=-125.5, idempotency_key="inv_1")

        # Negative balance prevented
        with pytest.raises(InvalidInputError):
            repo.record_entry(user_id=USER_A, entry_type="virtual_investment", amount=-5000, idempotency_key="inv_fail")

        # Ledger is strictly append-only
        with pytest.raises(ForbiddenAccessError):
            store.update("virtual_wallet_ledger", {"wallet_id": wallet["id"]}, {"amount": 9999}, is_service_role=True)
        with pytest.raises(ForbiddenAccessError):
            store.delete("virtual_wallet_ledger", {"wallet_id": wallet["id"]}, is_service_role=True)

        rec = repo.reconcile_balance(USER_A)
        assert rec["wallet_balance"] == 400.0
        assert rec["ledger_sum"] == 400.0
        assert rec["is_reconciled"] is True
    finally:
        set_supabase_gateway(None)


def test_notification_transaction_cannot_be_verified_and_deduped():
    store = _fresh_store()
    with pytest.raises(InvalidInputError):
        store.insert("transactions", {"user_id": USER_A, "amount": 100, "transaction_type": "debit", "category": "food", "source": "paytm_notification", "is_verified": True}, is_service_role=True)

    store.insert("transactions", {"user_id": USER_A, "external_event_id": "evt_1", "amount": 100, "transaction_type": "debit", "category": "food", "source": "paytm_notification", "is_verified": False}, is_service_role=True)
    with pytest.raises(ConflictError):
        store.insert("transactions", {"user_id": USER_A, "external_event_id": "evt_1", "amount": 100, "transaction_type": "debit", "category": "food", "source": "paytm_notification", "is_verified": False}, is_service_role=True)


def test_private_storage_isolation():
    gw = SupabaseGateway(force_in_memory=True)
    gw.memory_store = _fresh_store()
    set_supabase_gateway(gw)
    try:
        storage = StorageService()
        meta = storage.upload_bytes(
            bucket="voice-recordings",
            user_id=USER_A,
            conversation_id="conv-1",
            filename="q.wav",
            content_type="audio/wav",
            data=b"RIFF0000WAVE",
        )
        assert meta["path"].startswith(f"{USER_A}/conv-1/")
        # Owner can sign URL
        url = storage.create_signed_url(bucket="voice-recordings", path=meta["path"], actor_id=USER_A)
        assert "expires_in=" in url
        # Other user DENIED
        with pytest.raises(ForbiddenAccessError):
            storage.create_signed_url(bucket="voice-recordings", path=meta["path"], actor_id=USER_B)
        with pytest.raises(ForbiddenAccessError):
            storage.delete_object(bucket="voice-recordings", path=meta["path"], actor_id=USER_B)
        # Disallowed MIME rejected
        with pytest.raises(InvalidInputError):
            storage.upload_bytes(bucket="voice-recordings", user_id=USER_A, conversation_id="conv-1", filename="evil.exe", content_type="application/octet-stream", data=b"MZ")
        # Token verification helper
        assert verify_supabase_token(f"demo_token:{USER_A}").user_id == USER_A
        with pytest.raises(UnauthorizedError):
            verify_supabase_token("")
    finally:
        set_supabase_gateway(None)
