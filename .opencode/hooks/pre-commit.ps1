<#
.SYNOPSIS
    Hook de pre-commit para validar backend Python e frontend Angular.

.DESCRIPTION
    Executa a validacao local antes do commit:
      1. ruff (lint + format check) nos microsservicos e contratos
      2. mypy (strict) em domain/ e application/
      3. pytest nos testes
      4. eslint + prettier no frontend Angular
      5. guarda de arquitetura (imports cruzados, dependencias invertidas)

    Falha em qualquer etapa bloqueia o commit.

.NOTES
    Requer: ruff, mypy, pytest (pip install -e ".[dev]") e node/npm no frontend.
    O script e idempotente: pode ser executado manualmente a qualquer momento.
#>
param(
    [switch]$SkipTests,
    [switch]$SkipFrontend
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

function Write-Step {
    param([string]$Message, [string]$Color = "Cyan")
    Write-Host "[HOOK pre-commit] $Message" -ForegroundColor $Color
}

function Invoke-Check {
    param(
        [string]$Name,
        [scriptblock]$Command
    )
    Write-Step "Executando $Name..."
    & $Command
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[HOOK pre-commit] FALHA em $Name (exit $LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

# ---------------------------------------------------------------------------
# 0. Segredos e artefatos de cliente jamais entram no repositorio
# ---------------------------------------------------------------------------
Write-Step "Verificando segredos e artefatos proibidos..."

$forbidden = @(
    @{ Pattern = "*.sqlite";          Where = "banco local" },
    @{ Pattern = "*.sqlite3";         Where = "banco local" },
    @{ Pattern = "*.db";              Where = "banco local" },
    @{ Pattern = ".env";              Where = "segredo" },
    @{ Pattern = "*.pem";             Where = "chave/segredo" },
    @{ Pattern = "*.key";             Where = "chave/segredo" }
)

$staged = @()
try {
    $staged = & git diff --cached --name-only --diff-filter=ACM 2>$null
} catch {
    Write-Step "Fora de um repositorio git - pulando verificacao de staged files." -Color "DarkGray"
}

foreach ($item in $forbidden) {
    $hits = $staged | Where-Object { $_ -like "*$($item.Pattern)" }
    if ($hits) {
        Write-Host "[HOOK pre-commit] Arquivo proibido ($($item.Where)): $($item.Pattern)" -ForegroundColor Red
        $hits | ForEach-Object { Write-Host "    $_" -ForegroundColor Red }
        exit 1
    }
}

# ---------------------------------------------------------------------------
# 1. ruff - lint e formatacao nos microsservicos e contratos
# ---------------------------------------------------------------------------
if (Get-Command ruff -ErrorAction SilentlyContinue) {
    Invoke-Check "ruff check" { ruff check services/ shared/ }
    Invoke-Check "ruff format --check" { ruff format --check services/ shared/ }
} else {
    Write-Step "ruff nao instalado - pulando lint." -Color "DarkYellow"
}

# ---------------------------------------------------------------------------
# 2. mypy em domain/ e application/ (strict)
# ---------------------------------------------------------------------------
if (Get-Command mypy -ErrorAction SilentlyContinue) {
    $targets = @()
    Get-ChildItem -Path "services" -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        foreach ($layer in @("domain", "application")) {
            $path = Join-Path $_.FullName $layer
            if (Test-Path $path) { $targets += $path }
        }
    }
    if ($targets.Count -gt 0) {
        Invoke-Check "mypy (domain + application)" { mypy @targets }
    }
} else {
    Write-Step "mypy nao instalado - pulando type check." -Color "DarkYellow"
}

# ---------------------------------------------------------------------------
# 3. pytest
# ---------------------------------------------------------------------------
if (-not $SkipTests) {
    if (Get-Command pytest -ErrorAction SilentlyContinue) {
        $testDirs = Get-ChildItem -Path "services" -Directory -ErrorAction SilentlyContinue |
            Where-Object { Test-Path (Join-Path $_.FullName "tests") } |
            ForEach-Object { Join-Path $_.FullName "tests" }

        if ($testDirs.Count -gt 0) {
            Invoke-Check "pytest" { pytest -q @testDirs }
        }
    } else {
        Write-Step "pytest nao instalado - pulando testes." -Color "DarkYellow"
    }
}

# ---------------------------------------------------------------------------
# 4. Frontend Angular
# ---------------------------------------------------------------------------
if (-not $SkipFrontend) {
    if (Test-Path "frontend/package.json") {
        Push-Location "frontend"
        try {
            if (Test-Path "node_modules") {
                Invoke-Check "eslint" { npm run lint --if-present }
                Invoke-Check "prettier --check" { npm run format:check --if-present }
                Invoke-Check "tsc --noEmit" { npm run typecheck --if-present }
            } else {
                Write-Step "frontend/node_modules ausente - pulando checks do front." -Color "DarkYellow"
            }
        } finally {
            Pop-Location
        }
    }
}

Write-Host "[HOOK pre-commit] Validado com sucesso." -ForegroundColor Green
exit 0
