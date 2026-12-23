# Reach the server from a web host

Web hosts such as claude.ai and ChatGPT connect from their own servers, so they cannot reach `127.0.0.1`. To try one against your local server, put it behind an HTTPS tunnel of your choice. This is optional: Claude Desktop can run the server locally with no tunnel, as [Play on the board in Claude Desktop](claude-desktop.md) describes.

## Set the public host

The server accepts requests only for local hostnames unless you name the public one. Copy `.env.example` to `.env` in the repository root and set `PUBLIC_HOST` to the tunnel's hostname alone, with no scheme, port, or path:

```sh
PUBLIC_HOST=your-domain.example
```

Start the server with `docker compose up --build`, then point the tunnel at `http://127.0.0.1:8000`. The MCP URL to register in a host is `https://PUBLIC_HOST/mcp`. A request for any other hostname gets `421 Misdirected Request`.

Games are shared by game ID, and anyone who knows a game's ID can play it. Anyone with the tunnel URL can reach the server, so stop the tunnel when you finish testing.

## Example: ngrok

Install the [ngrok agent](https://ngrok.com/download) on the Docker host, configure your authtoken, and copy your assigned HTTPS domain from the ngrok dashboard into `PUBLIC_HOST`. Then start the tunnel:

```sh
ngrok http http://127.0.0.1:8000 --url=https://YOUR_DOMAIN --inspect=false
```

For a test client that can send an `Authorization: Basic` header, you can also put the tunnel behind a password. Save this [Traffic Policy](https://ngrok.com/docs/gateway/traffic-policy/actions/basic-auth) outside the repository as `chess-ngrok.yml`, with a unique password:

```yaml
on_http_request:
  - actions:
      - type: basic-auth
        config:
          credentials:
            - 'chess:REPLACE_WITH_A_UNIQUE_PASSWORD'
```

Add `--traffic-policy-file=PATH_TO_CHESS_NGROK_YML` to the command above. Configure the same header in the host and confirm that a request without it gets `401`. claude.ai and ChatGPT cannot send custom headers, so start the tunnel without the policy for them.

## Play on the board in claude.ai

1. In claude.ai, open **Customize → Connectors**, choose **Add → Add custom connector**, enter `https://PUBLIC_HOST/mcp`, and set the sign-in method to **No sign-in**.
2. In a new chat, turn on the connector from **+ → Connectors** and ask Claude to start a game and show the board.
3. After each move, choose **Send to model** on the board or type "your move" in the chat.
4. When claude.ai asks to approve the board's message, choose **Allow once**. In testing, **Always allow** delayed later messages, and some failed or arrived twice. If you already chose it, removing and re-adding the connector may reset it.

claude.ai also limits how many app messages it accepts per hour. When it reports the limit, type "your move" in the chat instead.

claude.ai caches the board by its URI. The server puts a hash of `board.html` in that URI, so a rebuilt board loads in a new chat after you remove and re-add the connector.

## Play on the board in ChatGPT

In ChatGPT web, add `https://PUBLIC_HOST/mcp` as a custom connector with no authentication, then ask for a game and the board as above. **Send to model** posts the move without an approval prompt.
