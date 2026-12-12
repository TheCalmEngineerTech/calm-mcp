"""A tiny MCP client: launch the server, see what it offers, call a tool.

This is what Claude Desktop, VS Code or any agent does under the hood.

    python -m client.use_server
"""

import asyncio
import sys

from mcp import Client
from mcp.client.stdio import StdioServerParameters


async def main() -> None:
    server = StdioServerParameters(command=sys.executable, args=["-m", "server.ops_server"])
    async with Client(server) as client:
        print("connected, protocol", client.protocol_version)

        tools = await client.list_tools()
        print("\ntools the server offers:")
        for tool in tools.tools:
            print(f"  - {tool.name}: {tool.description.splitlines()[0]}")

        result = await client.call_tool("search_runbooks", {"query": "checkout 502 bad gateway"})
        print("\nsearch_runbooks ->", result.structured_content)

        status = await client.call_tool("get_service_status", {"service": "checkout-api"})
        print("get_service_status ->", status.structured_content)

        bad = await client.call_tool("get_service_status", {"service": "../../etc"})
        print("bad input ->", "isError =", bad.is_error, "|", bad.content[0].text)

        page = await client.read_resource("runbook://checkout-502")
        print("\nrunbook://checkout-502 ->", page.contents[0].text.splitlines()[0])


if __name__ == "__main__":
    asyncio.run(main())
