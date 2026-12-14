"""Step 2 - THE SERVER: a support-desk MCP server with two focused tools.

Run it:
    uv run mcp dev server.py          # step 3: test it in the MCP Inspector
    uv run python server.py           # step 4: stdio (local, launched by a host)
    uv run python server.py --http    # step 4: Streamable HTTP on http://127.0.0.1:8000/mcp
"""
import json
import sys
import uuid
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

# 1. Create the server and give it a name.
mcp = MCPServer(
    "support-desk",
    instructions="Tools for a customer-support desk: look up orders and open support tickets.",
)

ORDERS: dict[str, dict] = json.loads((Path(__file__).parent / "data" / "orders.json").read_text())
TICKETS: dict[str, dict] = {}  # in memory for the demo; use a database in production


# Return types are Pydantic models, so clients also get a typed outputSchema
# and machine-readable `structured_content` - not just text.
class OrderStatus(BaseModel):
    order_id: str
    status: Literal["processing", "shipped", "delivered", "cancelled"]
    eta: str | None = Field(None, description="Expected delivery date, YYYY-MM-DD")
    carrier: str | None = None


class Ticket(BaseModel):
    ticket_id: str
    order_id: str
    issue: str
    priority: Literal["low", "normal", "high"]


# 2. A normal Python function + @mcp.tool() = an MCP tool.
#    Type hints  -> the input schema.
#    Docstring   -> the description the model reads to decide WHEN to call it.
#                   Write it like a prompt, not like a code comment.
@mcp.tool()
def get_order_status(
    order_id: Annotated[str, Field(description="Order ID, e.g. A-1042")],
) -> OrderStatus:
    """Look up an order's shipping status, expected delivery date and carrier.

    Use this whenever a customer asks where their order is, when it will arrive,
    or whether it has shipped. Requires the order ID (format A-1234).
    """
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        # Pro tip 3: return a clear error the model can act on - don't crash.
        raise ToolError(f"No order found with ID '{order_id}'. Ask the customer to check the ID (format A-1234).")
    return OrderStatus(order_id=order_id.strip().upper(), **order)


@mcp.tool()
def create_ticket(
    order_id: Annotated[str, Field(description="Order ID the issue is about, e.g. A-1042")],
    issue: Annotated[str, Field(description="One-sentence summary of the customer's problem")],
    priority: Literal["low", "normal", "high"] = "normal",
) -> Ticket:
    """Open a support ticket for a problem with an order (damaged, missing, wrong item, refund request).

    Use this only after you have confirmed the order exists with get_order_status.
    Use priority "high" for damaged or missing items, otherwise "normal".
    """
    oid = order_id.strip().upper()
    if oid not in ORDERS:
        raise ToolError(f"Cannot open a ticket: no order found with ID '{order_id}'.")
    if len(issue.strip()) < 5:
        raise ToolError("Describe the issue in at least a few words.")
    ticket = Ticket(ticket_id="T-" + uuid.uuid4().hex[:6].upper(), order_id=oid, issue=issue.strip(), priority=priority)
    TICKETS[ticket.ticket_id] = ticket.model_dump()
    return ticket


if __name__ == "__main__":
    # 4. Pick a transport: stdio for local hosts, Streamable HTTP for remote clients.
    if "--http" in sys.argv:
        mcp.run(transport="streamable-http", host="127.0.0.1", port=8000)
    else:
        mcp.run()  # stdio
