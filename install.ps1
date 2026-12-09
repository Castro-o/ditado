# Instalador do Ditado para Windows. Uso (no PowerShell):
#   irm https://raw.githubusercontent.com/Castro-o/ditado/main/install.ps1 | iex
# Rodar de novo atualiza para a versao mais nova.
$ErrorActionPreference = "Stop"
$Repo = "https://github.com/Castro-o/ditado"
$Pasta = Join-Path $HOME "ditado"

Write-Host "==> Instalando o Ditado em $Pasta"

# 1. uv
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "==> Instalando o uv"
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    $env:Path = "$HOME\.local\bin;$env:Path"
}

# 2. baixa (ou atualiza) os arquivos, sem precisar de git
$Tmp = Join-Path $env:TEMP ("ditado-" + [guid]::NewGuid())
New-Item -ItemType Directory -Force $Tmp | Out-Null
Invoke-WebRequest "$Repo/archive/refs/heads/main.zip" -OutFile "$Tmp\d.zip"
Expand-Archive "$Tmp\d.zip" -DestinationPath $Tmp
New-Item -ItemType Directory -Force $Pasta | Out-Null
Copy-Item "$Tmp\ditado-main\*" $Pasta -Recurse -Force
Remove-Item $Tmp -Recurse -Force

# 3. comando "ditado" no PowerShell
if (-not (Test-Path $PROFILE)) { New-Item -ItemType File -Force $PROFILE | Out-Null }
$Linha = "function ditado { uv run `"$Pasta\ditado.py`" }"
$Perfil = Get-Content $PROFILE -Raw -ErrorAction SilentlyContinue
if ($Perfil -notmatch "function ditado") { Add-Content $PROFILE "`n# Ditado por voz`n$Linha" }

# permite que o PowerShell carregue o perfil com o comando "ditado"
if ((Get-ExecutionPolicy -Scope CurrentUser) -in @("Undefined", "Restricted")) {
    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned -Force
}

Write-Host "==> Baixando dependencias (pode levar alguns minutos)"
uv sync --script "$Pasta\ditado.py" *> $null

Write-Host ""
Write-Host "Pronto! Feche este PowerShell, abra um novo e digite:"
Write-Host ""
Write-Host "    ditado"
Write-Host ""
Write-Host "Na primeira vez ele baixa o modelo de voz (~1,5 GB), so uma vez."
Write-Host "Depois e so segurar o Ctrl da direita, falar e soltar."
