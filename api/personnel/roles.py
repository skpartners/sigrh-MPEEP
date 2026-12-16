"""Rôles d'habilitation qui ne portent aucune responsabilité hiérarchique : ils relèvent du premier responsable de leur structure."""

ROLE_SECRETAIRE = "Secrétaire"
# Point focal des ressources humaines d'une structure : exprime ses besoins en agents. Il ne porte aucune responsabilité hiérarchique.
ROLE_GESTIONNAIRE_RH = "Gestionnaire RH"
# Service courrier (rattaché à la DAAF) : reçoit l'acte de congé signé, le date, le scanne et le remet à l'agent.
ROLE_COURRIER = "Courrier"
ROLES_SIMPLES = ("Agent", ROLE_SECRETAIRE, ROLE_GESTIONNAIRE_RH, ROLE_COURRIER)
