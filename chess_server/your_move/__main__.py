"""Run the chess server over stdio or Streamable HTTP."""

import argparse

from your_move.server import mcp


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m your_move", description=__doc__)
    parser.add_argument("--transport", choices=("stdio", "streamable-http"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address for Streamable HTTP")
    parser.add_argument("--port", type=int, default=8000, help="Port for Streamable HTTP")
    args = parser.parse_args()
    mcp.settings.host = args.host
    mcp.settings.port = args.port
    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
