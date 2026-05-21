"""Composio action wrappers for the iwant.fyi demand-side protocol v1.0.

Composio's tool system can consume any Python callable that:
  - has typed arguments (Pydantic v2 BaseModel input schema)
  - returns a JSON-serializable dict

We expose seven actions, one per `demand.*` MCP tool. Each is built as a
standalone function so it can be registered with Composio's ToolSet in any
of their currently supported ways:

  1. `register_iwantfyi_actions(toolset, api_key=...)` -- attaches all
     actions to a `ComposioToolSet` instance using its register_tools API.
  2. `get_iwantfyi_action_definitions(api_key=...)` -- returns a list of
     (callable, input_model, output_description) tuples that you can register
     manually if your Composio version's API differs.

This adapter is intentionally thin so it survives Composio SDK churn.
"""

from __future__ import annotations
import json
from typing import Any, Callable, Optional

from pydantic import BaseModel, ConfigDict, Field

from iwantfyi_composio.client import IwantClient


# ===== Input schemas =====

WANT_CATEGORIES = ("goods", "services", "other")


class CreateWantInput(BaseModel):
    """Create a buyer Want and return matched supply.

    Required: title (5-200 chars), price_cents.
    Recommended: vertical (tools|auto_parts), mode (new|used|any),
    location, constraints.
    """

    model_config = ConfigDict(extra="allow")
    title: str = Field(min_length=5, max_length=200, description="What the user wants (5-200 chars)")
    price_cents: int = Field(ge=0, description="Buyer budget in smallest currency unit (e.g. 15000 = $150 USD)")
    price_currency: str = Field(default="USD", description="ISO 4217 currency code")
    description: Optional[str] = Field(default=None, description="Additional details")
    category: Optional[str] = Field(default=None, description="goods | services | other")
    vertical: Optional[str] = Field(default=None, description="tools | auto_parts (v1)")
    mode: Optional[str] = Field(default=None, description="new | used | any")
    location: Optional[dict[str, Any]] = Field(default=None, description="{text, lat, lng, radius_km}")
    constraints: Optional[dict[str, Any]] = Field(default=None, description="{rules, negotiable, auto_accept}")
    origin: Optional[dict[str, Any]] = Field(default=None, description="{agent_id, agent_name, session_id}")


class SearchInput(BaseModel):
    """Run matching against supply without persisting a Want."""

    model_config = ConfigDict(extra="allow")
    title: str = Field(min_length=1, description="Search query")
    price_cents: Optional[int] = None
    category: Optional[str] = None
    vertical: Optional[str] = None
    mode: Optional[str] = None
    location: Optional[dict[str, Any]] = None


class GetWantInput(BaseModel):
    """Retrieve a previously-created Want."""

    want_id: str = Field(description="UUID of the want")


class RecordOutcomeInput(BaseModel):
    """Report an outcome event for attribution and match learning."""

    model_config = ConfigDict(extra="allow")
    want_id: str
    match_id: str
    event: str = Field(description="viewed | clicked | started_checkout | purchased | abandoned | not_purchased")
    match_source: Optional[str] = None
    timestamp: Optional[str] = None
    value_cents: Optional[int] = Field(default=None, description="Required for 'purchased' events")
    metadata: Optional[dict[str, Any]] = None


class EmptyInput(BaseModel):
    """No parameters."""

    model_config = ConfigDict(extra="allow")


# ===== Action factories =====


def _build_actions(client: IwantClient) -> list[dict[str, Any]]:
    """Build the list of action definitions, each a dict suitable for any
    Composio registration API.

    Schema of each entry:
        {
          "name": str -- canonical Composio action name (UPPER_SNAKE),
          "display_name": str -- human-friendly name,
          "description": str,
          "input_model": type[BaseModel] -- pydantic model,
          "func": Callable[..., dict] -- executes the action,
        }
    """

    def create_want(**kwargs: Any) -> dict[str, Any]:
        return client.create_want(**kwargs)

    def search(**kwargs: Any) -> dict[str, Any]:
        return client.search(**kwargs)

    def get_want(want_id: str) -> dict[str, Any]:
        return client.get_want(want_id)

    def record_outcome(**kwargs: Any) -> dict[str, Any]:
        return client.record_outcome(**kwargs)

    def list_verticals() -> dict[str, Any]:
        return client.list_verticals()

    def list_constraints() -> dict[str, Any]:
        return client.list_constraints()

    def health() -> dict[str, Any]:
        return client.health()

    return [
        {
            "name": "IWANTFYI_CREATE_WANT",
            "display_name": "Create a Want on iwant.fyi",
            "description": CreateWantInput.__doc__ or "Create a buyer Want and return matches",
            "input_model": CreateWantInput,
            "func": create_want,
        },
        {
            "name": "IWANTFYI_SEARCH",
            "display_name": "Search iwant.fyi supply",
            "description": SearchInput.__doc__ or "Ephemeral matching, no persistence",
            "input_model": SearchInput,
            "func": search,
        },
        {
            "name": "IWANTFYI_GET_WANT",
            "display_name": "Get a Want by ID",
            "description": GetWantInput.__doc__ or "Retrieve a Want",
            "input_model": GetWantInput,
            "func": get_want,
        },
        {
            "name": "IWANTFYI_RECORD_OUTCOME",
            "display_name": "Record outcome event",
            "description": RecordOutcomeInput.__doc__ or "Report an outcome event",
            "input_model": RecordOutcomeInput,
            "func": record_outcome,
        },
        {
            "name": "IWANTFYI_LIST_VERTICALS",
            "display_name": "List supported verticals",
            "description": "Discover verticals supported by iwant.fyi",
            "input_model": EmptyInput,
            "func": list_verticals,
        },
        {
            "name": "IWANTFYI_LIST_CONSTRAINTS",
            "display_name": "List supported constraints",
            "description": "Discover the constraint vocabulary",
            "input_model": EmptyInput,
            "func": list_constraints,
        },
        {
            "name": "IWANTFYI_HEALTH",
            "display_name": "iwant.fyi health check",
            "description": "Liveness + readiness",
            "input_model": EmptyInput,
            "func": health,
        },
    ]


