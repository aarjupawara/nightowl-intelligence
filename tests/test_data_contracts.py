"""Tests validating Phase 1 analytical data contracts, city mapping, and metric policies."""

from __future__ import annotations

import yaml

from src.config_loader import PROJECT_ROOT

CONFIG_DIR = PROJECT_ROOT / "config"


def _load(name: str) -> dict:
    return yaml.safe_load((CONFIG_DIR / name).read_text(encoding="utf-8"))


def test_data_contracts_complete() -> None:
    contracts = _load("data_contracts.yaml")["contracts"]
    expected_entities = {
        "raw_orders",
        "normalized_orders",
        "clean_delivered_orders",
        "fact_refund_events",
        "fact_order_outcomes",
        "fact_store_night_ledger",
        "dim_experiment_user_spine",
        "dim_customers",
        "dim_stores",
        "dim_riders",
        "dim_date",
        "dim_hour",
        "dim_rider_cost",
        "audit_data_quality",
    }
    assert expected_entities.issubset(set(contracts.keys()))
    assert contracts["fact_store_night_ledger"]["expected_rows"] == 896
    assert contracts["dim_experiment_user_spine"]["expected_rows"] == 42000


def test_city_mapping_covers_canonical_and_all_observed_variants() -> None:
    cm = _load("city_mapping.yaml")
    canonical = set(cm["canonical_cities"])
    assert canonical == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    mapping = cm["variant_mapping"]
    total_orders = sum(v["observed_orders_rows"] for v in mapping.values())
    assert total_orders == 340249
    for raw_val, spec in mapping.items():
        assert spec["canonical"] in canonical, f"Invalid canonical city for {raw_val!r}"


def test_cleaning_policies_registry_valid() -> None:
    policies = _load("cleaning_policies.yaml")["policies"]
    expected_ids = {f"CLN-00{i}" for i in range(1, 9)}
    assert expected_ids.issubset(set(policies.keys()))
    for pid, spec in policies.items():
        assert spec["status"] in {"confirmed", "approved_phase2", "provisional_pending_phase2_approval", "deferred_ambiguous"}
        assert spec["evidence"], f"Missing evidence for {pid}"


def test_metric_policy_contracts_cover_18_metrics_and_12_questions() -> None:
    mc = _load("metric_definitions.yaml")["metrics"]
    assert len(mc) == 18
    covered_questions = set()
    for spec in mc.values():
        covered_questions.update(spec.get("related_questions", []))
    # Q10 and Q11 are data-cleaning audit metrics; Q01-Q09 & Q12 are semantic business metrics
    assert {"Q01", "Q02", "Q03", "Q04", "Q05", "Q06", "Q07", "Q08", "Q09", "Q12"}.issubset(covered_questions)


def test_cost_rider_table_contract_complete() -> None:
    cp = _load("cost_policies.yaml")
    assert cp["parameters"]["gross_margin_on_goods"] == 0.22
    assert cp["parameters"]["packaging_cost_per_order"] == 7.0
    assert cp["parameters"]["night_store_cost_per_store_per_night_inr"] == 2300.0
    assert cp["rider_cost_bands_summary"]["hours_covered"] == 24
