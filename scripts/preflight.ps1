# NexusOps preflight: verify local toolchain (Windows / PowerShell).
$ErrorActionPreference = "Stop"

function Test-Cmd($Name, $Args = @("--version")) {
    try {
        & $Name @Args 2>&1 | Out-Null
        Write-Host "[ok] $Name"
        return $true
    } catch {
        Write-Host "[missing] $Name — install and ensure it is on PATH"
        return $false
    }
}

Write-Host "=== NexusOps preflight ==="
Test-Cmd "docker"
Test-Cmd "terraform"
Test-Cmd "kind"
Test-Cmd "kubectl" @("version", "--client")
Test-Cmd "node" @("-v")
Test-Cmd "npx" @("-v")

if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
    Write-Host "[hint] Copy .env.example to .env and set OPENAI_API_KEY (or NEXUSOPS_MOCK_LLM=true)"
}

Write-Host "=== done ==="
