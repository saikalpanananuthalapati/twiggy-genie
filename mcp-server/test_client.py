
import asyncio
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    async with streamablehttp_client(
        "http://127.0.0.1:8001/mcp"
    ) as (read_stream, write_stream, get_session_id):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            result = await session.call_tool(
                "cancel_order",
                arguments={
                    "order_id": "ORD-D30109D8",
                    "token": "AcU5ZrVgpU-pMRYn8yhQjZcEfVsJLZtdidMMHn-OK1k"
                }
            )

            print("Track Order Result:")

            for content in result.content:
                if hasattr(content, "text"):
                    print(content.text)

asyncio.run(main())

