# Shrike live-setup environment for Windows PowerShell 5.1+ (placeholders only).
#
# 1. Copy this file OUTSIDE the checkout:  Copy-Item scripts\live_env.example.ps1 $HOME\.shrike\live-env.ps1
# 2. Replace every <...> value in the copy, INCLUDING the angle brackets, for example
#    '12345678:987654321', not '<12345678>:<987654321>'. None of these values are secrets.
#    Do not edit the Read-ShrikeSecret lines: their text is only the prompt label shown on screen.
# 3. Save and close the editor, then in ONE terminal at the repository root:  . $HOME\.shrike\live-env.ps1
#    Paste each secret at its prompt. Secrets stay in this terminal's environment only and are
#    never written to disk.
# 4. Start the other processes from that same terminal with Start-ShrikeWindow so they inherit
#    the environment (see docs/runbooks/live-setup.md, section 3).
#
# Every secret must be a separate, randomly generated value of 32+ characters. Never reuse a
# personal password. Generate one with:  New-ShrikeSecret   (after loading this file once), or
#   uv --cache-dir .cache/uv run --locked --offline python -c "import secrets; print(secrets.token_urlsafe(32))"
# Keep the generated values in your password manager. PostgreSQL keeps the password it was first
# initialized with, so reuse the same local database and Redis values every session.
#
# Leave $UseHostedModel = $false for the first run: it exercises real GitHub webhooks and
# publication with the free deterministic mock. Switch it to $true only after that works.

$UseHostedModel = $false

# Dashboard sign-in with GitHub (prompts for the App client secret and a Fernet key; see
# docs/runbooks/dashboard-local.md). Start the web server from a separate terminal.
$EnableDashboard = $false

function New-ShrikeSecret {
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
}

function New-ShrikeFernetKey {
    # 32 random bytes, URL-safe base64 with padding: the format the cryptography Fernet class expects.
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    [Convert]::ToBase64String($bytes).Replace('+', '-').Replace('/', '_')
}

$ShrikeSecretsSeen = @{}

function Read-ShrikeSecret([string]$Prompt) {
    $secure = Read-Host -Prompt $Prompt -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { $value = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }
    if ($value.Length -lt 32) {
        throw "$Prompt must be a generated value of 32+ characters (run New-ShrikeSecret). Nothing was set."
    }
    if ($ShrikeSecretsSeen.ContainsKey($value)) {
        throw "$Prompt reuses another secret; generate a separate value for each. Nothing else was set."
    }
    $ShrikeSecretsSeen[$value] = $true
    $value
}

function Assert-ShrikeFilled {
    foreach ($item in Get-ChildItem Env: | Where-Object { $_.Value -match '<[^>]*>' }) {
        throw "$($item.Name) still contains a <placeholder>; edit the file and load it again."
    }
}

try {
    # Local services (loopback-only Compose containers).
    $env:APP_ENV = 'development'
    $env:SHRIKE_LOCAL_DB_PASSWORD = Read-ShrikeSecret 'Local PostgreSQL password'
    $env:SHRIKE_LOCAL_REDIS_PASSWORD = Read-ShrikeSecret 'Local Redis password'
    if ($env:SHRIKE_LOCAL_REDIS_PASSWORD -notmatch '^[A-Za-z0-9_-]+$') {
        throw 'Local Redis password may contain only letters, digits, - and _ (use New-ShrikeSecret).'
    }
    $db = [uri]::EscapeDataString($env:SHRIKE_LOCAL_DB_PASSWORD)
    $redis = [uri]::EscapeDataString($env:SHRIKE_LOCAL_REDIS_PASSWORD)
    $env:DATABASE_URL = "postgresql+psycopg://shrike:$db@127.0.0.1:55432/shrike_demo"
    $env:CELERY_BROKER_URL = "redis://:$redis@127.0.0.1:56379/0"
    Remove-Variable db, redis
    $env:QUEUE_NAMESPACE = 'shrike'
    $env:REVIEW_MAX_CONCURRENCY = '1'

    # GitHub App (IDs are on the App settings page and the installation settings URL).
    $env:GITHUB_MODE = 'live'
    $env:GITHUB_APP_ID = '<app-id>'
    $env:GITHUB_APP_CLIENT_ID = '<app-client-id>'
    $env:GITHUB_APP_PRIVATE_KEY_PATH = "$HOME\.shrike\<key-file-name>.pem"
    $env:GITHUB_WEBHOOKS_ENABLED = 'true'
    $env:GITHUB_WEBHOOK_SECRET = Read-ShrikeSecret 'GitHub webhook secret'
    $env:GITHUB_PUBLISHING_ENABLED = 'true'
    $env:GITHUB_AUTO_PUBLISH_ENABLED = 'true'
    $env:GITHUB_PUBLISH_REPOSITORY_GRANTS = '<installation-id>:<repository-id>'

    if ($EnableDashboard) {
        $env:ENABLE_DEV_AUTH = 'false'
        $env:GITHUB_USER_AUTH_ENABLED = 'true'
        $env:DASHBOARD_ORIGIN = 'http://127.0.0.1:3000'
        $env:GITHUB_OAUTH_CLIENT_SECRET = Read-ShrikeSecret 'GitHub App client secret'
        $env:DASHBOARD_TOKEN_KEY = Read-ShrikeSecret 'Dashboard Fernet key (New-ShrikeFernetKey)'
    } else {
        foreach ($name in 'GITHUB_USER_AUTH_ENABLED', 'GITHUB_OAUTH_CLIENT_SECRET', 'DASHBOARD_TOKEN_KEY') {
            Remove-Item "Env:$name" -ErrorAction SilentlyContinue
        }
    }
    if ($UseHostedModel) {
        $env:AI_PROVIDER = 'openai'
        $env:AI_QUEUED_HOSTED_ENABLED = 'true'
        $env:LLM_LIVE_ENABLED = 'true'
        $env:LLM_OPENAI_MODEL = '<model>'
        $env:LLM_MODEL_ALLOWLIST = '<model>'
        $env:LLM_PRICING_PROFILE_PATH = "$HOME\.shrike\openai-price-profile.json"
        $env:LLM_ALLOW_PRIVATE_CODE = 'false'
        $env:LLM_API_KEY = Read-ShrikeSecret 'OpenAI project API key'
    } else {
        $env:AI_PROVIDER = 'mock'
        foreach ($name in 'AI_QUEUED_HOSTED_ENABLED', 'LLM_LIVE_ENABLED', 'LLM_OPENAI_MODEL',
            'LLM_MODEL_ALLOWLIST', 'LLM_PRICING_PROFILE_PATH', 'LLM_API_KEY') {
            Remove-Item "Env:$name" -ErrorAction SilentlyContinue
        }
    }
    Assert-ShrikeFilled
    if (-not (Test-Path -LiteralPath $env:GITHUB_APP_PRIVATE_KEY_PATH)) {
        throw 'GITHUB_APP_PRIVATE_KEY_PATH does not point to an existing file.'
    }
} finally {
    $ShrikeSecretsSeen.Clear()
}

$ShrikeRoot = (Get-Location).Path

function Start-ShrikeWindow([string]$Title, [string]$Command) {
    # A child process inherits this terminal's environment, secrets included; close it when done.
    $script = "`$host.UI.RawUI.WindowTitle = '$Title'; Set-Location '$ShrikeRoot'; $Command"
    Start-Process powershell -ArgumentList '-NoExit', '-Command', $script
}

Write-Host "Shrike environment set (hosted model: $UseHostedModel). Secrets were not printed."
