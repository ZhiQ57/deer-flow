"""Host-side service ability contracts.

The DataAgent runtime implementation lives in the ``deerflow-data-agent``
extension. This package keeps only the configuration contract the Gateway's
manual SQL routes use and the generic adapter protocol.
"""

from .config import DataQueryServiceAbilityConfig
from .contracts import ServiceAbilityAdapter, ServiceState, StateMerger

__all__ = [
    "DataQueryServiceAbilityConfig",
    "ServiceAbilityAdapter",
    "ServiceState",
    "StateMerger",
]
