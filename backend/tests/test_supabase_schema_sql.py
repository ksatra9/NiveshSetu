"""Structural checks for the consolidated schema and additive user preference migration."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SUPABASE_DIR = ROOT / "supabase"
MIGRATIONS_DIR = SUPABASE_DIR / "migrations"

EXPECTED_TABLES = [
    "profiles",
    "financial_profiles",
    "investment_fears",
    "financial_lessons",
    "learning_paths",
    "learning_progress",
    "simulations",
    "life_simulation_sessions",
    "life_simulation_decisions",
    "scam_scenarios",
    "scam_attempts",
    "financial_goals",
    "financial_insights",
    "assessment_questions",
    "assessment_sessions",
    "assessment_answers",
    "conversations",
    "chat_messages",
    "agent_tool_calls",
    "transactions",
    "financial_readiness_history",
    "virtual_wallets",
    "virtual_investments",
    "virtual_wallet_ledger",
    "adaptive_sip_plans",
    "adaptive_sip_history",
    "financial_analytics_snapshots",
]

EXPECTED_FUNCTIONS = [
    "set_updated_at",
    "handle_new_user",
    "protect_profile_server_fields",
    "validate_learning_path_lessons",
    "enforce_cross_table_ownership",
    "bump_conversation_updated_at",
    "prevent_ledger_mutation",
    "append_chat_message_atomic",
    "record_virtual_wallet_entry",
    "apply_life_simulation_decision_atomic",
    "recalculate_assessment_session_score",
    "delete_user_owned_data",
]


def test_migrations_exist_in_order():
    files = sorted(p.name for p in MIGRATIONS_DIR.glob("*.sql"))
    assert len(files) == 21
    for idx, name in enumerate(files, start=1):
        assert name.startswith(f"{idx:03d}_"), f"Out-of-order migration: {name}"


def test_consolidated_schema_matches_individual_migrations():
    schema_sql = (SUPABASE_DIR / "schema.sql").read_text(encoding="utf-8")
    for mf in sorted(MIGRATIONS_DIR.glob("*.sql")):
        if mf.name.startswith("021_"):
            continue
        assert mf.name in schema_sql
        assert mf.read_text(encoding="utf-8").strip() in schema_sql


def test_user_preference_migration_is_additive_and_updates_signup_locale():
    migration = (MIGRATIONS_DIR / "021_persist_account_preferences.sql").read_text(encoding="utf-8")
    assert "ADD COLUMN IF NOT EXISTS theme_preference" in migration
    assert "'gu', 'ta', 'bn', 'te', 'kn', 'ml', 'pa', 'od'" in migration
    assert "SET search_path = ''" in migration
    assert "DROP TABLE" not in migration.upper()
    assert "TRUNCATE" not in migration.upper()


def test_all_27_tables_and_constraints_present():
    schema_sql = (SUPABASE_DIR / "schema.sql").read_text(encoding="utf-8")
    for tbl in EXPECTED_TABLES:
        assert re.search(rf"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+public\.{tbl}\b", schema_sql, re.I), (
            f"Missing table public.{tbl}"
        )
    assert "NUMERIC(14,2)" in schema_sql
    assert "gen_random_uuid()" in schema_sql
    assert "chk_notification_never_verified" in schema_sql
    assert "is_hypothetical BOOLEAN NOT NULL DEFAULT TRUE" in schema_sql
    assert "scam_scenarios_public" in schema_sql
    assert "assessment_questions_public" in schema_sql


def test_all_functions_rls_realtime_and_private_storage():
    schema_sql = (SUPABASE_DIR / "schema.sql").read_text(encoding="utf-8")
    for fn in EXPECTED_FUNCTIONS:
        assert f"FUNCTION public.{fn}(" in schema_sql, f"Missing function {fn}"

    rls_sql = (MIGRATIONS_DIR / "017_rls_policies.sql").read_text(encoding="utf-8")
    for tbl in EXPECTED_TABLES:
        assert f"'{tbl}'" in rls_sql, f"Table {tbl} missing from RLS enable loop"
    assert "REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;" in rls_sql
    assert "supabase_realtime" in rls_sql

    storage_sql = (MIGRATIONS_DIR / "018_storage_policies.sql").read_text(encoding="utf-8")
    for bucket in ("voice-recordings", "generated-audio", "financial-reports"):
        assert f"'{bucket}'" in storage_sql
    assert "storage.foldername(name))[1] = auth.uid()::TEXT" in storage_sql


def test_seed_sql_contains_100_synthetic_txns_and_unreviewed_content():
    seed_sql = (SUPABASE_DIR / "seed.sql").read_text(encoding="utf-8")
    tx_inserts = re.findall(r"INSERT INTO public\.transactions\b", seed_sql)
    assert len(tx_inserts) == 100
    assert "00000000-0000-4000-8000-000000000001" in seed_sql
    assert "35000.00" in seed_sql
    assert "50000.00" in seed_sql
    assert seed_sql.count("INSERT INTO public.financial_lessons") == 17
    assert seed_sql.count("INSERT INTO public.assessment_questions") == 25
    assert seed_sql.count("INSERT INTO public.scam_scenarios") == 8
    # Verify starter content remains unreviewed
    assert "TRUE, 1)" not in seed_sql
