"""Build consolidated supabase/schema.sql and deterministic supabase/seed.sql.

Run: python backend/scripts/generate_seed_sql.py
"""

import json
import math
import random
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = ROOT / "backend" / "app" / "data"
SUPABASE_DIR = ROOT / "supabase"
MIGRATIONS_DIR = SUPABASE_DIR / "migrations"

NAMESPACE = uuid.UUID("11111111-2222-3333-4444-555555555555")
DEMO_USER_ID = "00000000-0000-4000-8000-000000000001"
DEMO_CONV_ID = str(uuid.uuid5(NAMESPACE, "demo-conversation-1"))
DEMO_PATH_ID = str(uuid.uuid5(NAMESPACE, "demo-learning-path-1"))
DEMO_WALLET_ID = str(uuid.uuid5(NAMESPACE, "demo-wallet-1"))
DEMO_SIP_PLAN_ID = str(uuid.uuid5(NAMESPACE, "demo-adaptive-sip-plan-1"))


def _det_uuid(label: str) -> str:
    return str(uuid.uuid5(NAMESPACE, label))


def _sql_str(val: str | None) -> str:
    if val is None:
        return "NULL"
    return "'" + str(val).replace("'", "''") + "'"


def _sql_jsonb(obj) -> str:
    raw = json.dumps(obj, ensure_ascii=False).replace("'", "''")
    return f"'{raw}'::JSONB"


def _sql_text_array(items: list[str]) -> str:
    if not items:
        return "ARRAY[]::TEXT[]"
    joined = ", ".join(_sql_str(i) for i in items)
    return f"ARRAY[{joined}]::TEXT[]"


def _sql_uuid_array(items: list[str]) -> str:
    if not items:
        return "ARRAY[]::UUID[]"
    joined = ", ".join(f"{_sql_str(i)}::UUID" for i in items)
    return f"ARRAY[{joined}]::UUID[]"


def build_consolidated_schema() -> None:
    migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    parts = [
        "-- =============================================================================",
        "-- NiveshSetu AI — Consolidated Supabase PostgreSQL Schema",
        "-- Generated directly from supabase/migrations/001..018 for SQL Editor usage.",
        "-- DO NOT edit directly; edit migrations/ and re-run generate_seed_sql.py.",
        "-- =============================================================================\n",
    ]
    for mf in migration_files:
        parts.append(f"-- >>>>> BEGIN MIGRATION: {mf.name} <<<<<")
        parts.append(mf.read_text(encoding="utf-8").strip())
        parts.append(f"-- >>>>> END MIGRATION: {mf.name} <<<<<\n")
    (SUPABASE_DIR / "schema.sql").write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    print(f"Wrote consolidated schema.sql from {len(migration_files)} migrations.")