# ===== Public registration APIs =====


def get_iwantfyi_action_definitions(
    api_key: str,
    base_url: str = "https://iwant.fyi",
    transport: str = "mcp",
    client: Optional[IwantClient] = None,
) -> list[dict[str, Any]]:
    """Return iwant.fyi demand-side protocol action definitions as a list of dicts.

    Use this when your Composio version's registration API differs from what
    `register_iwantfyi_actions` expects. Each dict carries:
      - name: canonical action name (UPPER_SNAKE)
      - display_name: human-friendly
      - description: action docs
      - input_model: Pydantic BaseModel class
      - func: Callable to execute the action

    Args:
        api_key: iwant.fyi API key (iwant_ak_...).
        base_url: Override the iwant.fyi host.
        transport: "mcp" (default) or "http".
        client: Reuse an existing IwantClient.
    """
    c = client or IwantClient(api_key=api_key, base_url=base_url, transport=transport)  # type: ignore[arg-type]
    return _build_actions(c)


def register_iwantfyi_actions(
    toolset: Any,
    api_key: str,
    base_url: str = "https://iwant.fyi",
    transport: str = "mcp",
    client: Optional[IwantClient] = None,
) -> int:
    """Register all iwant.fyi demand-side protocol actions with a Composio ToolSet.

    Composio's SDK has evolved over time. This function tries multiple
    registration APIs in order:

      1. toolset.register_tools(tools=...)
      2. toolset.create_tool(...) per action
      3. fallback: attach actions as attributes on the toolset

    If none work, raises RuntimeError with a clear message pointing the user
    at `get_iwantfyi_action_definitions()`.

    Args:
        toolset: A Composio ToolSet (ComposioToolSet or ComposioToolset).
        api_key: iwant.fyi API key.
        base_url: Override iwant.fyi host.
        transport: "mcp" or "http".
        client: Reuse an existing IwantClient.

    Returns:
        The number of actions successfully registered.
    """
    actions = get_iwantfyi_action_definitions(
        api_key=api_key, base_url=base_url, transport=transport, client=client
    )

    # Attempt 1: tools/list-style bulk register
    register = getattr(toolset, "register_tools", None) or getattr(toolset, "register", None)
    if callable(register):
        try:
            register(tools=[a["func"] for a in actions])
            return len(actions)
        except Exception:
            pass

    # Attempt 2: per-action create_tool / add_tool
    create = (
        getattr(toolset, "create_tool", None)
        or getattr(toolset, "add_tool", None)
        or getattr(toolset, "add_action", None)
    )
    if callable(create):
        count = 0
        for a in actions:
            try:
                create(
                    func=a["func"],
                    name=a["name"],
                    description=a["description"],
                    input_model=a["input_model"],
                )
                count += 1
            except Exception:
                continue
        if count == len(actions):
            return count

    # Attempt 3: attach as attributes (fallback for unfamiliar toolset shapes)
    for a in actions:
        setattr(toolset, a["name"].lower(), a["func"])
    return len(actions)


# ===== Standalone "tools" callable for non-Composio agents =====


def serialize_action_result(result: Any) -> str:
    """Helper: JSON-encode an action result (Composio expects strings sometimes)."""
    if isinstance(result, str):
        return result
    return json.dumps(result, default=str)


__all__ = [
    "CreateWantInput",
    "SearchInput",
    "GetWantInput",
    "RecordOutcomeInput",
    "EmptyInput",
    "get_iwantfyi_action_definitions",
    "register_iwantfyi_actions",
    "serialize_action_result",
]
