"""Test MCP tools in-process: the official client talks to the server object directly, no subprocess."""

import pytest
from mcp import Client

from server.ops_server import mcp

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def test_lists_all_tools():
    async with Client(mcp) as client:
        names = {t.name for t in (await client.list_tools()).tools}
    assert names == {"search_runbooks", "get_service_status", "create_incident_note"}


async def test_search_finds_checkout_runbook():
    async with Client(mcp) as client:
        result = await client.call_tool("search_runbooks", {"query": "checkout 502"})
    assert result.structured_content["result"][0]["runbook"] == "checkout-502"


async def test_status_has_typed_output():
    async with Client(mcp) as client:
        result = await client.call_tool("get_service_status", {"service": "auth-service"})
    assert result.structured_content["status"] == "healthy"


async def test_bad_input_is_rejected_not_crashed():
    async with Client(mcp) as client:
        result = await client.call_tool("get_service_status", {"service": "../../etc/passwd"})
    assert result.is_error
    assert "lowercase" in result.content[0].text
