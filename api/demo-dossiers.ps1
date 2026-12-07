<#
Ajoute des courriers et des taches de demonstration (5 + 5) entre un responsable et ses collaborateurs, dans Dossiers en cours.
Le responsable n'impute qu'a ses collaborateurs : le script refuse si le compte n'en a aucun sur la base visee.

    .\demo-dossiers.ps1 -Production -Chef 491160T              # apercu : base visee, equipe retenue, rien n'est ecrit
    .\demo-dossiers.ps1 -Production -Chef 491160T -Appliquer   # ecrit en base. Sauvegardez la base avant.
    .\demo-dossiers.ps1 -Production -Chef 372511W -Jeu personnel   # theme sous-direction du personnel (defaut : budget)

Sans -Production, le script agit sur la base locale de developpement (SQLite). Pour viser la base du service SIGRH
(PostgreSQL, api\.env), ajoutez -Production : sans cela, un terminal ordinaire ne voit jamais la production.
Le script annonce la base visee avant de commencer. Les migrations des dossiers doivent etre appliquees (make deploiement).
Les collaborateurs recoivent les notifications habituelles ; -SansNotification les marque comme lues.
Rejoue, le script refuse : les dossiers de demonstration de ce responsable sont deja la. Tout est ecrit en une seule transaction.
#>
param(
    [Parameter(Mandatory = $true)][string]$Chef,
    [ValidateSet('budget', 'personnel')][string]$Jeu = 'budget',
    [switch]$Appliquer,
    [switch]$Production,
    [switch]$SansNotification,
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

if ($Appliquer) { Write-Host "MODE APPLIQUER : les dossiers sont ecrits en base." -ForegroundColor Yellow }
else { Write-Host "APERCU : rien n'est ecrit. Relancez avec -Appliquer une fois la base sauvegardee." -ForegroundColor Cyan }

try {
    $options = @('manage.py', 'demo_dossiers', '--chef', $Chef, '--jeu', $Jeu)
    if ($Appliquer) { $options += '--appliquer' }
    if ($SansNotification) { $options += '--sans-notification' }
    Write-Host ""
    & $Python @options
    $code = $LASTEXITCODE
}
finally {
    Pop-Location   # on rend la main dans le dossier d'ou le script a ete lance
    if ($null -eq $envAvant) { Remove-Item Env:SIGRH_ENV_FILE -ErrorAction SilentlyContinue } else { $env:SIGRH_ENV_FILE = $envAvant }
}

Write-Host ""
if ($code -ne 0) {
    Write-Host "Refuse, rien n'a ete ajoute." -ForegroundColor Red
    exit 1
}
Write-Host "Termine." -ForegroundColor Green
