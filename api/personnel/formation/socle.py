"""Éléments communs : exercice, validation de saisie, états et places."""

import re
from datetime import date

from django.utils import timezone
from rest_framework.response import Response

from ..models import (
    InscriptionFormation,
    SessionFormation,
)



EXERCICE = 2026


class Invalide(Exception):
    def __init__(self, message: str) -> None:
        self.message = message


def _erreur(message: str, statut: int = 400) -> Response:
    return Response({"detail": message}, status=statut)


def _texte(data, cle: str, libelle: str, longueur: int, obligatoire: bool = False) -> str:
    valeur = str(data.get(cle) or "").strip()
    if obligatoire and not valeur:
        raise Invalide(f"Le champ « {libelle} » est obligatoire.")
    if len(valeur) > longueur:
        raise Invalide(f"Le champ « {libelle} » dépasse {longueur} caractères.")
    return valeur


def _structure_agent(agent) -> str:
    """La structure des paramètres de l'agent, sinon son rattachement saisi."""
    from ..rattachement import structure_de, structures_par_nom

    entite = structure_de(agent, structures_par_nom())
    return entite.nom if entite else (agent.service or agent.sous_direction or agent.direction or agent.structure or "")


def _identifiant(valeur) -> int:
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return 0


def _entier(data, cle: str, libelle: str, minimum: int = 0, maximum: int = 10**12) -> int:
    brut = data.get(cle)
    if brut in (None, ""):
        raise Invalide(f"Le champ « {libelle} » est obligatoire.")
    try:
        valeur = int(str(brut).replace(" ", "").replace(" ", ""))
    except ValueError:
        raise Invalide(f"Le champ « {libelle} » doit être un nombre entier.") from None
    if not minimum <= valeur <= maximum:
        raise Invalide(f"Le champ « {libelle} » doit être compris entre {minimum} et {maximum}.")
    return valeur


def _date(data, cle: str, libelle: str, obligatoire: bool = False) -> date | None:
    brut = str(data.get(cle) or "").strip()
    if not brut:
        if obligatoire:
            raise Invalide(f"Le champ « {libelle} » est obligatoire.")
        return None
    try:
        return date.fromisoformat(brut)
    except ValueError:
        raise Invalide(f"Le champ « {libelle} » n'est pas une date valide.") from None


def _slug(texte: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", texte.lower().encode("ascii", "ignore").decode()).strip("-")
    return base[:32] or "module"


ETAT_SESSION = {
    "a_planifier": "À planifier",
    "planifiee": "Planifiée",
    "inscriptions_ouvertes": "Inscriptions ouvertes",
    "en_cours": "En cours",
    "terminee": "Terminée",
    "annulee": "Annulée",
}


def etat_session(session: SessionFormation, aujourd_hui: date | None = None) -> str:
    aujourd_hui = aujourd_hui or timezone.localdate()
    if session.annulee:
        return "annulee"
    if session.cloturee_le:
        return "terminee"
    if session.date_debut and session.date_debut <= aujourd_hui and (session.date_fin is None or aujourd_hui <= session.date_fin):
        return "en_cours"
    if session.ouverte and (session.inscriptions_fin is None or aujourd_hui <= session.inscriptions_fin):
        return "inscriptions_ouvertes"
    return "planifiee" if session.date_debut else "a_planifier"


ETAT_INSCRIPTION = {
    "avis_hierarchique": "Avis du chef de service",
    "controle_sd": "Contrôle SD Formation",
    "visa_drh": "Visa DRH",
    "retenue": "Retenue",
    "refusee": "Refusée",
}


def etat_inscription(inscription: InscriptionFormation) -> str:
    etape = inscription.demande.etape.lower()
    if "rejet" in etape or "refus" in etape:
        return "refusee"
    if "notifi" in etape:
        return "retenue"
    if "étape 4" in etape:
        return "visa_drh"
    if "étape 3" in etape:
        return "controle_sd"
    return "avis_hierarchique"


def _occupees(session: SessionFormation) -> int:
    """Places prises : candidatures validées par la SD (au visa DRH) ou retenues."""
    return sum(1 for i in session.inscriptions.all() if etat_inscription(i) in {"visa_drh", "retenue"})


def verifier_places(demande) -> str | None:
    """Avant que la SD ne transmette une candidature au DRH : le module ne doit pas être complet."""
    inscription = getattr(demande, "inscription_formation", None)
    if inscription is None or etat_inscription(inscription) != "controle_sd":
        return None
    session = inscription.session
    if session.annulee:
        return "Ce module est annulé."
    if _occupees(session) >= session.places:
        return f"Le module est complet ({session.places} places). Augmentez le nombre de places ou refusez la candidature."
    return None
