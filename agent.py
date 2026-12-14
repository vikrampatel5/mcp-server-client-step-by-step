"""Step 5, continued - THE LOOP: client + LLM = agent.

    list_tools -> give the schemas to the LLM -> the LLM picks a tool
    -> client.call_tool -> the result goes back to the LLM -> repeat until it answers.

    export OPENAI_API_KEY=sk-...
    uv run python agent.py "Where is my order A-1042? It also arrived damaged."
    uv run python agent.py --url http://127.0.0.1:8000/mcp "Has A-1044 been delivered?"
"""
import argparse
import asyncio
import json
import os
from dataclasses import dataclass, field

from mcp import Client

from client import result_text, server_target

MODEL = os.getenv("LLM_MODEL", "gpt-5.6-terra")
INSTRUCTIONS = (
    "You are a friendly customer-support agent. Use the tools to look things up; never guess order details. "
    "If a tool returns an error, read it and recover (for example, ask the customer for a valid order ID)."
)
MAX_STEPS = 8


def to_llm_tools(mcp_tools) -> list[dict]:
    """MCP tool schemas -> OpenAI function-tool format. Name, description and JSON schema map 1:1."""
    return [
        {"type": "function", "name": t.name, "description": t.description or "", "parameters": t.input_schema}
        for t in mcp_tools.tools
    ]


@dataclass
class ToolCall:
    call_id: str
    name: str
    arguments: dict


@dataclass
class LLMTurn:
    text: str = ""
    calls: list[ToolCall] = field(default_factory=list)
    raw_output: list = field(default_factory=list)  # items to append back into the conversation


def openai_step(history: list, tools: list[dict]) -> LLMTurn:
    from openai import OpenAI

    resp = OpenAI().responses.create(model=MODEL, instructions=INSTRUCTIONS, input=history, tools=tools)
    calls = [
        ToolCall(o.call_id, o.name, json.loads(o.arguments or "{}")) for o in resp.output if o.type == "function_call"
    ]
    return LLMTurn(text=resp.output_text, calls=calls, raw_output=list(resp.output))


async def run_agent(question: str, target, llm_step=openai_step, verbose: bool = True) -> str:
    async with Client(target) as client:
        tools = to_llm_tools(await client.list_tools())             # 1. list tools
        history: list = [{"role": "user", "content": question}]
        for _ in range(MAX_STEPS):
            turn = llm_step(history, tools)                         # 2. the model decides
            if not turn.calls:
                return turn.text                                    # 5. done: final answer
            history.extend(turn.raw_output)
            for call in turn.calls:
                result = await client.call_tool(call.name, call.arguments)  # 3. call the tool
                output = ("ERROR: " if result.is_error else "") + result_text(result)
                if verbose:
                    print(f"  ⚙ {call.name}({call.arguments}) -> {output}")
                history.append({"type": "function_call_output", "call_id": call.call_id, "output": output})  # 4. result back
        return "Stopped after too many steps."


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("question")
    p.add_argument("--url", help="Streamable HTTP endpoint; default launches server.py over stdio")
    a = p.parse_args()
    print("\n" + asyncio.run(run_agent(a.question, server_target(a.url))))
