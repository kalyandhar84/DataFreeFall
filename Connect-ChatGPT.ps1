$ErrorActionPreference = 'Stop'
$client = Join-Path $PSScriptRoot '.venv\tunnel\tunnel-client.exe'
if (!(Test-Path $client)) { throw 'Install the OpenAI tunnel-client Windows binary in .venv/tunnel first.' }
$tcp = [System.Net.Sockets.TcpClient]::new()
try { $tcp.Connect('127.0.0.1',8765) } finally { $tcp.Dispose() }
$id = Read-Host 'OpenAI tunnel ID (tunnel_...)'
if ($id -notmatch '^tunnel_[A-Za-z0-9_-]+$') { throw 'Invalid tunnel ID' }
$secret = Read-Host 'Tunnel runtime API key (hidden)' -AsSecureString
$previous = $env:CONTROL_PLANE_API_KEY
try {
    $env:CONTROL_PLANE_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
    & $client run --control-plane.tunnel-id $id --mcp.server-url http://127.0.0.1:8765/mcp
} finally {
    $env:CONTROL_PLANE_API_KEY = $previous
    $secret.Dispose()
}
