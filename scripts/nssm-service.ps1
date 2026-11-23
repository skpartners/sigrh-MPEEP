# Pilote un service NSSM. Make affiche sinon seulement « Error 3 » quand OpenService
# renvoie « Accès refusé » : ce script redit que la console administrateur est exigée.
param(
    [Parameter(Mandatory = $true)][ValidateSet("start", "stop", "restart")][string]$Action,
    [Parameter(Mandatory = $true)][string]$Service
)

$nssm = "C:\nssm\nssm.exe"
if (-not (Test-Path $nssm)) {
    Write-Host "NSSM introuvable : $nssm"
    exit 1
}

$journal = & $nssm $Action $Service 2>&1 | Out-String
if ($journal.Trim()) { Write-Host $journal.TrimEnd() }
$code = $LASTEXITCODE
if ($code -eq 0) { exit 0 }

Write-Host ""
if ($journal -match "Acc.s refus|Access is denied") {
    Write-Host "Accès refusé : ouvrir ou redémarrer le service Windows « $Service » exige une console administrateur."
    Write-Host "OpenService a refusé l'accès. La commande s'arrête (code $code) dans une console ordinaire."
    Write-Host "Ouvrez PowerShell en tant qu'administrateur, placez-vous à la racine du dépôt, puis lancez :"
    Write-Host "  make deploiement"
} else {
    Write-Host "nssm $Action $Service a échoué (code $code)."
}
exit $code
