# Reach the server from a web host

Web hosts such as claude.ai and ChatGPT connect from their own servers, so they cannot reach `127.0.0.1`. To try one against your local server, put it behind an HTTPS tunnel of your choice. This is optional: Claude Desktop can run the server locally with no tunnel, as [Play on the board in Claude Desktop](claude-desktop.md) describes.

## Set the public host

The server accepts requests only for local hostnames unless you name the public one. Copy `.env.example` to `.env` in the repository root and set `PUBLIC_HOST` to the tunnel's hostname alone, with no scheme, port, or path:

```sh
PUBLIC_HOST=your-domain.example
```

To accept several hostnames, separate them with commas: `PUBLIC_HOST=your-domain.example,other-domain.example`.

Start the server with `docker compose up --build`, then point the tunnel at `http://127.0.0.1:8000`. The MCP URL to register in a host is `https://your-domain.example/mcp`. A request for any other hostname gets `421 Misdirected Request`.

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
