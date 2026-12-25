## Claude

Add the MCP server to claude.ai

1. From the left menu: **Plugins → Add → Add custom connector**
2. Enter the Server URL: `https://yourmove.mckayhq.com/mcp`
3. Set the sign-in method to **No sign-in**.
4. Enable the new connector.

## ChatGPT

Add the MCP server to chatgpt.com

1. From the left menu: **Plugins → Add → Add Custom MCP Server**
2. Enter the Server URL: `https://yourmove.mckayhq.com/mcp`
3. Set the sign-in method to **No Authentication**.
4. Enable the new connector.

## Play

1. In a new chat, ask for a game of chess and the board.
2. Play your move on the board. The board tells the model it is its turn. If the model does not answer, type "your move" in the chat.
3. In ChatGPT, a new game opens in focus mode. In claude.ai, it opens in the chat: choose **Focus mode** below the board to enlarge it. **Back to chat** returns to the chat.

## Tips

- When claude.ai asks to approve the board's message, choose **Allow once**. In testing, **Always allow** delayed later messages, and some failed or arrived twice. If you already chose it, removing and re-adding the connector may reset it.
- claude.ai limits how many app messages it accepts per hour. When it reports the limit, type "your move" in the chat instead.
- claude.ai caches the board by its URI. The server puts a hash of `board.html` in that URI, so a new board loads in a new chat after you remove and re-add the connector.
- In ChatGPT, the board posts your move without an approval prompt.
- If the chat app refuses the board's message, a **Send to model** button appears above the board.
