"""Human-input metadata extension for correlating intent approval flows.

The host's common response validation remains authoritative. Only the optional
``flow_id`` projection belongs to DataAgent; approval matching still checks the
request, flow and tool-call identities in the business middleware.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import NotRequired, cast

from deerflow.agents.human_input import (
    HUMAN_INPUT_RESPONSE_KEY,
)
from deerflow.agents.human_input import (
    HumanInputOptionResponse as _HumanInputOptionResponse,
)
from deerflow.agents.human_input import (
    HumanInputTextResponse as _HumanInputTextResponse,
)
from deerflow.agents.human_input import (
    read_human_input_response as _read_human_input_response,
)


class HumanInputTextResponse(_HumanInputTextResponse):
    flow_id: NotRequired[str]


class HumanInputOptionResponse(_HumanInputOptionResponse):
    flow_id: NotRequired[str]


HumanInputResponse = HumanInputTextResponse | HumanInputOptionResponse


def read_human_input_response(additional_kwargs: Mapping[str, object] | None) -> HumanInputResponse | None:
    """Validate with the host, preserving a nonblank flow ID verbatim.

    Call this reader from DataAgent approval consumers. A host that projects
    human-input metadata before handing it to an extension must also preserve
    the extra key there; importing this module does not change host readers.
    """
    response = _read_human_input_response(additional_kwargs)
    if response is None:
        return None
    projected = dict(response)
    raw = additional_kwargs.get(HUMAN_INPUT_RESPONSE_KEY) if additional_kwargs else None
    flow_id = raw.get("flow_id") if isinstance(raw, Mapping) else None
    if isinstance(flow_id, str) and flow_id.strip():
        projected["flow_id"] = flow_id
    return cast(HumanInputResponse, projected)
