"""Step 5 - THE CLIENT: connect to the server, list its tools, call one.

    uv run python client.py                               # launches server.py over stdio
    uv run python client.py --url http://127.0.0.1:8000/mcp   # connects over Streamable HTTP
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

HERE = Path(__file__).parent


def server_target(url: str | None):
    """A URL means Streamable HTTP; otherwise start server.py as a subprocess (stdio)."""
    if url:
        return url
    return StdioServerParameters(command=sys.executable, args=[str(HERE / "server.py")])


def result_text(result) -> str:
    """Prefer structured output; fall back to the text content blocks."""
    if result.structured_content is not None:
        return json.dumps(result.structured_content)
    return "\n".join(block.text for block in result.content if getattr(block, "type", "") == "text")


async def main(url: str | None, order_id: str) -> None:
    async with Client(server_target(url)) as client:
        print(f"connected · protocol {client.protocol_version}\n")

        tools = await client.list_tools()
        for tool in tools.tools:
            print(f"- {tool.name}: {tool.description.splitlines()[0]}")
            print(f"  input: {json.dumps(tool.input_schema.get('properties', {}))}")

        print(f"\ncall_tool('get_order_status', {{'order_id': '{order_id}'}})")
        result = await client.call_tool("get_order_status", {"order_id": order_id})
        print(("ERROR: " if result.is_error else "") + result_text(result))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--url", help="Streamable HTTP endpoint, e.g. http://127.0.0.1:8000/mcp")
    p.add_argument("--order", default="A-1042")
    a = p.parse_args()
    asyncio.run(main(a.url, a.order))
