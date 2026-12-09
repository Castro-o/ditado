# Instalador do Ditado para Windows. Uso:
#   pasta recebida (ZIP):   botao direito no install.ps1 -> "Executar com o PowerShell"
#   repositorio publico:    irm https://raw.githubusercontent.com/Castro-o/ditado/main/install.ps1 | iex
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

# 2. pega os arquivos: da pasta onde este instalador esta (ZIP recebido) ou do GitHub
New-Item -ItemType Directory -Force $Pasta | Out-Null
if ($PSScriptRoot -and (Test-Path (Join-Path $PSScriptRoot "ditado.py"))) {
    if ((Resolve-Path $PSScriptRoot).Path -ne (Resolve-Path $Pasta).Path) {
        Write-Host "==> Copiando arquivos de $PSScriptRoot"
        Copy-Item "$PSScriptRoot\*" $Pasta -Recurse -Force
    }
} else {
    Write-Host "==> Baixando do GitHub"
    $Tmp = Join-Path $env:TEMP ("ditado-" + [guid]::NewGuid())
    New-Item -ItemType Directory -Force $Tmp | Out-Null
    Invoke-WebRequest "$Repo/archive/refs/heads/main.zip" -OutFile "$Tmp\d.zip"
    Expand-Archive "$Tmp\d.zip" -DestinationPath $Tmp
    Copy-Item "$Tmp\ditado-main\*" $Pasta -Recurse -Force
    Remove-Item $Tmp -Recurse -Force
}
Get-ChildItem $Pasta -Recurse | Unblock-File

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
