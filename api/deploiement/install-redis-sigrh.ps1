<#
.SYNOPSIS
  Installe le Redis DÉDIÉ à SIGRH : service NSSM « SIGRH-Redis », dossier C:\Redis-SIGRH, 127.0.0.1:6410.
  Remplace l'ancien service partagé « Redis » (6379), supprimé de la machine : chaque application a désormais le sien.

.DESCRIPTION
  - Binaires : copiés depuis un Redis déjà installé sur le poste (par défaut C:\Redis-EMPEEP\bin, même version).
  - Mot de passe : celui de CELERY_BROKER_URL dans api\.env (jamais affiché). Les trois adresses Redis du .env
    (cache, temps réel, Celery) doivent viser 127.0.0.1:<Port>, sinon le script s'arrête.
  - Écoute 127.0.0.1 uniquement, mot de passe obligatoire, persistance AOF, mémoire plafonnée (volatile-lru : le cache
    expire, les files Celery sans durée de vie ne sont jamais évincées), FLUSHALL / FLUSHDB / CONFIG / DEBUG désactivées.
  - Bases : 2 (Celery), 3 (temps réel), 4 (cache), comme avant.
  - Rebranche SIGRH-Celery et SIGRH-Celery-Beat sur SIGRH-Redis, ajoute SIGRH-Redis aux dépendances de SIGRH
    (en gardant ClamAV-Daemon), puis redémarre les trois services.
  - Relançable : met à jour la configuration et redémarre. Console administrateur requise (sauf -DryRun).

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File api\deploiement\install-redis-sigrh.ps1 -DryRun
  powershell -NoProfile -ExecutionPolicy Bypass -File api\deploiement\install-redis-sigrh.ps1
#>
param(
    [string]$SourceDir = 'C:\Redis-EMPEEP\bin',
    [string]$InstallDir = 'C:\Redis-SIGRH',
    [string]$ServiceName = 'SIGRH-Redis',
    [int]$Port = 6410,
    [string]$MaxMemory = '256mb',
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$nssm = 'C:\nssm\nssm.exe'
$app = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$envFile = Join-Path $app '.env'
$servicesSigrh = @('SIGRH', 'SIGRH-Celery', 'SIGRH-Celery-Beat')

function Write-Step([string]$msg) { Write-Host ("[sigrh-redis] {0}" -f $msg) -ForegroundColor Cyan }

# --- Vérifications (aucune modification) ----------------------------------------------------------------------------
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin -and -not $DryRun) { throw 'Droits administrateur requis (ou -DryRun pour une simple vérification).' }
if (-not (Test-Path $nssm)) { throw "NSSM introuvable : $nssm" }
if (-not (Test-Path (Join-Path $SourceDir 'redis-server.exe'))) { throw "redis-server.exe absent de $SourceDir" }
if (-not (Test-Path $envFile)) { throw "Fichier absent : $envFile" }

# Les trois adresses Redis du .env : même hôte, même port, même mot de passe.
$adresses = @{}
foreach ($cle in 'CELERY_BROKER_URL', 'CHANNEL_LAYERS_REDIS_URL', 'CACHE_REDIS_URL') {
    $ligne = Select-String -Path $envFile -Pattern "^\s*$cle\s*=" | Select-Object -First 1
    if (-not $ligne) { throw "$cle absent de $envFile" }
    $valeur = ($ligne.Line -split '=', 2)[1].Trim().Trim('"').Trim("'")
    if ($valeur -notmatch '^redis://:(?<mdp>[^@]+)@(?<hote>[^:/]+):(?<port>\d+)/(?<db>\d+)$') { throw "$cle : adresse Redis inattendue" }
    $adresses[$cle] = [pscustomobject]@{ Hote = $Matches.hote; Port = [int]$Matches.port; Db = $Matches.db; Mdp = [Uri]::UnescapeDataString($Matches.mdp) }
}
foreach ($cle in $adresses.Keys) {
    $a = $adresses[$cle]
    if ($a.Hote -ne '127.0.0.1' -or $a.Port -ne $Port) { throw "$cle vise $($a.Hote):$($a.Port) et non 127.0.0.1:$Port : corriger api\.env d'abord." }
}
$password = $adresses['CELERY_BROKER_URL'].Mdp
if (@($adresses.Values | Where-Object { $_.Mdp -ne $password }).Count -gt 0) { throw 'Les trois adresses Redis du .env n''ont pas le même mot de passe.' }
if ($password.Length -lt 16) { throw 'Mot de passe Redis trop court (16 caractères minimum).' }
if ($password.Contains([string][char]34) -or $password.Contains([string][char]92) -or ($password.ToCharArray() | Where-Object { [char]::IsWhiteSpace($_) })) { throw 'Le mot de passe Redis ne doit contenir ni guillemet, ni antislash, ni espace.' }

