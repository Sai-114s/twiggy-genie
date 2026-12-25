"""Async MCP Streamable HTTP client for Genie."""

import os
from typing import Any, Optional

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

MCP_URL = os.getenv("MCP_URL", "http://127.0.0.1:8000/mcp")


async def list_mcp_tools(token: str) -> list[dict[str, Any]]:
    """Connect to the MCP server with a Bearer token and return available tools."""
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(headers=headers, timeout=30.0) as http_client:
        async with streamable_http_client(MCP_URL, http_client=http_client) as (
            read_stream,
            write_stream,
        ):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.list_tools()
                return [
                    {
                        "name": tool.name,
                        "description": tool.description or "",
                        "inputSchema": tool.input_schema,
                    }
                    for tool in result.tools
                ]


async def call_mcp_tool(
    token: str,
    tool_name: str,
    arguments: Optional[dict[str, Any]] = None,
) -> Any:
    """Connect to the MCP server with a Bearer token and invoke a single tool."""
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(headers=headers, timeout=30.0) as http_client:
        async with streamable_http_client(MCP_URL, http_client=http_client) as (
            read_stream,
            write_stream,
        ):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments or {})
                if result.is_error:
                    err_text = " ".join(
                        getattr(c, "text", str(c)) for c in (result.content or [])
                    )
                    raise RuntimeError(f"MCP tool '{tool_name}' failed: {err_text}")
                if result.structured_content is not None:
                    return result.structured_content
                return [getattr(c, "text", str(c)) for c in (result.content or [])]
