<#
.SYNOPSIS
    Hook pos-edicao para checagem rapida do arquivo modificado.

.DESCRIPTION
    Executa validacao leve e instantanea sobre o arquivo que acabou de ser
    editado, antes mesmo de rodar a suite completa:

      - Python  -> py_compile (sintaxe), guardas de arquitetura (dependencias
                   invertidas e importacao cruzada entre servicos), padroes
                   proibidos (except Exception: pass, float em contexto
                   monetario, datetime.now no dominio).
      - Angular -> checagem de padroes proibidos (localStorage para token,
                   innerHTML sem sanitizacao, componente sem OnPush).

    Projetado para rodar em < 200ms. Falha retorna exit 1 para travar a edicao.

.NOTES
    Uso:  .\post-edit-check.ps1 -FilePath "services\x-service\domain\y.py"
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$FilePath
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot

if (-not (Test-Path -LiteralPath $FilePath)) { exit 0 }

$full = if ([System.IO.Path]::IsPathRooted($FilePath)) {
    $FilePath
} else {
    Join-Path $repoRoot $FilePath
}
if (-not (Test-Path -LiteralPath $full)) { exit 0 }

$problems = New-Object System.Collections.Generic.List[string]

function Add-Problem {
    param([string]$Message)
    $problems.Add($Message)
}

# ---------------------------------------------------------------------------
# Python
# ---------------------------------------------------------------------------
if ($full -match "\.py$") {
    python -m py_compile $full
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Erro de sintaxe Python em: $FilePath"
        exit 1
    }

    $content = Get-Content -LiteralPath $full -Raw

    # a) Dependencia invertida: domain/ nao importa framework/infra
    if ($full -match "[\\/]domain[\\/]" -and $content -match "(?m)^\s*(from|import)\s+(fastapi|sqlalchemy|redis|polars|boto3|aiohttp|httpx|minio|arq|celery)\b") {
        Add-Problem "domain/ nao pode importar framework/infra (fastapi, sqlalchemy, redis, polars, boto3...)."
    }

    # b) Dependencia invertida: application/ nao importa web nem ORM
    if ($full -match "[\\/]application[\\/]" -and $content -match "(?m)^\s*(from|import)\s+(fastapi|sqlalchemy)\b") {
        Add-Problem "application/ nao pode importar fastapi nem sqlalchemy."
    }

    # c) Importacao cruzada entre servicos
    if ($content -match "(?m)^\s*(from|import)\s+services\.[a-z_]+") {
        Add-Problem "Importacao cruzada de servico proibida. Use shared/contracts/ + cliente HTTP."
    }

    # d) Exception engolida
    if ($content -match "except\s+Exception\s*:\s*(pass|\.\.\.)") {
        Add-Problem "'except Exception: pass' proibido. Capture excecao especifica e registre com logger.exception."
    }

    # e) datetime.now() dentro do dominio (nao deterministico)
    if ($full -match "[\\/]domain[\\/]" -and $content -match "datetime\.(now|utcnow)\(") {
        Add-Problem "domain/ nao pode usar datetime.now(). Injete a port 'Relogio'."
    }

    # f) float em contexto monetario
    if ($content -match "(?i)(valor|total|preco|saldo|credito|debito|vl_)[a-z_]*\s*[:=]\s*[0-9]+\.[0-9]+" -and $content -notmatch "Decimal") {
        Add-Problem "Valor monetario como float detectado. Use Decimal."
    }
}

# ---------------------------------------------------------------------------
# Angular / TypeScript
# ---------------------------------------------------------------------------
if ($full -match "\.(ts|html)$") {
    $content = Get-Content -LiteralPath $full -Raw

    if ($content -match "localStorage\.(setItem|getItem)\([^)]*token") {
        Add-Problem "Token em localStorage: risco de XSS. Prefira HttpOnly cookie ou sessionStorage (ver ADR)."
    }
    if ($content -match "\[innerHTML\]") {
        Add-Problem "innerHTML detectado. Use property binding ou DomSanitizer com justificativa revisada."
    }
    if ($full -match "\.component\.ts$" -and $content -notmatch "standalone\s*:\s*true") {
        Add-Problem "Componente Angular sem 'standalone: true'."
    }
    if ($full -match "\.component\.ts$" -and $content -notmatch "ChangeDetectionStrategy\.OnPush") {
        Add-Problem "Componente Angular sem 'ChangeDetectionStrategy.OnPush'."
    }
}

# ---------------------------------------------------------------------------
# Resultado
# ---------------------------------------------------------------------------
if ($problems.Count -gt 0) {
    Write-Host "[HOOK post-edit-check] $($problems.Count) problema(s) em $FilePath" -ForegroundColor Red
    $problems | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    exit 1
}

Write-Host "[HOOK post-edit-check] OK: $FilePath" -ForegroundColor Green
exit 0
