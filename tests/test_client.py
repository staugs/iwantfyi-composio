"""Unit tests for IwantClient (Composio package) using respx."""

import json
import pytest
import httpx
import respx

from iwantfyi_composio.client import IwantClient
from iwantfyi_composio.errors import (
    IwantError,
    UnauthorizedError,
    ValidationError,
)


def _mcp_result(payload):
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {"content": [{"type": "text", "text": json.dumps(payload)}]},
    }


def _mcp_error(code, message):
    return {"jsonrpc": "2.0", "id": 1, "error": {"code": code, "message": message}}


@pytest.fixture
def client():
    c = IwantClient(api_key="iwant_ak_test", base_url="https://iwant.fyi")
    yield c
    c.close()


def test_requires_api_key():
    with pytest.raises(IwantError):
        IwantClient(api_key="")


def test_trims_trailing_slash():
    c = IwantClient(api_key="k", base_url="https://example.com/")
    assert c.base_url == "https://example.com"
    c.close()


@respx.mock
def test_create_want_works(client):
    route = respx.post("https://iwant.fyi/api/mcp").mock(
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
    r = client.create_want(title="torque wrench", price_cents=15000)
    assert r["want"]["id"] == "w1"
    assert route.called


@respx.mock
def test_unauthorized_error(client):
    respx.post("https://iwant.fyi/api/mcp").mock(
        return_value=httpx.Response(200, json=_mcp_error(-32000, "no key"))
    )
    with pytest.raises(UnauthorizedError):
        client.create_want(title="x", price_cents=1)


@respx.mock
def test_validation_error_inner(client):
    respx.post("https://iwant.fyi/api/mcp").mock(
        return_value=httpx.Response(
            200, json=_mcp_result({"error": "invalid"})
        )
    )
    with pytest.raises(ValidationError):
        client.create_want(title="x", price_cents=1)


@respx.mock
def test_record_outcome(client):
    respx.post("https://iwant.fyi/api/mcp").mock(
        return_value=httpx.Response(
            200, json=_mcp_result({"received": True, "outcome_id": "o1"})
        )
    )
    r = client.record_outcome(want_id="w1", match_id="m1", event="viewed")
    assert r["received"] is True
