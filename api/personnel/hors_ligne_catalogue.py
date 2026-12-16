"""Ce qu'un rôle peut faire sans connexion.

Chaque saisie peut attendre le retour du réseau ; les réglages de sécurité et les comptes exigent la connexion
(voir `hors_ligne_rejeu.INTERDITES`). Le catalogue ne dépend d'aucun modèle (le modèle `RoleMatrice` s'en sert pour sa valeur par défaut).
"""

from __future__ import annotations

LECTURE = "lecture"
NOTIFICATION = "notification"
CONGE = "conge"
ACTE = "acte"
DOSSIER = "dossier"
FICHIER = "fichier"
SAISIE = "saisie"

# (code, libellé, explication montrée dans les paramètres). L'ordre est celui des colonnes.
CAPACITES: tuple[tuple[str, str, str], ...] = (
    (LECTURE, "Consulter", "Garde sur l'appareil, chiffrée, une copie des écrans déjà ouverts. Sans cette case, rien n'est conservé."),
    (NOTIFICATION, "Notifications", "Marquer des notifications comme lues."),
    (CONGE, "Congés", "Déposer une demande de congé et planifier son calendrier de congés."),
    (ACTE, "Actes", "Demander un acte administratif (attestation, certificat…)."),
    (DOSSIER, "Dossier", "Mettre à jour les informations du dossier : profil, enfants, diplômes."),
    (
        FICHIER,
        "Pièces jointes",
        "Joindre un fichier (pièce, diplôme, photo). Il reste chiffré sur l'appareil et n'est envoyé, puis analysé par l'antivirus, qu'au retour de la connexion.",
    ),
    (SAISIE, "Validations et gestion", "Valider, signer, suivre un acte et saisir dans les écrans de gestion. Chaque action est revérifiée par le serveur à son envoi."),
)

CODES = tuple(code for code, _libelle, _aide in CAPACITES)


def capacites_defaut() -> list[str]:
    """Tout est permis par défaut : le retrait se décide dans les paramètres, rôle par rôle."""
    return list(CODES)


def normaliser(capacites) -> list[str]:
    """Garde uniquement les capacités connues, dans l'ordre du catalogue et sans doublon."""
    voulues = set(capacites or [])
    return [code for code in CODES if code in voulues]
