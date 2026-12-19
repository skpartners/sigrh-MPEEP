# Planifie la supervision externe de SIGRH : toutes les 5 minutes, contrôle des services Windows, de l'API et du disque.
# Elle complète l'alerte interne (tâche Celery « surveiller-sante », qui prévient les administrateurs dans l'application) :
# si l'API ou Celery tombent, seule une surveillance extérieure à l'application peut encore le dire.
# En cas d'anomalie : une ligne dans api\logs\supervision.log et un événement d'erreur dans le journal Windows (Application, source SIGRH).
# Pour recevoir un courriel ou un message, brancher le journal d'événements sur l'outil de supervision de la DSI (décision ouverte).
# À lancer dans une console administrateur.

param([int]$Minutes = 5)

$ErrorActionPreference = "Stop"
$app = Split-Path -Parent $PSScriptRoot
$journal = Join-Path $app "logs\supervision.log"
New-Item -ItemType Directory -Force -Path (Split-Path $journal) | Out-Null
if (-not [System.Diagnostics.EventLog]::SourceExists("SIGRH")) { New-EventLog -LogName Application -Source SIGRH }

$controle = @'
$ErrorActionPreference = "Continue"
$anomalies = @()
foreach ($nom in "SIGRH", "SIGRH-Celery", "SIGRH-Celery-Beat", "SIGRH-Redis") {
    $s = Get-Service -Name $nom -ErrorAction SilentlyContinue
    if (-not $s -or $s.Status -ne "Running") { $anomalies += "service $nom arrêté ou absent" }
}
$hote = ((Select-String -Path "__APP__\.env" -Pattern '^DJANGO_ALLOWED_HOSTS=(.*)$').Matches[0].Groups[1].Value -split ",")[0].Trim().TrimStart(".")
if (-not $hote) { $hote = "127.0.0.1" }
$corps = curl.exe -s -m 15 -H "Host: $hote" "http://127.0.0.1:8081/sigrh/api/v1/health/detail/"
try {
    $etat = $corps | ConvertFrom-Json
    if ($etat.status -ne "ok") { $anomalies += "santé $($etat.status) : " + (($etat.composants.PSObject.Properties | Where-Object { $_.Value -eq 'ko' }).Name -join ', ') }
} catch { $anomalies += "API injoignable ou illisible sur 127.0.0.1:8081" }
$disque = Get-PSDrive -Name (Split-Path -Qualifier "__APP__").TrimEnd(":")
if ($disque.Free -lt 2GB) { $anomalies += ("disque presque plein : {0:N1} Go libres" -f ($disque.Free / 1GB)) }
if ($anomalies.Count -gt 0) {
    $ligne = "{0:yyyy-MM-dd HH:mm:ss} ANOMALIE {1}" -f (Get-Date), ($anomalies -join " ; ")
    Add-Content -Encoding UTF8 "__JOURNAL__" $ligne
    Write-EventLog -LogName Application -Source SIGRH -EntryType Error -EventId 4001 -Message $ligne
}
'@
$controle = $controle.Replace("__APP__", $app).Replace("__JOURNAL__", $journal)
$script = Join-Path $app "logs\superviser.ps1"
Set-Content -Path $script -Value $controle -Encoding UTF8

$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$script`""
$declencheur = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $Minutes)
$reglages = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "SIGRH-Supervision" -Action $action -Trigger $declencheur -Settings $reglages -User "SYSTEM" -RunLevel Highest -Force | Out-Null
Write-Host "Supervision planifiée toutes les $Minutes minutes. Journal : $journal"
