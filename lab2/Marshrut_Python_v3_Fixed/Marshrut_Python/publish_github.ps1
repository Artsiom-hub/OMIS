param([Parameter(Mandatory=$true)][string]$RepoUrl)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Установите Git for Windows: https://git-scm.com/downloads/win' }
if (-not (Test-Path '.git')) { git init }
git branch -M main
git add .
git diff --cached --quiet
if ($LASTEXITCODE -ne 0) { git commit -m "Initial Python implementation of Marshrut" }
$hasOrigin = git remote | Select-String '^origin$'
if ($hasOrigin) { git remote set-url origin $RepoUrl } else { git remote add origin $RepoUrl }
git push -u origin main
if ($LASTEXITCODE -ne 0) { throw 'Не удалось опубликовать: проверьте URL, авторизацию GitHub и права доступа.' }
Write-Host "Опубликовано: $($RepoUrl -replace '\.git$','')"
