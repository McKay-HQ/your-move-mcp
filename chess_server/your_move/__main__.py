"""Run the chess server over the transport that TRANSPORT names: stdio by default, or streamable-http."""

import uvicorn

from your_move.server import http_app, mcp, settings


def main() -> None:
    if settings.transport == "stdio":
        mcp.run(transport="stdio")
        return
    # Served here rather than by mcp.run, so the app can be wrapped with the request size limit.
    uvicorn.run(http_app(), host=mcp.settings.host, port=mcp.settings.port, log_level=mcp.settings.log_level.lower())


if __name__ == "__main__":
    main()