def build_seed_sql() -> None:
    rng = random.Random(42)
    lessons = json.loads((DATA_DIR / "financial_lessons.json").read_text(encoding="utf-8"))
    questions = json.loads((DATA_DIR / "assessment_questions.json").read_text(encoding="utf-8"))
    scams = json.loads((DATA_DIR / "scam_scenarios.json").read_text(encoding="utf-8"))

    lines: list[str] = [
        "-- =============================================================================",
        "-- NiveshSetu AI — Deterministic Synthetic Demo Seed (RNG seed=42)",
        "-- All starter content stays is_reviewed = FALSE until qualified review.",
        "-- All demo user transactions/balances are strictly synthetic & virtual.",
        "-- =============================================================================",
        "BEGIN;",
        "",
        "-- 1. Synthetic Auth User & Profile (Demo User)",
        "INSERT INTO auth.users (id, aud, role, email, raw_user_meta_data, created_at, updated_at)",
        f"VALUES ({_sql_str(DEMO_USER_ID)}::UUID, 'authenticated', 'authenticated', 'demo@niveshsetu.local', "
        f"{_sql_jsonb({'full_name': 'Aarav Demo', 'preferred_language': 'hinglish'})}, NOW(), NOW())",
        "ON CONFLICT (id) DO NOTHING;",
        "",
        "INSERT INTO public.profiles (id, full_name, age, occupation, preferred_language, investment_experience, investment_preference, onboarding_completed, financial_data_consent, consent_updated_at, is_demo_user)",
        f"VALUES ({_sql_str(DEMO_USER_ID)}::UUID, 'Aarav Demo', 26, 'Salaried employee', 'hinglish', 'beginner', "
        f"{_sql_text_array(['FD', 'Gold'])}, TRUE, TRUE, NOW(), TRUE)",
        "ON CONFLICT (id) DO UPDATE SET occupation = EXCLUDED.occupation, preferred_language = EXCLUDED.preferred_language, is_demo_user = TRUE;",
        "",
        "-- 2. Demo Financial Profile (cash_savings excludes separately recorded emergency_fund)",
        "INSERT INTO public.financial_profiles (id, user_id, monthly_income, monthly_essential_expenses, monthly_discretionary_expenses, monthly_emi, total_debt, emergency_fund, cash_savings, fd_value, gold_value, mutual_fund_value, monthly_sip, income_type, risk_tolerance, data_source)",
        f"VALUES ({_sql_str(_det_uuid('demo-fp-1'))}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, 35000.00, 18000.00, 4000.00, 5000.00, 45000.00, 50000.00, 12000.00, 30000.00, 20000.00, 0.00, 2000.00, 'salaried', 'conservative', 'synthetic')",
        "ON CONFLICT (user_id) DO NOTHING;",
        "",
        "-- 3. Starter Financial Lessons (is_reviewed = FALSE)",
    ]

    lesson_uuid_by_code: dict[str, str] = {}
    for lesson in lessons:
        lid = _det_uuid(f"lesson:{lesson['lesson_id']}")
        lesson_uuid_by_code[lesson["lesson_id"]] = lid
        content = {
            "reviewed_explanation": lesson["reviewed_explanation"],
            "interactive_activity": lesson["interactive_activity"],
            "knowledge_assessment": lesson["knowledge_assessment"],
            "completion_criteria": lesson["completion_criteria"],
        }
        lines.append(
            "INSERT INTO public.financial_lessons (id, lesson_code, title, category, difficulty, description, content, learning_objectives, real_life_example, related_simulation, estimated_minutes, is_reviewed, content_version) VALUES ("
            f"{_sql_str(lid)}::UUID, {_sql_str(lesson['lesson_id'])}, {_sql_str(lesson['title'])}, "
            f"{_sql_str(lesson.get('topic', 'general'))}, {_sql_str(lesson['difficulty'])}, "
            f"{_sql_str(lesson['learning_objective'])}, {_sql_jsonb(content)}, "
            f"{_sql_text_array([lesson['learning_objective']])}, {_sql_str(lesson['real_life_example'])}, "
            f"{_sql_str(lesson['related_simulation'])}, 6, FALSE, 1) ON CONFLICT (lesson_code) DO NOTHING;"
        )

    lines.append("\n-- 4. Assessment Questions (25, is_reviewed = FALSE)")
    for q in questions:
        qid = _det_uuid(f"question:{q['question_id']}")
        l_uuid = lesson_uuid_by_code.get(q.get("lesson_id", ""))
        l_expr = f"{_sql_str(l_uuid)}::UUID" if l_uuid else "NULL"
        lines.append(
            "INSERT INTO public.assessment_questions (id, lesson_id, topic, difficulty, question_type, question, options, correct_answer, explanation, is_reviewed) VALUES ("
            f"{_sql_str(qid)}::UUID, {l_expr}, {_sql_str(q['topic'])}, {_sql_str(q['difficulty'])}, "
            f"{_sql_str(q['type'])}, {_sql_str(q['question'])}, {_sql_jsonb(q['options']) if q['options'] is not None else 'NULL'}, "
            f"{_sql_jsonb({'answer': q['correct_answer'], 'tolerance': q.get('numeric_tolerance', 0)})}, "
            f"{_sql_str(q['explanation'])}, FALSE) ON CONFLICT (id) DO NOTHING;"
        )

    lines.append("\n-- 5. Fictional Scam Awareness Scenarios (8, is_reviewed = FALSE)")
    for s in scams:
        sid = _det_uuid(f"scam:{s['id']}")
        correct_opt = next((o["id"] for o in s["safe_options"] if o["is_safe"]), s["safe_options"][0]["id"])
        diff = "beginner" if s["risk_level"] == "high" else "intermediate"
        lines.append(
            "INSERT INTO public.scam_scenarios (id, scam_type, title, scenario_description, warning_signs, options, correct_option, explanation, difficulty, is_reviewed) VALUES ("
            f"{_sql_str(sid)}::UUID, {_sql_str(s['category'])}, {_sql_str(s['title'])}, "
            f"{_sql_str(s['sample_message'])}, {_sql_text_array(s['warning_signs'])}, "
            f"{_sql_jsonb(s['safe_options'])}, {_sql_str(correct_opt)}, {_sql_str(s['explanation'])}, "
            f"{_sql_str(diff)}, FALSE) ON CONFLICT (id) DO NOTHING;"
        )

    # 6. Example Conversation & Structured Interactive Messages
    ordered_lids = [lesson_uuid_by_code[l["lesson_id"]] for l in lessons[:6]]
    lines.extend([
        "\n-- 6. Example Conversation & Persistent Chat History",
        "INSERT INTO public.conversations (id, user_id, title, language, active_feature, context_summary, session_context)",
        f"VALUES ({_sql_str(DEMO_CONV_ID)}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, 'Starting Safely from FD & Gold', 'hinglish', 'fear_detection', "
        "'Beginner salaried user (INR 35,000/month) prefers FD and Gold and worries about losing money.', "
        f"{_sql_jsonb({'learning_path_id': DEMO_PATH_ID, 'active_simulation': None})}) ON CONFLICT (id) DO NOTHING;",
        "",
        "INSERT INTO public.chat_messages (id, conversation_id, sequence_number, client_message_id, role, content, message_type, language, components, suggested_questions, warnings, feature_type, model_name, status)",
        f"VALUES ({_sql_str(_det_uuid('msg-1'))}::UUID, {_sql_str(DEMO_CONV_ID)}::UUID, 1, {_sql_str(_det_uuid('client-msg-1'))}::UUID, 'user', "
        "'Mera salary 35000 hai aur main sirf FD aur Gold mein trust karta hoon. Paisa doobne ka darr lagta hai.', 'text', 'hinglish', '[]'::JSONB, '[]'::JSONB, '[]'::JSONB, 'fear_detection', NULL, 'completed') "
        "ON CONFLICT (conversation_id, sequence_number) DO NOTHING;",
        "",
        "INSERT INTO public.chat_messages (id, conversation_id, sequence_number, client_message_id, role, content, message_type, language, components, suggested_questions, warnings, feature_type, model_name, status)",
        f"VALUES ({_sql_str(_det_uuid('msg-2'))}::UUID, {_sql_str(DEMO_CONV_ID)}::UUID, 2, {_sql_str(_det_uuid('client-msg-2'))}::UUID, 'assistant', "
        "'Bilkul normal hai ki paisa doobne ka darr lage! Pehle virtual simulation mein experience lein bina ek bhi rupee risk kiye.', 'interactive', 'hinglish', "
        f"{_sql_jsonb([{'type': 'metric_card', 'title': 'Emergency Fund Coverage', 'value': '2.17 months', 'subtitle': 'Target: 3–6 months'}, {'type': 'warning_card', 'text': 'Virtual educational simulation only. Returns are never guaranteed.'}])}, "
        f"{_sql_jsonb(['Compare FD vs Gold vs Mutual Fund', 'Simulate 3-month job loss'])}, "
        f"{_sql_jsonb(['Confidence score is an uncalibrated AI model estimate.'])}, 'fear_detection', 'gemini-helium', 'completed') "
        "ON CONFLICT (conversation_id, sequence_number) DO NOTHING;",
        "",
        "-- 7. Investment Fear Record",
        "INSERT INTO public.investment_fears (id, user_id, conversation_id, primary_fear, secondary_fears, confidence_score, ai_explanation, knowledge_gaps, suggested_lessons, suggested_simulations)",
        f"VALUES ({_sql_str(_det_uuid('demo-fear-1'))}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, {_sql_str(DEMO_CONV_ID)}::UUID, 'fear_of_losing_money', "
        f"{_sql_text_array(['traditional_savings_preference'])}, 0.7800, 'Prefers FD and Gold due to fear of market loss.', "
        f"{_sql_text_array(['inflation', 'risk_and_return', 'diversification'])}, "
        f"{_sql_jsonb(['LES_INFLATION', 'LES_RISK_RETURN'])}, {_sql_jsonb(['parallel_financial_lives', 'investment_panic'])}) ON CONFLICT (id) DO NOTHING;",
        "",
        "-- 8. Learning Path & Completed Lessons",
        "INSERT INTO public.learning_paths (id, user_id, path_title, knowledge_level, ordered_lesson_ids, current_lesson_id, learning_objectives, status)",
        f"VALUES ({_sql_str(DEMO_PATH_ID)}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, 'First-Time Investor Foundation', 'beginner', "
        f"{_sql_uuid_array(ordered_lids)}, {_sql_str(ordered_lids[2])}::UUID, {_sql_jsonb(['Master cashflow', 'Build emergency buffer', 'Beat inflation'])}, 'active') "
        "ON CONFLICT (id) DO NOTHING;",
        "",
        "INSERT INTO public.learning_progress (id, user_id, learning_path_id, lesson_id, status, completion_percentage, assessment_score, attempt_count, started_at, completed_at)",
        f"VALUES ({_sql_str(_det_uuid('lp-1'))}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, {_sql_str(DEMO_PATH_ID)}::UUID, {_sql_str(ordered_lids[0])}::UUID, 'completed', 100, 90.00, 1, NOW() - INTERVAL '5 days', NOW() - INTERVAL '4 days') ON CONFLICT (learning_path_id, lesson_id) DO NOTHING;",
        "INSERT INTO public.learning_progress (id, user_id, learning_path_id, lesson_id, status, completion_percentage, assessment_score, attempt_count, started_at, completed_at)",
        f"VALUES ({_sql_str(_det_uuid('lp-2'))}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, {_sql_str(DEMO_PATH_ID)}::UUID, {_sql_str(ordered_lids[1])}::UUID, 'completed', 100, 85.00, 1, NOW() - INTERVAL '3 days', NOW() - INTERVAL '2 days') ON CONFLICT (learning_path_id, lesson_id) DO NOTHING;",
        "",
        "-- 9. Financial Goals & Example Simulations",
        "INSERT INTO public.financial_goals (id, user_id, goal_name, goal_type, target_amount, current_savings, monthly_contribution, target_date, priority, status)",
        f"VALUES ({_sql_str(_det_uuid('goal-1'))}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, '6-Month Emergency Fund', 'emergency_savings', 138000.00, 50000.00, 6000.00, '2028-03-31', 'critical', 'active') ON CONFLICT (id) DO NOTHING;",
        "INSERT INTO public.financial_goals (id, user_id, goal_name, goal_type, target_amount, current_savings, monthly_contribution, target_date, priority, status)",
        f"VALUES ({_sql_str(_det_uuid('goal-2'))}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, 'Two-Wheeler Upgrade', 'vehicle', 120000.00, 20000.00, 2500.00, '2029-12-31', 'medium', 'active') ON CONFLICT (id) DO NOTHING;",
    ])

    for sim_type, title, scen, res in [
        ("financial_emergency", "3-Month Job Loss Drill", "job_loss", {"coverage_months": 2.17, "cash_preserved_by_pausing_sip": 6000.0}),
        ("investment_panic", "20% Market Dip Drill", "drop_20_pct", {"required_gain_pct_to_recover": 25.0, "realised_loss_if_holding": 0.0}),
        ("parallel_financial_lives", "5-Year Cash vs FD vs Gold vs MF", "comparison_5y", {"contributions": 170000.0, "note": "Hypothetical non-guaranteed comparison."}),
    ]:
        lines.append(
            "INSERT INTO public.simulations (id, user_id, conversation_id, simulation_type, scenario_type, title, input_parameters, financial_profile_snapshot, simulation_results, chart_data, ai_explanation, assumptions, warnings, is_hypothetical) VALUES ("
            f"{_sql_str(_det_uuid('sim:' + sim_type))}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, {_sql_str(DEMO_CONV_ID)}::UUID, "
            f"{_sql_str(sim_type)}, {_sql_str(scen)}, {_sql_str(title)}, {_sql_jsonb({'monthly_income': 35000})}, "
            f"{_sql_jsonb({'emergency_fund': 50000, 'monthly_sip': 2000})}, {_sql_jsonb(res)}, "
            f"{_sql_jsonb({'labels': ['M1', 'M2', 'M3'], 'series': {'sample': [50000, 32000, 14000]}})}, "
            f"'Deterministic virtual simulation result stored for replay.', {_sql_jsonb({'is_demo': True})}, "
            f"{_sql_text_array(['Virtual educational simulation only.'])}, TRUE) ON CONFLICT (id) DO NOTHING;"
        )

    # 10. 100 Deterministic Synthetic UPI Transactions + Reconciled Virtual Wallet Ledger
    merchants = [
        ("groceries", ["FreshMart Kirana", "DMart Ready", "Local Sabzi Mandi"]),
        ("dining", ["Chai Point", "Udupi Cafe", "Swiggy Order"]),
        ("transport", ["Metro Card", "Uber Auto", "IndianOil Fuel"]),
        ("utilities", ["BESCOM Power", "Jio Fiber", "Airtel Mobile"]),
        ("shopping", ["Myntra Store", "Amazon Pay", "Medical Store"]),
        ("emi", ["Two-Wheeler Loan EMI"]),
        ("rent", ["PG House Rent"]),
    ]
    start_dt = datetime(2026, 9, 1, 9, 0, tzinfo=timezone.utc)
    tx_rows: list[tuple[str, str, Decimal, Decimal, str, str, str]] = []
    total_roundups = Decimal("0.00")
    total_income = Decimal("0.00")
    total_expenses = Decimal("0.00")

    # 3 salary credits + 97 UPI debits = 100 transactions total
    for m_idx in range(3):
        tx_id = _det_uuid(f"tx-salary-{m_idx}")
        ts = (start_dt + timedelta(days=m_idx * 30)).isoformat()
        tx_rows.append((tx_id, f"SYN_SAL_{m_idx+1:03d}", Decimal("35000.00"), Decimal("0.00"), "credit", "salary", ts))
        total_income += Decimal("35000.00")

    for i in range(97):
        cat, names = rng.choice(merchants)
        merchant = rng.choice(names)
        if cat == "rent":
            amt = Decimal("10000.00") if i % 32 == 0 else Decimal(str(rng.randint(120, 480)))
            if amt < Decimal("500"):
                cat = "groceries"
                merchant = "FreshMart Kirana"
        elif cat == "emi":
            amt = Decimal("5000.00") if i in (5, 35, 65) else Decimal(str(rng.randint(90, 410)))
            if amt < Decimal("500"):
                cat = "dining"
                merchant = "Chai Point"
        else:
            amt = Decimal(str(rng.randint(45, 785)))
        rem = float(amt) % 10.0
        roundup = Decimal(str(round((10.0 - rem) if rem != 0 else 0.0, 2))).quantize(Decimal("0.01"))
        ts = (start_dt + timedelta(days=rng.randint(0, 88), hours=rng.randint(1, 12))).isoformat()
        tx_id = _det_uuid(f"tx-upi-{i:03d}")
        tx_rows.append((tx_id, f"SYN_UPI_{i+1:03d}", amt, roundup, "debit", cat, ts))
        total_roundups += roundup
        total_expenses += amt

    assert len(tx_rows) == 100
    lines.append("\n-- 10. 100 Deterministic Synthetic UPI Transactions")
    for tx_id, ext_id, amt, roundup, ttype, cat, ts in tx_rows:
        lines.append(
            "INSERT INTO public.transactions (id, user_id, external_event_id, amount, transaction_type, category, merchant_name, payment_method, transaction_status, source, virtual_roundup_amount, is_verified, is_synthetic, transaction_at) VALUES ("
            f"{_sql_str(tx_id)}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, {_sql_str(ext_id)}, {amt:.2f}, "
            f"{_sql_str(ttype)}, {_sql_str(cat)}, {_sql_str(cat.title() + ' Demo')}, 'upi', 'completed', 'synthetic', "
            f"{roundup:.2f}, FALSE, TRUE, {_sql_str(ts)}::TIMESTAMPTZ) ON CONFLICT DO NOTHING;"
        )

    # Virtual Wallet + Reconciled Ledger: roundups credited, then INR 200 invested virtually
    deposit_amt = Decimal("2000.00")
    invest_amt = Decimal("200.00")
    ending_cash = (deposit_amt + total_roundups - invest_amt).quantize(Decimal("0.01"))
    total_contrib = (deposit_amt + total_roundups).quantize(Decimal("0.01"))

    inv_id = _det_uuid("demo-virtual-inv-1")
    lines.extend([
        "\n-- 11. Reconciled Virtual Wallet, Synthetic Investment & Append-Only Ledger",
        "INSERT INTO public.virtual_wallets (id, user_id, virtual_cash_balance, total_virtual_contributions, currency, is_virtual)",
        f"VALUES ({_sql_str(DEMO_WALLET_ID)}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, {ending_cash:.2f}, {total_contrib:.2f}, 'INR', TRUE)",
        "ON CONFLICT (user_id) DO UPDATE SET virtual_cash_balance = EXCLUDED.virtual_cash_balance, total_virtual_contributions = EXCLUDED.total_virtual_contributions;",
        "",
        "INSERT INTO public.virtual_investments (id, user_id, wallet_id, asset_type, asset_name, invested_amount, virtual_units, purchase_price, current_price, current_value, price_source, is_virtual)",
        f"VALUES ({_sql_str(inv_id)}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, {_sql_str(DEMO_WALLET_ID)}::UUID, 'index_basket', 'Virtual Broad Index Basket (Synthetic)', {invest_amt:.2f}, 2.00000000, 100.000000, 103.500000, 207.00, 'synthetic_demo', TRUE) ON CONFLICT (id) DO NOTHING;",
        "",
        "INSERT INTO public.virtual_wallet_ledger (id, wallet_id, user_id, entry_type, amount, balance_after, idempotency_key, metadata)",
        f"VALUES ({_sql_str(_det_uuid('ledger-dep-1'))}::UUID, {_sql_str(DEMO_WALLET_ID)}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, 'virtual_deposit', {deposit_amt:.2f}, {deposit_amt:.2f}, 'seed_deposit_1', '{{\"note\":\"Synthetic demo starter deposit\"}}'::JSONB) ON CONFLICT DO NOTHING;",
        "",
        "INSERT INTO public.virtual_wallet_ledger (id, wallet_id, user_id, entry_type, amount, balance_after, idempotency_key, metadata)",
        f"VALUES ({_sql_str(_det_uuid('ledger-roundup-sum'))}::UUID, {_sql_str(DEMO_WALLET_ID)}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, 'roundup_credit', {total_roundups:.2f}, {(deposit_amt + total_roundups):.2f}, 'seed_roundups_batch_1', '{{\"synthetic_tx_count\":97}}'::JSONB) ON CONFLICT DO NOTHING;",
        "",
        "INSERT INTO public.virtual_wallet_ledger (id, wallet_id, user_id, investment_id, entry_type, amount, balance_after, idempotency_key, metadata)",
        f"VALUES ({_sql_str(_det_uuid('ledger-inv-1'))}::UUID, {_sql_str(DEMO_WALLET_ID)}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, {_sql_str(inv_id)}::UUID, 'virtual_investment', {-invest_amt:.2f}, {ending_cash:.2f}, 'seed_virtual_inv_1', '{{\"asset\":\"index_basket\"}}'::JSONB) ON CONFLICT DO NOTHING;",
        "",
        "-- 12. Adaptive SIP Plan, History, Readiness History & Analytics Snapshot",
        "INSERT INTO public.adaptive_sip_plans (id, user_id, plan_name, target_monthly_amount, minimum_amount, maximum_amount, emergency_reserve_months, affordability_rules, status, is_virtual)",
        f"VALUES ({_sql_str(DEMO_SIP_PLAN_ID)}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, 'Starter Safety-First Virtual SIP', 2000.00, 500.00, 5000.00, 3.00, '{{\"pause_if_ef_below_months\":1.5}}'::JSONB, 'active', TRUE) ON CONFLICT (id) DO NOTHING;",
        "",
        "INSERT INTO public.adaptive_sip_history (id, user_id, plan_id, contribution_month, monthly_income, monthly_expenses, available_surplus, fixed_sip_amount, adaptive_sip_amount, actual_virtual_contribution, pause_reason, calculation_details)",
        f"VALUES ({_sql_str(_det_uuid('sip-hist-1'))}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, {_sql_str(DEMO_SIP_PLAN_ID)}::UUID, '2026-10-01', 35000.00, 27000.00, 8000.00, 2000.00, 1500.00, 1500.00, 'Emergency buffer below 3 months', '{{\"emergency_months\":2.17}}'::JSONB) ON CONFLICT (plan_id, contribution_month) DO NOTHING;",
        "INSERT INTO public.adaptive_sip_history (id, user_id, plan_id, contribution_month, monthly_income, monthly_expenses, available_surplus, fixed_sip_amount, adaptive_sip_amount, actual_virtual_contribution, pause_reason, calculation_details)",
        f"VALUES ({_sql_str(_det_uuid('sip-hist-2'))}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, {_sql_str(DEMO_SIP_PLAN_ID)}::UUID, '2026-11-01', 35000.00, 26000.00, 9000.00, 2000.00, 2000.00, 2000.00, NULL, '{{\"emergency_months\":2.45}}'::JSONB) ON CONFLICT (plan_id, contribution_month) DO NOTHING;",
        "",
        "INSERT INTO public.financial_readiness_history (id, user_id, readiness_score, emergency_coverage_months, savings_ratio, debt_to_income_ratio, income_stability_score, monthly_surplus, score_breakdown, financial_profile_snapshot, engine_version)",
        f"VALUES ({_sql_str(_det_uuid('readiness-1'))}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, 62.50, 2.17, 0.2286, 0.1429, 90.00, 8000.00, '{{\"emergency\":43,\"savings\":76,\"debt\":71,\"stability\":90}}'::JSONB, '{{\"monthly_income\":35000,\"emergency_fund\":50000}}'::JSONB, '1.0.0') ON CONFLICT (id) DO NOTHING;",
        "",
        "INSERT INTO public.financial_analytics_snapshots (id, user_id, period_start, period_end, total_income, total_expenses, total_savings, total_virtual_roundups, spending_categories, spending_anomalies, cashflow_forecast, portfolio_summary)",
        f"VALUES ({_sql_str(_det_uuid('analytics-1'))}::UUID, {_sql_str(DEMO_USER_ID)}::UUID, '2026-09-01', '2026-11-30', {total_income:.2f}, {total_expenses:.2f}, {(total_income - total_expenses):.2f}, {total_roundups:.2f}, '[]'::JSONB, '[]'::JSONB, '{{\"projected_monthly_surplus\":8000}}'::JSONB, '{{\"virtual_cash\":{ending_cash:.2f},\"virtual_investments\":207.00}}'::JSONB) ON CONFLICT (user_id, period_start, period_end) DO NOTHING;",
        "",
        "COMMIT;",
    ])

    (SUPABASE_DIR / "seed.sql").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote seed.sql with {len(tx_rows)} synthetic transactions, total roundups={total_roundups:.2f}, ending virtual cash={ending_cash:.2f}.")


if __name__ == "__main__":
    build_consolidated_schema()
    build_seed_sql()
