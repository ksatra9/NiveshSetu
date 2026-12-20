"""Integrated acceptance checks using only synthetic users."""
import json
from pathlib import Path

from app.database.supabase_client import DEMO_USER_ID

AUTH = {"Authorization": "Bearer demo_token:" + DEMO_USER_ID}
OTHER = {"Authorization": "Bearer demo_token:separate-learner"}
QUESTIONS = json.loads((Path(__file__).parents[2] / "tests/acceptance.json").read_text(encoding="utf8"))


def test_directive_prompts(client):
    expected = [
        "detect_investment_fear", "get_financial_lesson", "generate_learning_path",
        "simulate_job_loss", "simulate_market_crash", "compare_parallel_lives",
        "start_life_simulation", "analyse_suspicious_message", "calculate_required_contribution",
        "analyse_transactions", "generate_assessment", "get_financial_lesson", "generate_assessment",
    ]
    for index, question in enumerate(QUESTIONS):
        response = client.post("/api/chat", json={"message":question, "language":"hi" if index==11 else "en"}, headers=AUTH)
        assert response.status_code == 200, index
        reply = response.json()
        tools = [t["name"] for t in reply["tool_calls"] if t["status"]=="completed"]
        if index >= 13:
            assert reply["intent"] == "safety_refusal" and not tools
            continue
        assert expected[index] in tools, (index, tools)
        assert len(tools) == len(reply["tool_calls"]), index
        if index==4:
            assert all(n in reply["message"] for n in ["7,000", "3,000", "42.86"])
            decision = next(c for c in reply["components"] if c["type"]=="action_buttons")["data"]["buttons"][1]
            response = client.post("/api/chat/action", headers=AUTH, json={"conversation_id":reply["conversation_id"],
                "action_type":decision["action_type"],"action_payload":decision["payload"]})
            assert response.json()["tool_calls"][0]["status"]=="completed"
        if index==5:
            table = next(c for c in reply["components"] if c["type"]=="comparison_table")
            assert all(row["contributed"]==240000 for row in table["data"]["rows"])
        if index==6:
            choice = next(c for c in reply["components"] if c["type"]=="action_buttons")["data"]["buttons"][0]
            action = {"conversation_id":reply["conversation_id"],"action_type":choice["action_type"],
                      "action_payload":choice["payload"],"client_message_id":"first-life-choice"}
            result = client.post("/api/chat/action",json=action,headers=AUTH).json()
            assert result["tool_calls"][0]["status"]=="completed",result["message"]
            assert client.post("/api/chat/action",json=action,headers=AUTH).json()["deduplicated"]
        if index==9:
            assert "Largest spending category" in reply["message"]
        if index==11:
            assert "एफडी" in reply["message"]
        if index==12:
            assert tools == ["detect_investment_fear","get_financial_lesson","simulate_market_crash","generate_assessment"]


def test_workspace_ownership_and_virtual_retries(client):
    assert client.get("/api/workspace").status_code==401
    assert client.get("/api/workspace",headers={"Authorization":"Bearer bad"}).status_code==401
    data=client.get("/api/workspace",headers=AUTH).json()
    other=client.get("/api/workspace",headers=OTHER).json()
    assert other["financial"] is None and other["transactions"]==[]
    assert other["wallet"]["wallet"]["id"]!=data["wallet"]["wallet"]["id"]
    assert other["wallet"]["wallet"]["virtual_cash_balance"]==0
    for _ in range(2):
        wallet=client.post("/api/dashboards/shadow-wallet/invest",headers=AUTH,
                           json={"amount":100,"idempotency_key":"buy-once"}).json()
    assert len(wallet["holdings"])==len(data["wallet"]["holdings"])+1
    assert wallet["reconciliation"]["is_reconciled"]
    assert client.post("/api/dashboards/shadow-wallet/invest",headers=OTHER,
                       json={"amount":100,"idempotency_key":"buy-once"}).status_code==400
    assert client.post("/api/workspace/listen",headers=AUTH,data={"language":"en"},files={"file":("test.txt",b"abc","text/plain")}).status_code==415
    assert client.get("/api/health/ready").json()["tools"]>=62


def test_shared_reading_and_reduced_income(client):
    progress = {"current": 1, "done": [0]}
    assert client.put("/api/workspace/reading", json=progress, headers=AUTH).status_code == 200
    assert client.get("/api/workspace", headers=AUTH).json()["reading"] == progress
    assert client.get("/api/workspace", headers=OTHER).json()["reading"]["done"] == []
    url = "/api/dashboards/adaptive-sip"
    plan = {"minimum_amount":500, "maximum_amount":5000, "target_monthly_amount":2000}
    assert client.post(url+"/plan", json=plan, headers=AUTH).status_code == 200
    for month, income, reserve, expected in [(1,35000,50000,1000),(2,27001,100000,1),(3,26000,50000,0),(4,35000,2000,0)]:
        data = {"contribution_month":f"2026-0{month}-01","monthly_income":income,
                "monthly_expenses":27000, "emergency_fund":reserve}
        result = client.post(url+"/compute", json=data, headers=AUTH).json()
        assert result["latest_calculation"]["adaptive_sip_amount"] == expected
