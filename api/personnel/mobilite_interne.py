"""Mobilité interne : répondre à un déficit de la situation optimale par un agent déjà en place ailleurs.

Pour chaque emploi en déficit dans une structure, on propose les agents sans poste cartographié des autres structures où ce
même emploi est en surplus. La mutation se demande par le circuit existant ; la page suit aussi les mutations et les
disponibilités en cours.
"""

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .besoins import _est_pilote
from .besoins_fichier import _structures_de_saisie
from .cartographie import MESSAGE_REFUS
from .models import Agent, EntiteTutelle, Mutation, PositionAdministrative
from .rattachement import normaliser, structure_de, structures_par_nom
from .positions import en_activite, position_row
from .situation_optimale import SANS_EMPLOI, calculer


def propositions(structures) -> list[dict]:
    """Les déficits des structures données, chacun avec les agents qui pourraient le combler."""
    toutes = list(EntiteTutelle.objects.exclude(niveau=EntiteTutelle.Niveau.MINISTERE).order_by("ordre", "nom"))
    situation = {item["id"]: item for item in calculer(toutes)["structures"]}
    # Pour chaque emploi, les agents disponibles : sans poste, dans une structure cartographiée où l'emploi est en surplus.
    disponibles: dict[str, list[dict]] = {}
    for item in situation.values():
        surplus = {normaliser(ligne["emploi"]): ligne["ecart"] for ligne in item["lignes"] if ligne["ecart"] > 0 and ligne["prevus"] > 0}
        for agent in item["agents_sans_poste"]:
            cle = normaliser(agent["emploi"])
            if cle in surplus and agent["emploi"]:
                disponibles.setdefault(cle, []).append({**agent, "origine": item["nom"], "origine_id": item["id"]})
    resultat = []
    for structure in structures:
        item = situation.get(structure.id)
        if item is None:
            continue
        for ligne in item["lignes"]:
            if ligne["ecart"] >= 0 or ligne["prevus"] == 0 or ligne["emploi"] == SANS_EMPLOI:
                continue
            candidats = [agent for agent in disponibles.get(normaliser(ligne["emploi"]), []) if agent["origine_id"] != structure.id]
            resultat.append({
                "structure": {"id": structure.id, "nom": structure.nom},
                "emploi": ligne["emploi"],
                "manque": -ligne["ecart"],
                "candidats": candidats,
            })
    resultat.sort(key=lambda proposition: (0 if proposition["candidats"] else 1, -proposition["manque"], proposition["structure"]["nom"]))
    return resultat


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def mobilite_interne(request):
    structures = _structures_de_saisie(request.user)
    if not structures:
        return Response({"detail": MESSAGE_REFUS}, status=403)
    from .demande_acte import PorteeValideurs
    from .mutations import ligne as ligne_mutation

    peut_demander = _est_pilote(request.user)
    agents, choix = [], []
    if peut_demander:
        # De quoi demander une mutation hors de tout écart : n'importe quel agent vers n'importe quelle structure.
        par_nom = structures_par_nom()
        for agent in en_activite(Agent.objects.order_by("nom", "prenoms")):
            entite = structure_de(agent, par_nom)
            agents.append({"matricule": agent.matricule, "nom_complet": agent.nom_complet, "structure": entite.nom if entite else agent.structure})
        choix = [{"id": entite.id, "nom": entite.nom} for entite in EntiteTutelle.objects.exclude(niveau=EntiteTutelle.Niveau.MINISTERE).order_by("ordre", "nom")]
    portee = PorteeValideurs()
    mutations = Mutation.objects.select_related("agent", "demande", "structure_demandee", "demandeur")
    # Toutes les formes de mobilité hors mutation : détachement, mise à disposition, disponibilité, hors-cadre (pas l'exclusion disciplinaire).
    positions = PositionAdministrative.objects.exclude(type=PositionAdministrative.Type.EXCLUSION).select_related("agent")
    return Response({
        # Seule la DRH (et l'administrateur) demande une mutation ; le gestionnaire RH consulte les candidats.
        "peut_demander": peut_demander,
        "agents": agents,
        "structures": choix,
        "propositions": propositions(structures),
        "mutations": [ligne_mutation(item, portee) for item in mutations[:100]],
        "positions": [
            {**position_row(position), "agent": {"matricule": position.agent.matricule, "nom_complet": position.agent.nom_complet}}
            for position in positions[:200]
        ],
    })
