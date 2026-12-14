"""Tests run the real server in memory: no subprocess, no network, no API key.

    uv run pytest -q
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp import Client  # noqa: E402

from agent import LLMTurn, ToolCall, run_agent, to_llm_tools  # noqa: E402
from server import mcp  # noqa: E402


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_tools_are_listed_with_schemas_from_type_hints():
    async with Client(mcp) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
    assert set(tools) == {"get_order_status", "create_ticket"}
    schema = tools["get_order_status"].input_schema
    assert schema["properties"]["order_id"]["type"] == "string"
    assert schema["required"] == ["order_id"]
    assert "where their order is" in tools["get_order_status"].description  # docstring -> description
    assert set(tools["create_ticket"].input_schema["properties"]["priority"]["enum"]) == {"low", "normal", "high"}


@pytest.mark.anyio
async def test_get_order_status_returns_structured_content():
    async with Client(mcp) as client:
        result = await client.call_tool("get_order_status", {"order_id": "a-1042"})
    assert not result.is_error
    assert result.structured_content["status"] == "shipped"
    assert result.structured_content["order_id"] == "A-1042"


@pytest.mark.anyio
async def test_unknown_order_returns_a_helpful_error_not_a_crash():
    async with Client(mcp) as client:
        result = await client.call_tool("get_order_status", {"order_id": "Z-9"})
    assert result.is_error
    assert "check the ID" in result.content[0].text


@pytest.mark.anyio
async def test_create_ticket_validates_and_creates():
    async with Client(mcp) as client:
        bad = await client.call_tool("create_ticket", {"order_id": "A-1042", "issue": "x"})
        good = await client.call_tool("create_ticket", {"order_id": "A-1042", "issue": "Box arrived crushed", "priority": "high"})
    assert bad.is_error
    assert not good.is_error and good.structured_content["ticket_id"].startswith("T-")


@pytest.mark.anyio
async def test_agent_loop_with_a_scripted_llm():
    """The loop itself, with a fake LLM: pick a tool, get the result back, answer."""
    seen = []

    def fake_llm(history, tools):
        assert {t["name"] for t in tools} == {"get_order_status", "create_ticket"}
        outputs = [h for h in history if isinstance(h, dict) and h.get("type") == "function_call_output"]
        if not outputs:
            return LLMTurn(calls=[ToolCall("c1", "get_order_status", {"order_id": "A-1042"})], raw_output=[])
        seen.append(outputs[-1]["output"])
        return LLMTurn(text="Your order A-1042 has shipped and arrives on 2026-12-16.")

    answer = await run_agent("Where is A-1042?", mcp, llm_step=fake_llm, verbose=False)
    assert "shipped" in seen[0] and "2026-12-16" in answer


@pytest.mark.anyio
async def test_mcp_schemas_convert_to_llm_tools():
    async with Client(mcp) as client:
        llm_tools = to_llm_tools(await client.list_tools())
    assert all(t["type"] == "function" and t["parameters"]["type"] == "object" for t in llm_tools)
