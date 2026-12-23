# Your Move MCP

Your Move MCP App exposes tools for playing a game of chess with an interactive board that renders in the chat. The server uses `python-chess` for move validation and persists games in MongoDB to ensure consistency.

## Build and run

From the repository root, run:

```sh
docker compose up --build
```

## Configuration Options

Without a `.env` file, the server defaults to `http://127.0.0.1:8000/mcp`

- [Claude Desktop](docs/claude-desktop.md) starts the server over stdio and shows the board with no tunnel.
- [Web hosts](docs/remote-access.md) such as claude.ai and ChatGPT need a tunnel to connect to localhost.
- [Try the tools without the board](docs/tools.md) walks through the MCP tools step by step.
- [Deploy to Azure](docs/azure.md) covers the one-time setup for the deploy workflow.

## Run the tests

From the repository root, run the chess server tests in a container built with the board:

```sh
docker compose run --rm --build test
```

## Develop

To work on the server or the board in VS Code dev containers, see [Develop in the VS Code dev containers](docs/vscode.md).

See the [roadmap](ROADMAP.md) and [Milestone 1 checklist](chess_server/MILESTONE_1.md) for project status.
