<#
Fusionne la direction centrale « DAAF » (sans rattachement) dans la direction des Affaires financieres du Cabinet (code daf) :
ses sous-directions et services sont deplaces sous la DAF, les agents, comptes, besoins et mouvements qui la nommaient la
nomment desormais, puis la DAAF est supprimee.

    .\fusionner-daaf.ps1              # apercu : rien n'est ecrit
    .\fusionner-daaf.ps1 -Appliquer   # ecrit en base. Sauvegardez la base avant.

Sans -Production, le script agit sur la base locale de developpement (SQLite). Pour viser la base du service SIGRH
(PostgreSQL, api\.env), ajoutez -Production : sans cela, un terminal ordinaire ne voit jamais la production.
Le script annonce la base visee avant de commencer.
A lancer apres avoir deploye le code (commande fusionner_structures).
Si les codes ne sont pas daf / daaf sur cette base, les passer : -Garder <code de la DAF> -Retirer <code de la DAAF>
(les codes figurent dans Parametres > Structures, a la modification d'une structure).
La commande refuse, sans rien modifier, si une sous-direction de la DAAF porte le meme nom qu'une de celles de la DAF
(fusionnez d'abord cette paire) ou si les deux structures ont exprime un besoin pour le meme emploi et le meme appel.
Une fois la fusion faite, rejouer le script ne change plus rien.
#>
param(
    [switch]$Appliquer,
    [switch]$Production,
    [string]$Garder = 'daf',
    [string]$Retirer = 'daaf',
    [string]$Python
)

Push-Location $PSScriptRoot
if (-not $Python) {
    $venv = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    $Python = if (Test-Path $venv) { $venv } else { 'python' }
}
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$envAvant = $env:SIGRH_ENV_FILE   # rendu en fin de script : -Production ne doit pas laisser la session sur la production
if ($Production) { $env:SIGRH_ENV_FILE = Join-Path $PSScriptRoot '.env' }
$cible = (& $Python manage.py shell -c "from django.conf import settings as s; d = s.DATABASES['default']; print(d['ENGINE'].rsplit('.', 1)[-1], '|', d.get('NAME'), '|', d.get('HOST') or 'fichier local')") | Select-Object -Last 1
Write-Host "Base visee : $cible" -ForegroundColor Magenta

if ($Appliquer) { Write-Host "MODE APPLIQUER : la fusion est ecrite en base." -ForegroundColor Yellow }
else { Write-Host "APERCU : rien n'est ecrit. Relancez avec -Appliquer une fois la base sauvegardee." -ForegroundColor Cyan }

try {
    $options = @('manage.py', 'fusionner_structures', '--garder', $Garder, '--retirer', $Retirer)
    if ($Appliquer) { $options += '--appliquer' }
    Write-Host ""
    Write-Host "== $Retirer -> $Garder"
    & $Python @options
    $code = $LASTEXITCODE
}
finally {
    Pop-Location   # on rend la main dans le dossier d'ou le script a ete lance
    if ($null -eq $envAvant) { Remove-Item Env:SIGRH_ENV_FILE -ErrorAction SilentlyContinue } else { $env:SIGRH_ENV_FILE = $envAvant }
}

Write-Host ""
if ($code -ne 0) {
    Write-Host "Fusion refusee, rien n'a ete modifie." -ForegroundColor Red
    exit 1
}
Write-Host "Termine." -ForegroundColor Green
