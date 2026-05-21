"""iwantfyi-composio -- Composio actions for the iwant.fyi demand-side protocol v1.0.

Reference implementation: https://iwant.fyi
Spec: https://iwant.fyi/protocol/v1
"""

from iwantfyi_composio.client import IwantClient
from iwantfyi_composio.errors import (
    IwantError,
    UnauthorizedError,
    RateLimitedError,
    ValidationError,
    NotFoundError,
)
from iwantfyi_composio.actions import (
    register_iwantfyi_actions,
    get_iwantfyi_action_definitions,
)

__version__ = "0.1.0"

__all__ = [
    "IwantClient",
    "IwantError",
    "UnauthorizedError",
    "RateLimitedError",
    "ValidationError",
    "NotFoundError",
    "register_iwantfyi_actions",
    "get_iwantfyi_action_definitions",
]
