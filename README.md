# Your Move MCP

MCP App for playing a game of chess with an AI assistant directly in the chat with an interactive board.

Tested in ChatGPT and Claude.

## Quickstart

Add a custom plugin to the AI assistant:
- `https://your-move.gentlemushroom-a295dd20.eastus.azurecontainerapps.io/mcp`
- No Authentication

[Claude/ChatGPT](docs/web-hosts.md) configuration guide

## Build and Run Locally

From the repository root, run:

```sh
docker compose up --build
```

## Configuration Options

The server defaults to `http://127.0.0.1:8000/mcp` unless `.env` defines a `PUBLIC_HOST`

- [Claude Desktop](docs/claude-desktop.md) starts the server over stdio.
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
