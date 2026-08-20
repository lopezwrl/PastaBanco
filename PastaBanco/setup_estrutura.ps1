# =========================================================
# PastaBanco — Script de criação da estrutura profissional
# Execute a partir da RAIZ do projeto (onde fica o app.py antigo)
# Uso: .\setup_estrutura.ps1
# Se der erro de permissão, rode antes:
#   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
# =========================================================

$pastas = @(
    "app",
    "app\models",
    "app\auth",
    "app\dashboard",
    "app\api",
    "app\templates",
    "app\templates\auth",
    "app\templates\dashboard",
    "app\static",
    "app\static\css",
    "app\static\js",
    "app\static\favicon",
    "migrations",
    "tests"
)

foreach ($pasta in $pastas) {
    if (-not (Test-Path $pasta)) {
        New-Item -ItemType Directory -Path $pasta -Force | Out-Null
        Write-Host "Criada: $pasta" -ForegroundColor Green
    } else {
        Write-Host "Ja existe: $pasta" -ForegroundColor Yellow
    }
}

# Arquivos __init__.py vazios necessarios para os pacotes Python
$initFiles = @(
    "app\models\__init__.py",
    "app\auth\__init__.py",
    "app\dashboard\__init__.py",
    "app\api\__init__.py"
)

foreach ($f in $initFiles) {
    if (-not (Test-Path $f)) {
        New-Item -ItemType File -Path $f -Force | Out-Null
        Write-Host "Criado: $f" -ForegroundColor Green
    }
}

Write-Host ""
Write-Host "Estrutura pronta. Proximo passo: mova os arquivos que eu gerei" -ForegroundColor Cyan
Write-Host "(app.py, models/*, auth/*, dashboard/*, api/*, wsgi.py, requirements.txt)" -ForegroundColor Cyan
Write-Host "para dentro das pastas correspondentes." -ForegroundColor Cyan
