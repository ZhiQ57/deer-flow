"""Explicit host boundary for the historical snapshot-based SQL stage.

Gateway SQL execution currently uses a flow-based contract. A caller must
provide a validator for this snapshot contract instead of treating the two
request types as interchangeable.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class SqlSnapshotValidationRequest:
    """SQL and retrieval evidence bound to the approved query snapshot."""

    sql: str
    retrieval: Mapping[str, Any]
    snapshot_id: str


class SqlSnapshotValidator(Protocol):
    """Revalidate a child Agent's SQL using trusted snapshot evidence."""

    def validate(self, request: SqlSnapshotValidationRequest) -> Mapping[str, Any]:
        """Return validity, SQL digest and the snapshot validation digest."""
        ...
