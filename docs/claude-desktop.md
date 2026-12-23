# Play on the board in Claude Desktop

Claude Desktop can start the server itself over stdio and show the board in the chat, with no tunnel. Each server it starts is a container that stores games in the Compose MongoDB, so start Compose first with `docker compose up --build` from the repository root and keep it running. That also rebuilds the image after you pull changes.

## Add the server

In Claude Desktop, open **Settings → Developer → Edit Config** to find `claude_desktop_config.json`. If there is no Developer section, turn on developer mode under **Help → Troubleshooting** in the app menu. Add the `your-move` entry inside `mcpServers` and leave the file's other settings alone:

```json
{
  "mcpServers": {
    "your-move": {
      "command": "docker",
      "args": ["run", "--rm", "-i", "--network", "your-move-mcp_default",
               "-e", "MONGODB_URI=mongodb://mongo:27017/your_move", "your-move-mcp"]
    }
  }
}
```

Then quit Desktop from the system tray or menu bar and reopen it, because closing the window leaves it running with the old configuration. Ask Claude to start a game and show the board.

Desktop launches the server and exchanges MCP messages on its standard streams. Keep `-i` so Docker leaves stdin open. `--network` joins the Compose network so the server can reach MongoDB, and `-e` passes the database address, because hosts pass only a few environment variables to the servers they start. Other stdio hosts can use the same command and arguments in their own format.

Desktop may start more than one server process: it sends the model's tool calls to one and the board's to another. They share games through MongoDB, so the board stays in sync.

## Custom connectors need a tunnel

Adding the server under **Settings → Connectors** as a custom connector is different: Anthropic's servers make that connection, so they cannot reach your machine. Use the config file entry above, or put the server behind a tunnel as described in [Reach the server from a web host](remote-access.md).
