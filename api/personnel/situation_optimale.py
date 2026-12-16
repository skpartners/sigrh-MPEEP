"""Situation optimale : la cartographie des postes rapprochée des agents réellement en place, structure par structure.

Un agent est rattaché à la structure la plus précise de son dossier (service, sous-direction, direction). Pour chaque structure
et chaque emploi, l'écart est l'effectif en place moins les postes prévus : négatif, il manque des agents ; positif, il y en a
trop. Le gestionnaire s'en sert pour choisir sa réponse : mobilité interne, formation, puis recrutement.
"""

from collections import defaultdict

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .besoins_fichier import _structures_de_saisie
from .cartographie import MESSAGE_REFUS
from .models import Agent, PosteTravail
from .positions import en_activite
from .rattachement import normaliser, structure_de, structures_par_nom

SANS_EMPLOI = "Emploi non précisé"


def _statut(prevus: int, ecart: int) -> str:
    if prevus == 0:
        return "non_cartographiee"
    return "conforme" if ecart == 0 else ("deficit" if ecart < 0 else "surplus")


def calculer(structures) -> dict:
    """Le rapprochement pour les structures données, sur tous les agents en activité."""
    ids = {structure.id for structure in structures}
    par_nom = structures_par_nom()
    agents_par_structure: dict[int, list[Agent]] = defaultdict(list)
    for agent in en_activite(Agent.objects.all()):
        entite = structure_de(agent, par_nom)
        if entite is not None and entite.id in ids:
            agents_par_structure[entite.id].append(agent)
    postes_par_structure: dict[int, list[PosteTravail]] = defaultdict(list)
    for poste in PosteTravail.objects.filter(structure_id__in=ids).select_related("emploi", "titulaire"):
        postes_par_structure[poste.structure_id].append(poste)

    # Emplois en surplus, toutes structures confondues : la mobilité interne s'y appuie pour un emploi en déficit ailleurs.
    lignes_par_structure: dict[int, dict[str, dict]] = {}
    surplus_total: dict[str, int] = defaultdict(int)
    for structure in structures:
        lignes: dict[str, dict] = {}
        for poste in postes_par_structure.get(structure.id, []):
            libelle = poste.emploi.libelle if poste.emploi_id else SANS_EMPLOI
            ligne = lignes.setdefault(libelle, {"emploi": libelle, "prevus": 0, "en_place": 0})
            ligne["prevus"] += 1
        cles = {normaliser(libelle): libelle for libelle in lignes}
        for agent in agents_par_structure.get(structure.id, []):
            libelle = cles.get(normaliser(agent.emploi)) or (agent.emploi.strip() or SANS_EMPLOI)
            ligne = lignes.setdefault(libelle, {"emploi": libelle, "prevus": 0, "en_place": 0})
            ligne["en_place"] += 1
        for ligne in lignes.values():
            ligne["ecart"] = ligne["en_place"] - ligne["prevus"]
            if ligne["ecart"] > 0 and ligne["prevus"] > 0 and ligne["emploi"] != SANS_EMPLOI:
                surplus_total[normaliser(ligne["emploi"])] += ligne["ecart"]
        lignes_par_structure[structure.id] = lignes

    resultat, totaux = [], {"structures": 0, "cartographiees": 0, "postes": 0, "en_place": 0, "deficit": 0, "surplus": 0}
    for structure in structures:
        postes = postes_par_structure.get(structure.id, [])
        agents = agents_par_structure.get(structure.id, [])
        titulaires = {poste.titulaire_id for poste in postes if poste.titulaire_id}
        lignes = sorted(lignes_par_structure[structure.id].values(), key=lambda ligne: (ligne["ecart"], ligne["emploi"]))
        for ligne in lignes:
            ligne["statut"] = _statut(ligne["prevus"], ligne["ecart"]) if ligne["prevus"] else "hors_cartographie"
            ligne["disponible_ailleurs"] = 0
            if ligne["ecart"] < 0 and ligne["emploi"] != SANS_EMPLOI:
                # Le surplus des autres structures, sans compter celui de celle-ci (elle est en déficit sur cet emploi).
                ligne["disponible_ailleurs"] = surplus_total.get(normaliser(ligne["emploi"]), 0)
        deficit = sum(-ligne["ecart"] for ligne in lignes if ligne["ecart"] < 0 and ligne["prevus"])
        surplus = sum(ligne["ecart"] for ligne in lignes if ligne["ecart"] > 0 and ligne["prevus"])
        ecart = len(agents) - len(postes)
        resultat.append({
            "id": structure.id,
            "nom": structure.nom,
            "niveau": structure.niveau,
            "postes": len(postes),
            "occupes": sum(1 for poste in postes if poste.titulaire_id),
            "en_place": len(agents),
            "ecart": ecart,
            "statut": _statut(len(postes), ecart),
            "lignes": lignes,
            "postes_vacants": [{"id": poste.id, "intitule": poste.intitule, "emploi": poste.emploi.libelle if poste.emploi_id else ""} for poste in postes if not poste.titulaire_id],
            "agents_sans_poste": [
                {"matricule": agent.matricule, "nom_complet": agent.nom_complet, "emploi": agent.emploi, "fonction": agent.fonction}
                for agent in agents if agent.id not in titulaires
            ] if postes else [],
        })
        totaux["structures"] += 1
        totaux["cartographiees"] += 1 if postes else 0
        totaux["postes"] += len(postes)
        totaux["en_place"] += len(agents) if postes else 0
        totaux["deficit"] += deficit
        totaux["surplus"] += surplus
    return {"structures": resultat, "totaux": totaux}


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def situation_optimale(request):
    structures = _structures_de_saisie(request.user)
    if not structures:
        return Response({"detail": MESSAGE_REFUS}, status=403)
    return Response(calculer(structures))
