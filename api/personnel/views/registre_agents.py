"""Registre des agents : liste, export de la situation et import."""


from django.db.models import Q
from django.utils import timezone
from django.http import HttpResponse
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..taches import en_arriere_plan
from ..models import (
    Agent,
)
from ..limites import plafond_lourd
from ..utilisateurs import perimetre_matricules
from ..present import (
    agent_brief,
)



@api_view(["GET"])
@permission_classes([IsAuthenticated])
def agents(request):
    from ..positions import echeances_en_cours, synchroniser_tous

    from ..visibilite import hors_administrateur

    synchroniser_tous()
    query = str(request.query_params.get("q") or "").strip()
    rows = hors_administrateur(Agent.objects.all())
    matricules = perimetre_matricules(request.user)
    if matricules is not None:
        rows = rows.filter(matricule__in=matricules)
    if query:
        # Chaque mot saisi doit se retrouver quelque part (nom, prénoms, matricule) : ni l'ordre ni la casse ne comptent.
        for mot in query.replace(",", " ").split():
            rows = rows.filter(Q(nom__icontains=mot) | Q(prenoms__icontains=mot) | Q(matricule__icontains=mot))
    echeances = echeances_en_cours()
    from ..positions import details_activite

    liste = list(rows.distinct())
    details = details_activite(liste)
    return Response([{**agent_brief(agent), "situation_detail": details.get(agent.matricule, ""), **echeances.get(agent.matricule, {})} for agent in liste])


POSITIONS_EXPORT = {
    "toutes": "Effectif du personnel",
    "activite": "Personnel en activité",
    "detachement": "Personnel en détachement ou mis à disposition",
    "disponibilite": "Personnel en disponibilité",
}


# Somme proche de la largeur utile d'une A4 en paysage : Ctrl+P tient les 18 colonnes sur une page.
_LARGEURS_EXPORT = [12, 18, 12, 14, 14, 13, 12, 13, 11, 12, 10, 8, 12, 12, 12, 13, 12, 12]


NOMS_EXPORT = {
    "toutes": "effectif-du-personnel",
    "activite": "personnel-en-activite",
    "detachement": "personnel-en-detachement",
    "disponibilite": "personnel-en-disponibilite",
}


_NIVEAUX_EXPORT = ("Structure", "Direction", "Sous-direction", "Service")


_VIDE_EXPORT = "Non renseignée"


