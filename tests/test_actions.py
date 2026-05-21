"""Tests for the Composio action registration layer."""

import json
import pytest
import httpx
import respx
from pydantic import BaseModel

from iwantfyi_composio.actions import (
    get_iwantfyi_action_definitions,
    register_iwantfyi_actions,
    CreateWantInput,
    RecordOutcomeInput,
    EmptyInput,
)
from iwantfyi_composio.client import IwantClient


def _mcp_result(payload):
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {"content": [{"type": "text", "text": json.dumps(payload)}]},
    }


class TestActionDefinitions:
    def test_returns_seven_actions(self):
        defs = get_iwantfyi_action_definitions(api_key="iwant_ak_test")
        names = [d["name"] for d in defs]
        assert "IWANTFYI_CREATE_WANT" in names
        assert "IWANTFYI_SEARCH" in names
        assert "IWANTFYI_GET_WANT" in names
        assert "IWANTFYI_RECORD_OUTCOME" in names
        assert "IWANTFYI_LIST_VERTICALS" in names
        assert "IWANTFYI_LIST_CONSTRAINTS" in names
        assert "IWANTFYI_HEALTH" in names
        assert len(defs) == 7

    def test_each_action_has_required_keys(self):
        defs = get_iwantfyi_action_definitions(api_key="iwant_ak_test")
        for d in defs:
            assert "name" in d
            assert "display_name" in d
            assert "description" in d
            assert "input_model" in d
            assert "func" in d
            assert d["name"].startswith("IWANTFYI_")
            assert d["name"].isupper()
            # input_model is a Pydantic BaseModel subclass
            assert issubclass(d["input_model"], BaseModel)
            assert callable(d["func"])

    def test_create_want_input_model_required_fields(self):
        fields = CreateWantInput.model_fields
        assert "title" in fields
        assert "price_cents" in fields
        assert fields["title"].is_required()
        assert fields["price_cents"].is_required()

    def test_record_outcome_input_model_required_fields(self):
        fields = RecordOutcomeInput.model_fields
        assert "want_id" in fields
        assert "match_id" in fields
        assert "event" in fields

    @respx.mock
    def test_create_want_action_invokes_client(self):
        respx.post("https://iwant.fyi/api/mcp").mock(
            return_value=httpx.Response(
                200,
                json=_mcp_result(
                    {
                        "protocol_version": "1.0",
                        "want": {"id": "w1", "title": "x", "price_cents": 100},
                        "matches": {"matches": [], "match_count": 0},
                    }
                ),
            )
        )
        defs = get_iwantfyi_action_definitions(api_key="iwant_ak_test")
        create_want = next(d for d in defs if d["name"] == "IWANTFYI_CREATE_WANT")
        result = create_want["func"](title="torque wrench", price_cents=15000)
        assert result["want"]["id"] == "w1"

    @respx.mock
    def test_health_action_invokes_client(self):
        respx.post("https://iwant.fyi/api/mcp").mock(
            return_value=httpx.Response(
                200,
                json=_mcp_result(
                    {
                        "protocol_version": "1.0",
                        "server": "ref",
                        "version": "0.21",
                        "status": "healthy",
                    }
                ),
            )
        )
        defs = get_iwantfyi_action_definitions(api_key="iwant_ak_test")
        health = next(d for d in defs if d["name"] == "IWANTFYI_HEALTH")
        result = health["func"]()
        assert result["status"] == "healthy"

    def test_reuses_provided_client(self):
        client = IwantClient(api_key="iwant_ak_test")
        defs = get_iwantfyi_action_definitions(api_key="iwant_ak_test", client=client)
        assert len(defs) == 7
        client.close()


class TestRegisterActions:
    def test_register_attaches_to_toolset_with_register_tools(self):
        class FakeToolSet:
            def __init__(self):
                self.registered = None

            def register_tools(self, tools):
                self.registered = tools

        ts = FakeToolSet()
        count = register_iwantfyi_actions(ts, api_key="iwant_ak_test")
        assert count == 7
        assert ts.registered is not None
        assert len(ts.registered) == 7

    def test_register_falls_back_to_per_action_create(self):
        class FakeToolSet:
            def __init__(self):
                self.created = []

            def create_tool(self, func, name, description, input_model):
                self.created.append((name, func, input_model))

        ts = FakeToolSet()
        count = register_iwantfyi_actions(ts, api_key="iwant_ak_test")
        assert count == 7
        assert len(ts.created) == 7
        names = [c[0] for c in ts.created]
        assert "IWANTFYI_CREATE_WANT" in names

    def test_register_attribute_fallback_for_unfamiliar_toolset(self):
        class FakeToolSet:
            pass

        ts = FakeToolSet()
        count = register_iwantfyi_actions(ts, api_key="iwant_ak_test")
        assert count == 7
        # Falls back to setattr
        assert hasattr(ts, "iwantfyi_create_want")
        assert callable(getattr(ts, "iwantfyi_create_want"))
