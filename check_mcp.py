"""Check a running loopback MCP server using the official Python client."""

import asyncio
import json
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def verify():
    async with streamable_http_client("http://127.0.0.1:8765/mcp") as (read, write, _):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            print(init.serverInfo.name)
            tools = (await session.list_tools()).tools
            print([t.name for t in tools])
            assert all(t.annotations.readOnlyHint for t in tools)
            catalog = await session.call_tool("list_sources", {})
            sources = json.loads(catalog.content[0].text)
            print(len(sources), "catalog entries")
            result = await session.call_tool(
                "query", {"source": "naics", "params": {"naics": "333924"}}
            )
            print(result.content[0].text[:460])
            assert not result.isError and "333924" in result.content[0].text


if __name__ == "__main__":
    asyncio.run(verify())
