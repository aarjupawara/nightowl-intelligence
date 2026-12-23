"""Central YAML configuration loader for NightOwl Intelligence V7.0."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"


def load_yaml_config(filename: str) -> dict[str, Any]:
    """Load a YAML file from config/ and return its parsed dictionary."""
    path = CONFIG_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Expected YAML mapping at root of {path}")
    return data


def get_project_config() -> dict[str, Any]:
    return load_yaml_config("project.yaml")


def get_data_sources_config() -> dict[str, Any]:
    return load_yaml_config("data_sources.yaml")


def get_cost_policies_config() -> dict[str, Any]:
    return load_yaml_config("cost_policies.yaml")


def get_metric_definitions_config() -> dict[str, Any]:
    return load_yaml_config("metric_definitions.yaml")