def _date_export(valeur: str) -> str:
    """Date du classeur, au format affiché dans la fiche (jj/mm/aaaa). Une année seule reste telle quelle."""
    if len(valeur) == 10 and valeur[4] == "-" and valeur[7] == "-":
        annee, mois, jour = valeur.split("-")
        return f"{jour}/{mois}/{annee}"
    return valeur


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@plafond_lourd
def exporter_situation(request):
    """Classeur Excel des agents d'une position (ou de tout l'effectif), dans le périmètre de la personne connectée."""
    from ..classeur import habiller
    from ..positions import details_activite, famille_position, synchroniser_tous
    from ..rattachement import index_directions_centrales
    from ..visibilite import hors_administrateur

    position = str(request.query_params.get("position") or "toutes")
    if position not in POSITIONS_EXPORT:
        return Response({"detail": "Choisissez une position à exporter."}, status=400)
    synchroniser_tous()
    rows = hors_administrateur(Agent.objects.order_by("nom", "prenoms"))
    matricules = perimetre_matricules(request.user)
    if matricules is not None:
        rows = rows.filter(matricule__in=matricules)
    agents = [agent for agent in rows if position == "toutes" or famille_position(agent.situation) == position]
    directions = index_directions_centrales()
    details = details_activite(agents)
    entetes = [
        "Matricule", "Nom et prénoms", "Structure", "Direction", "Sous-Direction", "Service", "Lieu de Travail",
        "Emploi", "Type d'agent", "Mode Recrutement", "Catégorie", "Grade",
        "Date de première prise de service (Fonction Publique)", "Date de prise de service dans le ministère",
        "Date de prise de service dans l'emploi", "Fonction", "Date de prise de service dans la fonction", "Position",
    ]
    lignes, niveaux = _lignes_hierarchiques(agents, directions, details)
    titre = POSITIONS_EXPORT[position]
    contenu = habiller([{
        "nom": "Agents", "titre": f"SIGRH  ·  {titre}",
        "sous_titre": f"{len(agents)} agent{'s' if len(agents) > 1 else ''} · export du {timezone.localdate().strftime('%d/%m/%Y')}",
        "notice": "Classement hiérarchique : structure, puis direction, sous-direction et service. Dans Excel, les boutons à gauche replient chaque niveau.",
        "lignes": [entetes, *lignes], "niveaux": niveaux, "paysage": True, "imprimer": True,
        "largeurs": _LARGEURS_EXPORT,
    }])
    reponse = HttpResponse(contenu, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    reponse["Content-Disposition"] = f'attachment; filename="{NOMS_EXPORT[position]}-{timezone.localdate().isoformat()}.xlsx"'
    return reponse


def _rang_export(valeur: str) -> str:
    return (valeur or "").strip() or _VIDE_EXPORT


def _tri_export(valeur: str):
    return (valeur == _VIDE_EXPORT, valeur.casefold())


def _effectif_export(noeud, reste: int) -> int:
    if reste == 0:
        return len(noeud)
    return sum(_effectif_export(enfant, reste - 1) for enfant in noeud.values())


def _groupe_export(niveau: int, noms: list[str], effectif: int) -> list:
    unite = "agent" if effectif == 1 else "agents"
    ligne = [""] * 18
    ligne[0] = f"{_NIVEAUX_EXPORT[niveau]}  ·  {noms[niveau]}  ·  {effectif} {unite}"
    return ligne


def _ligne_agent_export(agent, structure: str, direction: str, sous: str, service: str, details: dict) -> list:
    from ..positions import famille_position
    from ..present import _categorie_statutaire, _date_premiere_prise

    detail = details.get(agent.matricule, "")
    position_affichee = f"En activité · {detail}" if detail and famille_position(agent.situation) == "activite" else agent.situation
    return [
        agent.matricule, agent.nom_complet, structure, direction, sous, service, agent.localisation, agent.emploi,
        agent.type_agent, agent.mode_recrutement, _categorie_statutaire(agent.grade, agent.categorie), agent.grade,
        _date_export(_date_premiere_prise(agent)),
        _date_export(agent.prise_service_ministere.isoformat() if agent.prise_service_ministere else ""),
        _date_export(agent.prise_service_emploi.isoformat() if agent.prise_service_emploi else ""),
        agent.fonction,
        _date_export(agent.prise_service_fonction.isoformat() if agent.prise_service_fonction else ""),
        position_affichee,
    ]


def _lignes_hierarchiques(agents, directions, details) -> tuple[list, list]:
    """Lignes de regroupement puis agents, du haut de l'organigramme vers le service."""
    from ..rattachement import direction_centrale

    arbre: dict = {}
    for agent in agents:
        structure = _rang_export(direction_centrale(agent, directions))
        direction = _rang_export(agent.direction)
        sous = _rang_export(agent.sous_direction)
        service = _rang_export(agent.service)
        arbre.setdefault(structure, {}).setdefault(direction, {}).setdefault(sous, {}).setdefault(service, []).append(agent)
    lignes, niveaux = [], []
    for structure in sorted(arbre, key=_tri_export):
        directions_map = arbre[structure]
        lignes.append(_groupe_export(0, [structure], _effectif_export(directions_map, 3)))
        niveaux.append(0)
        for direction in sorted(directions_map, key=_tri_export):
            sous_map = directions_map[direction]
            lignes.append(_groupe_export(1, [structure, direction], _effectif_export(sous_map, 2)))
            niveaux.append(1)
            for sous in sorted(sous_map, key=_tri_export):
                services = sous_map[sous]
                lignes.append(_groupe_export(2, [structure, direction, sous], _effectif_export(services, 1)))
                niveaux.append(2)
                for service in sorted(services, key=_tri_export):
                    groupe = services[service]
                    lignes.append(_groupe_export(3, [structure, direction, sous, service], len(groupe)))
                    niveaux.append(3)
                    for agent in sorted(groupe, key=lambda item: item.nom_complet.casefold()):
                        lignes.append(_ligne_agent_export(agent, structure, direction, sous, service, details))
                        niveaux.append(4)
    return lignes, niveaux


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def modele_import_agents(_request):
    from ..import_agents import modele

    contenu = modele()
    reponse = HttpResponse(
        contenu,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    reponse["Content-Disposition"] = 'attachment; filename="modele-dossiers-agents.xlsx"'
    return reponse


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
@en_arriere_plan("Import des agents")
def importer_agents(request):
    from ..import_agents import ImportInvalide, importer

    fichier = request.FILES.get("fichier")
    if fichier is None:
        return Response({"detail": "Choisissez un classeur Excel (.xlsx)."}, status=400)
    if fichier.size > 5 * 1024 * 1024:
        return Response({"detail": "Le classeur dépasse 5 Mo."}, status=400)
    try:
        return Response(importer(fichier.read(), request.user))
    except ImportInvalide as exc:
        corps = {"detail": exc.message}
        if exc.erreurs:
            corps["erreurs"] = exc.erreurs
        return Response(corps, status=400)
