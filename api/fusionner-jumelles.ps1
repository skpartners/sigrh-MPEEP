<#
Fusionne les structures en double (meme nom une fois corrige) relevees dans la base de developpement :
14 fusions, regroupees en 11 structures conservees.

    .\fusionner-jumelles.ps1              # apercu : rien n'est ecrit
    .\fusionner-jumelles.ps1 -Appliquer   # ecrit en base. Sauvegardez la base avant.

Sans -Production, le script agit sur la base locale de developpement (SQLite). Pour viser la base du service SIGRH
(PostgreSQL, api\.env), ajoutez -Production : sans cela, un terminal ordinaire ne voit jamais la production.
Le script annonce la base visee avant de commencer.
A lancer apres avoir deploye le code (commande fusionner_structures).
Chaque fusion passe par `manage.py fusionner_structures --meme-nom` : si un code ne designe pas, sur cette base, une
structure du meme nom, la fusion est refusee et rien n'est modifie pour cette paire. Une paire dont la structure
retiree n'existe plus est simplement ignoree ("deja faite"), donc le script peut etre relance.
#>
param(
    [switch]$Appliquer,
    [switch]$Production,
    [string]$Python
)

# Chaque ligne : code de la structure gardee, code de la structure fusionnee dedans puis supprimee.
$paires = @(
    @('dppss', 'direction-du-portefeuille-des-secteurs-p'),
    @('service-rattache-a-la-direction-generale', 'service-rattache-a-la-direction-genrale'),
    @('service-des-ressources-humaines', 'services-des-ressources-humaines'),
    @('sous-direction-audit-comptabilite-et-f-3', 'sous-direction-audit-comptabilite-et-fin'),
    @('sous-direction-hydrocabure-electricite-e', 'sous-direction-hydrocabureelectriciteeau'),
    @('sous-direction-mediatourisme-et-autres-s', 'sous-direction-media-tourisme-et-autres'),
    @('sous-direction-mediatourisme-et-autres-s', 'sous-direction-media-tourisme-et-autre-2'),
    @('sous-direction-systeme-informatiquerelat', 'sous-direction-ssteme-informatiquerelati'),
    @('sous-direction-technologie-telecommuni-2', 'sous-direction-technologie-telecommunica'),
    @('sous-direction-technologie-telecommuni-2', 'sous-direction-technologie-telecommuni-3'),
    @('sous-direction-technologie-telecommuni-2', 'sous-direction-technologie-telecommuni-4'),
    @('sous-direction-juridique-transerse', 'sous-direction-juridique-transverse'),
    @('service-finances', 'services-finances'),
    @('service-suivi-et-evaluation', 'servicesuivi-et-evaluation')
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

if ($Appliquer) { Write-Host "MODE APPLIQUER : les fusions sont ecrites en base." -ForegroundColor Yellow }
else { Write-Host "APERCU : rien n'est ecrit. Relancez avec -Appliquer une fois la base sauvegardee." -ForegroundColor Cyan }

$echecs = @()
try {
    foreach ($paire in $paires) {
        $garder, $retirer = $paire
        $options = @('manage.py', 'fusionner_structures', '--garder', $garder, '--retirer', $retirer, '--meme-nom')
        if ($Appliquer) { $options += '--appliquer' }
        Write-Host ""
        Write-Host "== $retirer -> $garder"
        & $Python @options
        if ($LASTEXITCODE -ne 0) { $echecs += "$retirer -> $garder" }
    }
}
finally {
    Pop-Location   # on rend la main dans le dossier d'ou le script a ete lance
    if ($null -eq $envAvant) { Remove-Item Env:SIGRH_ENV_FILE -ErrorAction SilentlyContinue } else { $env:SIGRH_ENV_FILE = $envAvant }
}

Write-Host ""
if ($echecs.Count -gt 0) {
    Write-Host "$($echecs.Count) fusion(s) refusee(s), rien n'a ete modifie pour elles :" -ForegroundColor Red
    $echecs | ForEach-Object { Write-Host "  $_" -ForegroundColor Red }
    exit 1
}
Write-Host "Termine : $($paires.Count) paires traitees sans refus." -ForegroundColor Green
