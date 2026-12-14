# Build MCP, Step by Step: Server + Client + Agent Loop

The reference code for the **TheVectorForge** reel *"Let's build MCP step by step"*.
A real MCP server with two focused tools, a client that talks to it over **stdio** or
**Streamable HTTP**, and the **agent loop** that lets an LLM call your code.

📘 **New here? Read the [step-by-step PDF guide](docs/mcp-step-by-step-guide.pdf)** (pairs with this code).

```
HOST (Claude, Cursor, your app)
 └── CLIENT ──(stdio or Streamable HTTP)──► SERVER: support-desk
                                             ├── get_order_status(order_id)
                                             └── create_ticket(order_id, issue, priority)
```

Built on the official MCP Python SDK v2 (`mcp>=2.3`) and the **2026-07-28** MCP specification
(stateless requests: no session, no handshake).

| Step | What | File |
|---|---|---|
| 1. Install | `uv add "mcp[cli]"` | [`pyproject.toml`](pyproject.toml) |
| 2. Server | `MCPServer` + `@mcp.tool()`: type hints → input schema, docstring → description | [`server.py`](server.py) |
| 3. Test | `uv run mcp dev server.py` opens the MCP Inspector | |
| 4. Transport | stdio (local) or Streamable HTTP (remote, `POST /mcp`) | [`server.py`](server.py) |
| 5. Client | `Client(...)` → `list_tools()` → `call_tool()` | [`client.py`](client.py) |
| 5+. Agent loop | tool schemas → LLM picks a tool → call it → result back → answer | [`agent.py`](agent.py) |
| Tips | few focused tools, clear names, `ToolError` instead of crashing | [`server.py`](server.py) |

---

## Quick start

**You need:** Python 3.10+ and [uv](https://docs.astral.sh/uv/). An OpenAI API key only for `agent.py`.

```bash
git clone https://github.com/vikrampatel5/mcp-server-client-step-by-step.git
cd mcp-server-client-step-by-step
uv sync

# Step 3: poke your tools in the MCP Inspector (opens in the browser; needs Node.js for npx)
uv run mcp dev server.py

# Step 5: the client launches server.py over stdio, lists tools and calls one
uv run python client.py
uv run python client.py --order Z-1        # see a clean tool error, not a crash
```

Output:

```
connected · protocol 2026-07-28

- get_order_status: Look up an order's shipping status, expected delivery date and carrier.
  input: {"order_id": {"description": "Order ID, e.g. A-1042", "title": "Order Id", "type": "string"}}
- create_ticket: Open a support ticket for a problem with an order (damaged, missing, wrong item, refund request).
  ...
call_tool('get_order_status', {'order_id': 'A-1042'})
{"order_id": "A-1042", "status": "shipped", "eta": "2026-12-16", "carrier": "BlueDart"}
```

### Over Streamable HTTP (step 4)

```bash
uv run python server.py --http                              # terminal 1: http://127.0.0.1:8000/mcp
uv run python client.py --url http://127.0.0.1:8000/mcp     # terminal 2
```

### The agent loop

```bash
export OPENAI_API_KEY=sk-...          # Windows: set OPENAI_API_KEY=sk-...
uv run python agent.py "Where is my order A-1042? Also, the box arrived damaged."
```

```
  ⚙ get_order_status({'order_id': 'A-1042'}) -> {"order_id": "A-1042", "status": "shipped", ...}
  ⚙ create_ticket({'order_id': 'A-1042', 'issue': 'Box arrived damaged', 'priority': 'high'}) -> {"ticket_id": "T-3F9A1C", ...}

Your order A-1042 has shipped with BlueDart and should arrive on 16 December. I've opened ticket T-3F9A1C ...
```

The model is read from `LLM_MODEL` (default `gpt-5.6-terra`). The exact wording of the answer depends on the model.

## Use it from Claude Desktop, Cursor or VS Code

Any MCP host can launch this server. For Claude Desktop, add this to `claude_desktop_config.json`
(see [`claude_desktop_config.example.json`](claude_desktop_config.example.json)), using the absolute path to this folder:

```json
{
  "mcpServers": {
    "support-desk": {
      "command": "uv",
      "args": ["--directory", "/ABSOLUTE/PATH/TO/mcp-server-client-step-by-step", "run", "server.py"]
    }
  }
}
```

Restart the app and ask: *"Where is order A-1042?"*

## How the server works

```python
mcp = MCPServer("support-desk")

@mcp.tool()
def get_order_status(order_id: Annotated[str, Field(description="Order ID, e.g. A-1042")]) -> OrderStatus:
    """Look up an order's shipping status, expected delivery date and carrier.

    Use this whenever a customer asks where their order is, when it will arrive,
    or whether it has shipped. Requires the order ID (format A-1234).
    """
```

- **Type hints become the input schema.** `order_id: str` becomes `{"type": "string"}`, and `Literal[...]` becomes an `enum`.
- **The docstring becomes the description.** The model reads it to decide *when* to call the tool, so write it like a prompt: what it does, when to use it, what it needs.
- **The return type becomes the output schema.** Returning a Pydantic model gives clients `structured_content` they can parse, not just text.
- **Errors are results, not crashes.** `raise ToolError("No order found ... ask the customer to check the ID")` comes back as `is_error=True` with a message the model can act on. Any other exception is reported as a generic failure and its details are hidden.

## Tests

```bash
uv run pytest -q
```

The tests run the real server **in memory** (`Client(mcp)`): no subprocess, network or API key. They cover
the schemas, structured output, error handling, and the agent loop with a scripted LLM.

## Notes

- **Stateless means scalable.** Under the 2026-07-28 spec, every request carries its own protocol version and
  identity, so you can run many copies behind a plain load balancer. App state, like the demo's `TICKETS` dict,
  must then live in a shared database, not in process memory.
- **Remote servers need auth.** Before exposing `--http` beyond localhost, add OAuth (the SDK supports it) and
  keep the default Origin checks on.
- The orders are fictional sample data.

## Project layout

```
server.py        step 2 + 4: the MCP server (tools, transports)
client.py        step 5: connect, list_tools, call_tool
agent.py         step 5: the LLM tool-calling loop
data/orders.json sample orders
tests/           in-memory tests
docs/            the PDF guide
```

## License

MIT. Use it, fork it, ship it.

---

Made by **Vikram Patel** for **TheVectorForge** on Instagram. Follow for more step-by-step engineering explainers. ⭐ Star the repo if it helped!
