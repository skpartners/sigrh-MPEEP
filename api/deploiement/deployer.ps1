# Déploiement complet de SIGRH, dans l'ordre, avec contrôle final. À lancer dans une console administrateur, à la racine du dépôt :
#   make deploiement          (ou : powershell -File api\deploiement\deployer.ps1)
#
# 1. refuse de partir si la console n'est pas administrateur ou si le dépôt n'est pas sur la branche main sans modification ;
# 2. sauvegarde chiffrée de la base et des fichiers (arrêt si elle échoue : on ne migre pas sans filet) ;
# 3. migrations de la base de production ;
# 4. construction du front ;
# 5. redémarrage des services SIGRH, SIGRH-Celery et SIGRH-Celery-Beat ;
# 6. contrôle : chaque service tourne, a démarré APRÈS la dernière modification du code, et l'API déclare la bonne version
#    et une santé acceptable (/health/detail/ : base, cache, worker, antivirus, disque, sauvegarde).
# Options : -SansSauvegarde (déconseillé), -SansBuild (front déjà construit), -Forcer (accepte une autre branche ou des fichiers modifiés).
param([switch]$SansSauvegarde, [switch]$SansBuild, [switch]$Forcer)

$ErrorActionPreference = "Stop"
$racine = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$api = Join-Path $racine "api"
$services = @("SIGRH", "SIGRH-Celery", "SIGRH-Celery-Beat")
$echecs = New-Object System.Collections.Generic.List[string]

function Etape($texte) { Write-Host ""; Write-Host "== $texte" -ForegroundColor Cyan }
function Arreter($texte) { Write-Host "ARRÊT : $texte" -ForegroundColor Red; exit 1 }

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { Arreter "ouvrez PowerShell en tant qu'administrateur (le redémarrage des services l'exige)." }

Etape "Contrôle du dépôt"
Set-Location $racine
$branche = (git rev-parse --abbrev-ref HEAD).Trim()
$modifie = (git status --porcelain | Where-Object { $_ -notmatch "^\?\?" })
if (-not $Forcer) {
    if ($branche -ne "main") { Arreter "branche « $branche » : le déploiement part de main (ou ajoutez -Forcer)." }
    if ($modifie) { Arreter "des fichiers suivis sont modifiés et non commités (ou ajoutez -Forcer) :`n$($modifie -join "`n")" }
}
$commit = (git rev-parse --short HEAD).Trim()
Write-Host "Branche $branche, commit $commit"

$env:SIGRH_ENV_FILE = Join-Path $api ".env"
$env:PYTHONUTF8 = "1"

if (-not $SansSauvegarde) {
    Etape "Sauvegarde avant migration"
    uv --directory $api run python manage.py sauvegarder
    if ($LASTEXITCODE -ne 0) { Arreter "la sauvegarde a échoué : rien n'a été modifié. Corrigez, ou relancez avec -SansSauvegarde en connaissance de cause." }
}

Etape "Migrations de la production"
uv --directory $api run python manage.py migrate
if ($LASTEXITCODE -ne 0) { Arreter "les migrations ont échoué. La sauvegarde du début permet de revenir en arrière." }

if (-not $SansBuild) {
    Etape "Construction du front"
    npm --prefix (Join-Path $racine "client") run build
    if ($LASTEXITCODE -ne 0) { Arreter "la construction du front a échoué : les services n'ont pas été redémarrés." }
}

Etape "Redémarrage des services"
$nssm = "C:\nssm\nssm.exe"
foreach ($nom in $services) {
    & $nssm restart $nom 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { $echecs.Add("$nom : redémarrage refusé (code $LASTEXITCODE)") }
}
Start-Sleep -Seconds 8

Etape "Contrôle"
# Dernière modification du code servi : le service doit avoir démarré après.
$sources = Get-ChildItem -Path $api -Recurse -Include *.py -File -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch "\\(\.venv|logs|media|sauvegardes)\\" }
$derniereModification = ($sources | Measure-Object LastWriteTime -Maximum).Maximum
$index = Join-Path $racine "client\dist\index.html"
if (Test-Path $index) { $dist = (Get-Item $index).LastWriteTime; if ($dist -gt $derniereModification) { $derniereModification = $dist } }
Write-Host "Dernière modification du code : $derniereModification"

foreach ($nom in $services) {
    $service = Get-CimInstance Win32_Service -Filter "Name='$nom'" -ErrorAction SilentlyContinue
    if (-not $service -or $service.State -ne "Running") { $echecs.Add("$nom : service absent ou arrêté"); continue }
    $processus = Get-Process -Id $service.ProcessId -ErrorAction SilentlyContinue
    if (-not $processus) { $echecs.Add("$nom : processus introuvable"); continue }
    $depuis = $processus.StartTime
    if ($depuis -lt $derniereModification) { $echecs.Add("$nom : tourne depuis $depuis, AVANT la dernière modification du code (ancien code en mémoire)"); continue }
    Write-Host ("OK  {0,-18} démarré {1}" -f $nom, $depuis)
}

$attendue = (Select-String -Path (Join-Path $api "pyproject.toml") -Pattern '^version\s*=\s*"([^"]+)"').Matches[0].Groups[1].Value
# Le service n'accepte que les noms d'hôte de DJANGO_ALLOWED_HOSTS (api\.env) : on se présente sous le premier.
$hote = ((Select-String -Path (Join-Path $api ".env") -Pattern '^DJANGO_ALLOWED_HOSTS=(.*)$').Matches[0].Groups[1].Value -split ",")[0].Trim().TrimStart(".")
if (-not $hote) { $hote = "127.0.0.1" }
$etat = $null
foreach ($essai in 1..8) {
    $corps = curl.exe -s -m 15 -H "Host: $hote" "http://127.0.0.1:8081/sigrh/api/v1/health/detail/"
    try { $etat = $corps | ConvertFrom-Json; if ($etat.status) { break } else { $etat = $null } } catch { $etat = $null }
    Start-Sleep -Seconds 5
}
if (-not $etat) { $echecs.Add("l'API ne répond pas sur 127.0.0.1:8081") }
else {
    if ($etat.version -ne $attendue) { $echecs.Add("version déclarée par l'API : $($etat.version), attendue : $attendue") }
    $ko = @($etat.composants.PSObject.Properties | Where-Object { $_.Value -eq "ko" } | ForEach-Object { $_.Name })
    if ($etat.status -eq "ko") { $echecs.Add("santé KO : $($ko -join ', ')") }
    elseif ($etat.status -eq "degrade") { Write-Host "ATTENTION santé dégradée : $($ko -join ', ')" -ForegroundColor Yellow }
    Write-Host "API version $($etat.version), santé $($etat.status)"
}

Write-Host ""
if ($echecs.Count -gt 0) {
    Write-Host "DÉPLOIEMENT À VÉRIFIER :" -ForegroundColor Red
    $echecs | ForEach-Object { Write-Host " - $_" -ForegroundColor Red }
    exit 2
}
Write-Host "Déploiement terminé et contrôlé (commit $commit, version $attendue)." -ForegroundColor Green
