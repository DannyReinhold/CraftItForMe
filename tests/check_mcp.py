import asyncio
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.mcp_server import mcp


async def main():
    tools = await mcp.list_tools()
    print("MCP tools:", [tool.name for tool in tools])
    created = await mcp.call_tool("create_document", {"document_id": "mcp_demo"})
    print("create:", created)
    validated = await mcp.call_tool("validate_source", {"document_id": "mcp_demo"})
    print("validate:", validated)
    preview = await mcp.call_tool("preview_component", {"document_id": "mcp_demo", "component": "new_part"})
    data = json.loads(preview[0][0].text)
    print("preview:", data["ok"], data["data"]["solid_count"], len(data["data"]["vertices"]))


asyncio.run(main())
