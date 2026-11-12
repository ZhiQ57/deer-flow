"""Read-side compatibility for DataAgent's historical SQL-stage task results."""

from __future__ import annotations

import json

from deerflow.subagents.status_contract import StructuredSubagentResult, read_subagent_result_metadata
from langchain_core.messages import ToolMessage


def read_legacy_sql_stage_error(message: ToolMessage) -> str | None:
    """Recognize exactly the local v1, failed SQL task-result envelope."""
    if message.name != "task" or not isinstance(message.content, str):
        return None
    try:
        payload = json.loads(message.content)
    except (TypeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict) or payload.get("version") != 1 or payload.get("ok") is not False:
        return None
    error_code = payload.get("error_code")
    if not isinstance(error_code, str) or not error_code.startswith("SQL_"):
        return None
    return error_code


def read_delegation_result_metadata(message: ToolMessage) -> StructuredSubagentResult | None:
    """Keep valid native metadata authoritative, then try the legacy envelope.

    This is the minimal host hook at extract_delegations' result-reading step.
    It does not change status interpretation for arbitrary tool JSON.
    """
    structured = read_subagent_result_metadata(message.additional_kwargs)
    if structured is not None:
        return structured
    error_code = read_legacy_sql_stage_error(message)
    return {"status": "failed", "error": error_code} if error_code is not None else None