$existing = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
$listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
if ($listener -and -not $existing) { throw "Le port $Port est déjà utilisé (PID $($listener[0].OwningProcess))." }

if ($DryRun) {
    Write-Step "Simulation : rien n'a été modifié."
    Write-Step ("  .env : Celery base {0}, temps réel base {1}, cache base {2}, sur 127.0.0.1:{3}, mot de passe identique ({4} caractères)" -f `
        $adresses['CELERY_BROKER_URL'].Db, $adresses['CHANNEL_LAYERS_REDIS_URL'].Db, $adresses['CACHE_REDIS_URL'].Db, $Port, $password.Length)
    Write-Step ("  Binaires : {0} -> {1}\bin" -f $SourceDir, $InstallDir)
    Write-Step ("  Service : {0} ({1}) ; port {2} libre : {3}" -f $ServiceName, $(if ($existing) { 'mis à jour' } else { 'créé' }), $Port, $(if ($listener) { 'non (tenu par le service)' } else { 'oui' }))
    $depSigrh = @((Get-Service SIGRH).ServicesDependedOn | ForEach-Object Name) + $ServiceName | Select-Object -Unique
    Write-Step ("  Dépendances : SIGRH -> {0} ; SIGRH-Celery et SIGRH-Celery-Beat -> {1}" -f ($depSigrh -join ', '), $ServiceName)
    Write-Step ("  Redémarrés ensuite : {0}" -f ($servicesSigrh -join ', '))
    return
}

# --- Installation ---------------------------------------------------------------------------------------------------
Write-Step 'Arrêt du service existant (si présent)'
if ($existing -and $existing.Status -ne 'Stopped') { Stop-Service -Name $ServiceName -Force; Start-Sleep -Seconds 2 }

Write-Step "Copie des binaires vers $InstallDir\bin"
$bin = Join-Path $InstallDir 'bin'
$data = Join-Path $InstallDir 'data'
$logs = Join-Path $InstallDir 'logs'
New-Item -ItemType Directory -Force -Path $bin, $data, $logs | Out-Null
Copy-Item (Join-Path $SourceDir '*.exe'), (Join-Path $SourceDir '*.dll') -Destination $bin -Force

Write-Step 'Écriture de la configuration'
$conf = Join-Path $InstallDir 'redis.conf'
Remove-Item -LiteralPath $conf -Force -ErrorAction SilentlyContinue
# Chemins RELATIFS au dossier du service (AppDirectory = $InstallDir) : le build Windows de Redis (msys2) ne comprend
# pas les chemins Windows absolus.
@"
# Géré par SIGRH-MPEEP/api/deploiement/install-redis-sigrh.ps1 — ne pas éditer à la main.
bind 127.0.0.1
protected-mode yes
port $Port
requirepass "$password"
dir "data"
appendonly yes
appendfsync everysec
save 900 1
save 300 100
maxmemory $MaxMemory
maxmemory-policy volatile-lru
databases 16
rename-command FLUSHALL ""
rename-command FLUSHDB ""
rename-command CONFIG ""
rename-command DEBUG ""
"@ | Set-Content -LiteralPath $conf -Encoding ASCII

# Le fichier contient le secret : lecture réservée à SYSTEM (S-1-5-18) et aux administrateurs (S-1-5-32-544).
icacls $conf /inheritance:r /grant:r '*S-1-5-18:(R)' '*S-1-5-32-544:(F)' | Out-Null

Write-Step "Service NSSM « $ServiceName »"
if (-not $existing) {
    & $nssm install $ServiceName (Join-Path $bin 'redis-server.exe') 'redis.conf' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'nssm install a échoué' }
} else {
    & $nssm set $ServiceName Application (Join-Path $bin 'redis-server.exe') | Out-Null
    & $nssm set $ServiceName AppParameters 'redis.conf' | Out-Null
}
& $nssm set $ServiceName AppDirectory $InstallDir | Out-Null
& $nssm set $ServiceName DisplayName 'Redis (dédié SIGRH)' | Out-Null
& $nssm set $ServiceName Description "Redis 127.0.0.1:$Port, mot de passe requis — cache, temps réel et Celery de SIGRH uniquement." | Out-Null
& $nssm set $ServiceName Start SERVICE_AUTO_START | Out-Null
& $nssm set $ServiceName AppExit Default Restart | Out-Null
& $nssm set $ServiceName AppRestartDelay 3000 | Out-Null
& $nssm set $ServiceName AppStdout (Join-Path $logs 'redis-stdout.log') | Out-Null
& $nssm set $ServiceName AppStderr (Join-Path $logs 'redis-stderr.log') | Out-Null
& $nssm set $ServiceName AppRotateFiles 1 | Out-Null
& $nssm set $ServiceName AppRotateOnline 1 | Out-Null
& $nssm set $ServiceName AppRotateBytes 5242880 | Out-Null

Write-Step 'Démarrage de Redis'
Start-Service -Name $ServiceName
$ok = $false
for ($i = 0; $i -lt 15; $i++) {
    Start-Sleep -Seconds 1
    $env:REDISCLI_AUTH = $password
    $pong = & (Join-Path $bin 'redis-cli.exe') -h 127.0.0.1 -p $Port ping 2>$null
    Remove-Item Env:\REDISCLI_AUTH -ErrorAction SilentlyContinue
    if ($pong -eq 'PONG') { $ok = $true; break }
}
if (-not $ok) { throw "Redis ne répond pas au PING (voir $logs)." }
Write-Step "PONG sur 127.0.0.1:$Port"

# --- Rebranchement des services SIGRH ----------------------------------------------------------------------------
Write-Step 'Dépendances des services SIGRH'
$depSigrh = @((Get-Service SIGRH).ServicesDependedOn | ForEach-Object Name | Where-Object { $_ -ne 'Redis' }) + $ServiceName | Select-Object -Unique
& $nssm set SIGRH DependOnService @depSigrh | Out-Null
& $nssm set SIGRH-Celery DependOnService $ServiceName | Out-Null
& $nssm set SIGRH-Celery-Beat DependOnService $ServiceName | Out-Null

Write-Step 'Redémarrage de SIGRH, SIGRH-Celery et SIGRH-Celery-Beat'
Restart-Service -Name SIGRH -Force
foreach ($nom in 'SIGRH-Celery', 'SIGRH-Celery-Beat') {
    $s = Get-Service -Name $nom
    if ($s.Status -eq 'Running') { Restart-Service -Name $nom -Force } else { Start-Service -Name $nom }
}
Start-Sleep -Seconds 3
Get-Service (@($ServiceName) + $servicesSigrh) | Format-Table Name, Status, StartType -AutoSize
foreach ($nom in $servicesSigrh) {
    Write-Host ("  {0} dépend de : {1}" -f $nom, (((Get-Service $nom).ServicesDependedOn | ForEach-Object Name) -join ', '))
}
