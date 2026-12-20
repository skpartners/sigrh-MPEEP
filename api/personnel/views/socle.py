"""Éléments communs aux vues : exercice, instantané et petites fonctions partagées."""

import re


from ..models import (
    Agent,
    EntiteTutelle,
    SnapshotExercice,
)
from ..adhesion import adhesion_complete
from ..utilisateurs import acces_menu
from ..secretariat import peut_secretariat



EXERCICE = 2026


# Textes d'accueil seulement : aucun chiffre. Les indicateurs sont toujours lus dans les registres.
SNAPSHOT_PAR_DEFAUT = {
    "accueil": {
        "titre": "Système intégré de gestion des ressources humaines du Portefeuille de l'État",
        "chapo": "Le socle numérique unifié pour le pilotage des carrières, le suivi des actes administratifs, l'action sociale et le développement des compétences des agents.",
        "piliers": [
            {
                "code": "SD-01", "titre": "Sous-direction de la gestion des carrières",
                "texte": "Cycle statutaire de l'agent, de l'affectation à la liquidation des droits à pension.",
                "points": ["Référentiel matriculaire unique", "Avancements d'échelon et reclassements", "Départs à la retraite (GPEC)", "Mutations"],
                "lien": "/app/carrieres",
            },
            {
                "code": "SD-02", "titre": "Sous-direction de l'action sociale",
                "texte": "Prévoyance, santé et soutien matériel aux agents.",
                "points": ["Aides exceptionnelles et secours", "Prêts d'équipement et logement", "Médecine du travail"],
                "lien": "/app/action-sociale",
            },
            {
                "code": "SD-03", "titre": "Sous-direction de la formation continue",
                "texte": "Compétences managériales et perfectionnement des agents.",
                "points": ["Besoins annuels de formation", "Cycles de formation", "Dossier de formation de l'agent", "Plan de formation"],
                "lien": "/app/formation",
            },
        ],
    },
    "dashboard": {},
    "carriere": {
        "titre": "Sous-direction de la gestion des carrières",
        "chapo": "Pilotage des actes, des avancements et des mouvements du ministère.",
    },
    "modules": {
        "social": {"titre": "Sous-direction de l'action sociale", "chapo": "Aides, prêts et secours des agents."},
        "formation": {"titre": "Sous-direction de la formation continue", "chapo": "Plans de formation et certifications."},
        "carriere": {"titre": "Actes de carrière", "chapo": "Arrêtés, mutations et disponibilités."},
    },
}


def _snapshot() -> SnapshotExercice:
    snap, _cree = SnapshotExercice.objects.get_or_create(annee=EXERCICE, defaults=SNAPSHOT_PAR_DEFAUT)
    return snap


MOTS_VIDES = {"de", "des", "du", "la", "le", "les", "l", "d", "et", "a", "au", "aux", "en"}


NIVEAUX_COURRIER = {"direction-centrale", "sous-direction", "service"}


def _sigle_structure(structure) -> str:
    """Sigle d'une structure : son code s'il est déjà un sigle, sinon les initiales de son nom."""
    if "-" not in structure.code and len(structure.code) <= 6:
        return structure.code.upper()
    mots = re.split(r"[\s'’\-]+", structure.nom)
    return "".join(mot[0] for mot in mots if mot and mot.lower() not in MOTS_VIDES).upper()


def _sigle_libelle(libelle: str) -> str:
    """Sigle d'une structure connue par son seul libellé : le libellé s'il en est déjà un, sinon les initiales de ses mots."""
    texte = (libelle or "").strip()
    if not texte or texte.upper() == "NULL":
        return ""
    if " " not in texte and len(texte) <= 6:
        return texte.upper()
    return "".join(mot[0] for mot in re.split(r"[\s'’\-]+", texte) if mot and mot.lower() not in MOTS_VIDES).upper()


def _reference_courrier(user) -> dict:
    """Éléments du numéro de courrier : sigle du ministère, hiérarchie de la structure de l'imprimeur, ses initiales."""
    chaine = []
    structure = user.profil.structure
    while structure is not None:
        if structure.niveau in NIVEAUX_COURRIER and structure.code != "cabinet":
            chaine.insert(0, _sigle_structure(structure))
        structure = structure.parent
    if not chaine:
        # Compte sans structure de rattachement (administrateur…) : le numéro suit la direction, la sous-direction et le service de sa fiche agent.
        agent = Agent.objects.filter(matricule=user.username).only("direction", "sous_direction", "service").first()
        if agent is not None:
            chaine = [sigle for sigle in (_sigle_libelle(agent.direction), _sigle_libelle(agent.sous_direction), _sigle_libelle(agent.service)) if sigle]
    initiales = "".join(mot[0] for mot in f"{user.last_name} {user.first_name}".split() if mot).lower()
    return {"structures": chaine, "initiales": initiales}


def _est_drh_utilisateur(user) -> bool:
    from ..planification import _est_drh

    return _est_drh(user)


def _me(user, request) -> dict:
    profil = user.profil
    signature = ""
    if profil.signature:
        signature = profil.signature.url
    agent = Agent.objects.filter(matricule=user.username).only("photo").first()
    return {
        "matricule": user.username,
        "nom": user.last_name,
        "prenoms": user.first_name,
        "nom_complet": user.get_full_name(),
        "fonction": profil.fonction,
        "signature_url": signature,
        "photo_url": agent.photo.url if agent and agent.photo else "",
        "administrateur": bool(profil.administrateur),
        "adhesion_complete": adhesion_complete(user),
        "mot_de_passe_a_changer": profil.mot_de_passe_a_changer,
        "reference_courrier": _reference_courrier(user),
        "drh": _est_drh_utilisateur(user),
        "secretariat": peut_secretariat(user),
        "encadrant": _encadrant(user, profil),
        "direction": _direction(user, profil),
        "acces": acces_menu(profil),
    }


def _direction(user, profil) -> str:
    """La direction de l'utilisateur, affichée au-dessus du titre des pages : la direction centrale qui contient sa
    structure, à défaut sa direction générale, sinon la direction de sa fiche agent (compte sans structure)."""
    # Une direction saisie sous son sigle est rendue en toutes lettres quand le sigle est connu.
    from ..normalisation import nom_complet_structure

    generale = ""
    structure = profil.structure
    while structure is not None:
        if structure.niveau == EntiteTutelle.Niveau.DIRECTION_CENTRALE:
            return nom_complet_structure(structure.nom)
        if structure.niveau == EntiteTutelle.Niveau.DIRECTION_GENERALE and not generale:
            generale = nom_complet_structure(structure.nom)
        structure = structure.parent
    if generale:
        return generale
    agent = Agent.objects.filter(matricule=user.username).only("direction").first()
    return nom_complet_structure(agent.direction) if agent is not None else ""


def _encadrant(user, profil) -> bool:
    """Ouvre « Mon équipe » dans Mon espace : l'utilisateur encadre quelqu'un, ou tient un rôle qui vise les demandes."""
    from ..demande_acte import ROLES_CHEF
    from ..models import Profil

    return profil.role in ROLES_CHEF or Profil.objects.filter(superieur=user).exists()
