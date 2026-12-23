"""Run the chess server over the transport that TRANSPORT names: stdio by default, or streamable-http."""

from your_move.server import mcp, settings


def main() -> None:
    mcp.run(transport=settings.transport)


if __name__ == "__main__":
    main()
