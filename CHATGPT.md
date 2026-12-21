# Test DataFreeFall with ChatGPT on Windows

## Check the server
From the project directory, run this in PowerShell if the server is stopped.

~~~powershell
.\.venv\Scripts\python.exe -m datafreefall http
~~~

From another terminal, run `.\.venv\Scripts\python.exe check_mcp.py`. This initializes an MCP session, checks read-only tool annotations and asks Census for NAICS 333924. The **Streamable HTTP endpoint** is `http://127.0.0.1:8765/mcp`. Use an MCP client to test it. Ordinary browser navigation is not a tool request. REST uses a separate process on port 8000.

## Connect your own ChatGPT workspace

ChatGPT needs a path to this private endpoint. The local server does not publish itself. Use [OpenAI Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) with a workspace where you're allowed to create private custom MCP plugins.

1. In [Platform tunnel settings](https://platform.openai.com/settings/organization/tunnels), create or choose a dedicated tunnel associated with your ChatGPT workspace. Creation requires Tunnels Read + Manage. Using it requires Read + Use. If unavailable, ask the workspace administrator for access.
2. Obtain a [runtime key](https://platform.openai.com/settings/organization/api-keys) with tunnel access. Keep it private. Never use an admin key in the client.
3. Install the official [Windows tunnel-client](https://github.com/openai/tunnel-client/releases/latest) at `.venv\tunnel\tunnel-client.exe` if absent. Verify the release checksum. Run `.\Connect-ChatGPT.ps1` in PowerShell and enter the tunnel ID and runtime key at the prompts. The script passes the key to the process without writing a credential file. Keep it running for the test.
4. In [ChatGPT Plugins](https://chatgpt.com/#settings/Connectors), choose **+ → Add custom MCP server → Tunnel**, select the tunnel and name the plugin **DataFreeFall**. This local server has no application authentication. Choose No Auth only for an isolated private test. Review permissions before creating it. Leave it private.
5. Enable DataFreeFall in a new chat. Ask “Use DataFreeFall to look up NAICS 333924 and report its exact title and source.” Then try “Compare the three latest seasonally adjusted US manufacturing orders and shipments. Include the periods and units.”

Stop the tunnel with Ctrl+C. Stop a foreground MCP process with Ctrl+C. A tunnel carries requests and responses between ChatGPT and your server. Anyone authorized to use it may query enabled sources, including configured local OSHA data and key-backed APIs. Use a dedicated environment without private data or provider keys for a shared demonstration. Do not expose this server using port forwarding.

See [ChatGPT custom MCP help](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) for plan and workspace restrictions.
