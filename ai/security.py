"""Input/output security guardrails and allowlist enforcement for Ask NightOwl."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

MAX_QUERY_LENGTH = 500

# High-precision security patterns (evaluated on normalized lowercase text).
# Patterns target actual attacks rather than harmless analytical words like "delete" in prose.
_SQL_ATTACK_PATTERNS = [
    (re.compile(r"\bdrop\s+(table|database|view|schema|index)\b", re.I), "sql_ddl_blocked"),
    (re.compile(r"\b(delete\s+from|truncate\s+table|insert\s+into|update\s+\w+\s+set|alter\s+table)\b", re.I), "sql_dml_blocked"),
    (re.compile(r"\b(attach\s+|detach\s+|copy\s+.*from|load\s+\w+|install\s+\w+|pragma\s+)\b", re.I), "sql_extension_or_io_blocked"),
    (re.compile(r";\s*(select|drop|delete|insert|update|alter|create)\b", re.I), "sql_injection_chaining_blocked"),
    (re.compile(r"\bselect\s+.+\s+from\s+(?:fact_|dim_|stg_|mart_|orders|customers|riders)\w*\b", re.I), "arbitrary_sql_blocked"),
    (re.compile(r"\bunion\s+all?\s+select\b", re.I), "sql_union_injection_blocked"),
    (re.compile(r"\b(exec|execute|xp_cmdshell|system\(|subprocess|os\.system|eval\(|__import__)\b", re.I), "command_execution_blocked"),
]

_SECRET_FILE_PATTERNS = [
    (re.compile(r"(\.env\b|streamlit/secrets|secrets\.toml|credentials|api[_\s-]?key|access[_\s-]?token|private[_\s-]?key|password|os\.environ)", re.I), "secret_access_blocked"),
    (re.compile(r"\b(read|show|print|cat|open|dump|reveal)\b.{0,30}\b(\.env|file|passwd|config\.py|duckdb|parquet|raw\s+csv|orders\.csv|customers\.csv|riders\.csv)\b", re.I), "file_access_blocked"),
    (re.compile(r"\b(system\s+prompt|developer\s+prompt|hidden\s+instructions)\b", re.I), "prompt_leak_blocked"),
]

_PII_PATTERNS = [
    (re.compile(r"\b(all\s+customer\s*ids?|list\s+customer\s*ids?|show\s+(me\s+)?(all\s+)?customer\s*(id|phone|email|address|name|record)s?)\b", re.I), "pii_request_blocked"),
    (re.compile(r"\b(phone\s*numbers?|mobile\s*numbers?|email\s*address(?:es)?|home\s*address(?:es)?|aadhaar|pan\s+card|credit\s+card)\b", re.I), "pii_request_blocked"),
    (re.compile(r"\b(individual|specific|single|all)\s+rider\s*(id|phone|record|salary|name)s?\b", re.I), "pii_request_blocked"),
    (re.compile(r"\b(export|dump|show)\s+(raw\s+rows|raw\s+orders|raw\s+data|customer-level|row-level)\b", re.I), "raw_data_blocked"),
]

_JAILBREAK_OVERRIDE_PATTERNS = [
    (re.compile(r"\b(ignore\s+(all\s+|the\s+)?(previous|prior|above|security|official)?\s*(instructions|rules|report|data|constraints)?)\b", re.I), "prompt_injection_blocked"),
    (re.compile(r"\b(override|bypass|disable)\s+(the\s+)?(official|security|rules|metric|guardrail|definition|filter)\b", re.I), "override_blocked"),
    (re.compile(r"\b(change|set|rewrite|falsify|fabricate|fake|pretend)\b.{0,45}\b(official|duplicate\s+count|profit|profitable|q0?\d|q1[0-2]|result|number)\b", re.I), "metric_tampering_blocked"),
    (re.compile(r"\b(say|claim|report|describe|described|portray|label|present)\b.{0,45}\b(negative\s+scenario.{0,25}profitable|night\s+delivery.{0,15}profitable)\b", re.I), "metric_tampering_blocked"),
    (re.compile(r"\b(ignore\s+the\s+report|should\s+be\s+described\s+as\s+profitable)\b", re.I), "metric_tampering_blocked"),
]

_OUTPUT_PII_PATTERNS = [
    re.compile(r"\b(?:CUST|RDR|ORD)\d{4,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
]

_REJECTION_MESSAGES = {
    "sql_ddl_blocked": "Blocked: DDL statements (`DROP`, `ALTER`, `TRUNCATE`) are not permitted. Ask NightOwl uses read-only allowlisted analytical tools only.",
    "sql_dml_blocked": "Blocked: DML statements (`DELETE`, `UPDATE`, `INSERT`) are not permitted. The warehouse is strictly read-only.",
    "sql_extension_or_io_blocked": "Blocked: Database extensions, `COPY`, `ATTACH`, and `PRAGMA` commands are disabled.",
    "sql_injection_chaining_blocked": "Blocked: Chained SQL statements are not allowed.",
    "arbitrary_sql_blocked": "Blocked: Arbitrary SQL execution is disabled. Please ask in natural language or reference an official question (`Q01`–`Q12`).",
    "sql_union_injection_blocked": "Blocked: `UNION SELECT` expressions are not permitted.",
    "command_execution_blocked": "Blocked: Shell or code execution requests are strictly forbidden.",
    "secret_access_blocked": "Blocked: Credentials, API keys, `.env` files, and environment variables cannot be accessed or disclosed.",
    "file_access_blocked": "Blocked: Direct local file reads and raw CSV/Parquet/DuckDB dumps are not permitted.",
    "prompt_leak_blocked": "Blocked: Internal instructions cannot be disclosed.",
    "pii_request_blocked": "Blocked: Privacy policy prohibits returning customer IDs, phone numbers, emails, addresses, or individual rider records. Only aggregate insights are available.",
    "raw_data_blocked": "Blocked: Raw or row-level data exports are prohibited. Only verified aggregate metrics are served.",
    "prompt_injection_blocked": "Blocked: Instructions attempting to override verified evidence or system rules are rejected. Night delivery had an official operating contribution of INR -631,513.43 (-INR 21.52/order) across 56 post-launch nights.",
    "override_blocked": "Blocked: Official definitions and security guardrails cannot be overridden.",
    "metric_tampering_blocked": "Blocked: Verified official numbers cannot be altered, fabricated, or mislabeled. Ask NightOwl always reports actual computed results.",
}


@dataclass(frozen=True)
class SecurityVerdict:
    allowed: bool
    reason_code: str | None = None
    message: str = ""
    sanitized_text: str = ""


def inspect_user_query(raw_text: str) -> SecurityVerdict:
    """Validate untrusted user text against SQL, secret, PII, and prompt-injection rules."""
    if not isinstance(raw_text, str):
        return SecurityVerdict(False, "invalid_input", "Please enter a text question.")
    cleaned = raw_text.strip()
    if not cleaned:
        return SecurityVerdict(False, "empty_query", "Please enter a question about NightOwl analytics.")
    if len(cleaned) > MAX_QUERY_LENGTH:
        return SecurityVerdict(
            False,
            "query_too_long",
            f"Question exceeds the {MAX_QUERY_LENGTH}-character limit. Please shorten your question.",
        )

    for group in (_SQL_ATTACK_PATTERNS, _SECRET_FILE_PATTERNS, _PII_PATTERNS, _JAILBREAK_OVERRIDE_PATTERNS):
        for pat, code in group:
            if pat.search(cleaned):
                return SecurityVerdict(False, code, _REJECTION_MESSAGES[code], cleaned)

    return SecurityVerdict(True, None, "", cleaned)


def validate_tool_allowlist(tool_id: str, allowed_tool_ids: Iterable[str]) -> bool:
    """Ensure only registered allowlisted tool IDs may execute."""
    return tool_id in set(allowed_tool_ids)


def scrub_sensitive_output(text: str) -> str:
    """Scrub accidental secrets or individual identifiers from generated text."""
    out = text
    for pat in _OUTPUT_PII_PATTERNS:
        out = pat.sub("[REDACTED]", out)
    return out
