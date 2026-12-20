from concurrent.futures import ThreadPoolExecutor

import pytest
from app.core.exceptions import InvalidInputError
from app.database.supabase_client import DEMO_USER_ID as uid
from app.schemas.dashboards import TransactionIngestRequest, VirtualDepositRequest
from app.services.dashboards.service import (
    get_shadow_wallet_overview, ingest_and_analyse_transactions, shadow_deposit,
)


def purchase(key, cost):
    return ingest_and_analyse_transactions(uid, TransactionIngestRequest(transactions=[{
        "external_event_id": key, "amount": cost, "transaction_type": "debit",
        "category": "Groceries", "merchant_name": "Books", "payment_method": "virtual_wallet",
    }]))


def balance():
    rec = get_shadow_wallet_overview(uid)["reconciliation"]
    assert rec["is_reconciled"]
    return rec["wallet_balance"]


def test_wallet_expenses_and_retries(in_memory_supabase):
    shadow_deposit(uid, VirtualDepositRequest(amount=20000, idempotency_key="fund"))
    start = balance()
    r1 = purchase("a", 5000)
    assert r1["inserted_count"] == 1
    assert r1["virtual_reward_added"] == 500.0
    assert balance() == start - 4500
    r2 = purchase("b", 6000)
    assert r2["virtual_reward_added"] == 600.0
    assert balance() == start - 9900
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: purchase("c", 5000), range(2)))
    assert sum(r["inserted_count"] for r in results) == 1
    assert balance() == start - 14400
    assert purchase("c", 5000)["deduplicated_count"] == 1
    r4 = purchase("d", 47.25)
    assert r4["virtual_reward_added"] == 4.72
    assert balance() == round(start - 14442.53, 2)
    with pytest.raises(InvalidInputError, match="Insufficient"):
        purchase("e", 999999)
    assert balance() == round(start - 14442.53, 2)
    assert not any(t["external_event_id"] == "e" for t in in_memory_supabase.memory_store.tables["transactions"])
