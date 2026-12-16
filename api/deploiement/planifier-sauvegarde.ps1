# Planifie la sauvegarde quotidienne de SIGRH et l'essai de restauration hebdomadaire (tâches Windows).
# Préalable, dans api\.env : SIGRH_SAUVEGARDE_CLE (« manage.py sauvegarder --nouvelle-cle ») et, de préférence,
# SIGRH_SAUVEGARDE_COPIE vers un disque externe. La tâche tourne sous le compte système : il ne voit pas les
# partages réseau ouverts par un utilisateur.
# À lancer dans une console administrateur.

param([string]$Heure = "13:00")

$ErrorActionPreference = "Stop"
$app = Split-Path -Parent $PSScriptRoot
$python = Join-Path $app ".venv\Scripts\python.exe"
$journal = Join-Path $app "logs\sauvegarde.log"
New-Item -ItemType Directory -Force -Path (Split-Path $journal) | Out-Null

function Register-TacheSigrh {
    param([string]$Nom, [string]$Commande, $Declencheur)
    $texte = "`$env:SIGRH_ENV_FILE='$app\.env'; `$env:PYTHONUTF8='1'; Set-Location '$app'; & '$python' manage.py $Commande 2>&1 | ForEach-Object { [string]`$_ } | Add-Content -Encoding UTF8 '$journal'; exit `$LASTEXITCODE"
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -Command `"$texte`""
    # Poste éteint à l'heure prévue : la tâche part au démarrage suivant.
    $reglages = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $Nom -Action $action -Trigger $Declencheur -Settings $reglages -User "SYSTEM" -RunLevel Highest -Force | Out-Null
}

Register-TacheSigrh "SIGRH-Sauvegarde" "sauvegarder" (New-ScheduledTaskTrigger -Daily -At $Heure)
Register-TacheSigrh "SIGRH-Essai-Restauration" "restaurer --essai" (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Friday -At ([datetime]$Heure).AddHours(1))

Write-Host "Tâches planifiées. Première sauvegarde maintenant..."
Start-ScheduledTask -TaskName "SIGRH-Sauvegarde"
Write-Host "Suivre le résultat dans $journal"
