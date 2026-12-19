"""Tableau de bord : les états du personnel du ministère, lus en direct dans les registres.

I. Caractéristiques socio-démographiques ; II. Sorties de carrière ; III. Autres états.
Chaque état se limite au périmètre de la personne connectée.
"""

from collections import defaultdict
from datetime import date

from django.contrib.auth.models import User  # noqa: F401  (typage)
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .effectifs import FAMILLES
from .roles import ROLES_SIMPLES
from .fin_carriere import age_statutaire
from .retraite import date_depart
from .models import Agent, DossierRetraite, EmploiReferentiel, EntiteTutelle, Profil
from .rattachement import (
    chaine_retenue, entite_presentee, index_structures, libelle_presente, normaliser, structure_de, structure_presentee, structures_par_nom,
)
from .utilisateurs import perimetre_tableau_de_bord, structures_tableau_de_bord

VIDE = "Non renseigné"
PERIODE_PAR_DEFAUT = (2024, 2030)
HORIZON_PROJECTION = 10
TRANCHES = (
    ("Moins de 25 ans", 0, 24),
    ("25 à 34 ans", 25, 34),
    ("35 à 44 ans", 35, 44),
    ("45 à 54 ans", 45, 54),
    ("55 à 59 ans", 55, 59),
    ("60 ans et plus", 60, 200),
)
FAMILLES_LIBELLES = dict(FAMILLES)


def _age(naissance: date, jour: date) -> int:
    return jour.year - naissance.year - ((jour.month, jour.day) < (naissance.month, naissance.day))


def _categorie(agent: Agent) -> str:
    for valeur in (agent.grade, agent.categorie):
        lettre = (valeur or "").strip()[:1].upper()
        if lettre in {"A", "B", "C", "D"}:
            return f"Catégorie {lettre}"
    return VIDE


def _personne(agent: Agent, structures: dict, **extra) -> dict:
    """Identité minimale pour nommer l'agent derrière un chiffre."""
    return {
        "matricule": agent.matricule,
        "nom_complet": agent.nom_complet,
        "grade": agent.grade or VIDE,
        "structure": _nom_structure(agent, structures),
        "sexe": "Femme" if agent.sexe == "F" else "Homme",
        **extra,
    }


def _ventiler(agents: list[Agent], cle, fiche) -> list[dict]:
    """Les effectifs par modalité, avec le genre et les agents de chaque ligne."""
    cumul: dict[str, dict] = {}
    for agent in agents:
        libelle = cle(agent) or VIDE
        ligne = cumul.setdefault(libelle, {"libelle": libelle, "hommes": 0, "femmes": 0, "total": 0, "agents": []})
        ligne["femmes" if agent.sexe == "F" else "hommes"] += 1
        ligne["total"] += 1
        ligne["agents"].append(fiche(agent))
    for ligne in cumul.values():
        ligne["agents"].sort(key=lambda personne: personne["nom_complet"])
    return sorted(cumul.values(), key=lambda ligne: (ligne["libelle"] == VIDE, -ligne["total"], ligne["libelle"]))


def _contexte(agents: list[Agent]):
    par_nom = structures_par_nom()
    structures = {a.matricule: structure_de(a, par_nom) for a in agents}
    familles = {normaliser(e.libelle): e.famille for e in EmploiReferentiel.objects.all()}
    return structures, familles


def _nom_structure(agent: Agent, structures: dict) -> str:
    """Le rattachement exact de l'agent : sert à le nommer (fiche, liste), pas à compter les effectifs."""
    entite = structures.get(agent.matricule)
    return entite.nom if entite else (agent.service or agent.sous_direction or agent.direction or agent.structure or VIDE)


def _presentees(agents: list[Agent]) -> dict[str, str]:
    """La structure sous laquelle les effectifs de chaque agent sont comptés : sa direction générale sur une ligne, le Cabinet
    détaillé par ses directions, rien au-dessous (voir `rattachement.structure_presentee`)."""
    contexte = index_structures()
    memo: dict[tuple, str] = {}
    presentees = {}
    for agent in agents:
        valeurs = (agent.service, agent.sous_direction, agent.direction, agent.structure)
        if valeurs not in memo:
            memo[valeurs] = structure_presentee(valeurs, contexte)
        presentees[agent.matricule] = memo[valeurs]
    return presentees


def _famille(agent: Agent, familles: dict) -> str:
    code = familles.get(normaliser(agent.emploi)) if agent.emploi else None
    return FAMILLES_LIBELLES.get(code, code) if code else "Famille non classée"


def _socio_demographie(agents: list[Agent], structures: dict, presentees: dict, familles: dict, jour: date) -> dict:
    def programme_de(agent: Agent) -> str:
        entite = structures.get(agent.matricule)
        return entite.pole.nom if entite else "Hors structures des paramètres"

    def fiche(agent: Agent) -> dict:
        return _personne(agent, structures)

    programmes: dict[str, list[Agent]] = defaultdict(list)
    for agent in agents:
        programmes[programme_de(agent)].append(agent)
    par_programme = []
    for programme, membres in sorted(programmes.items(), key=lambda item: (-len(item[1]), item[0])):
        total = _ventiler(membres, lambda a, programme=programme: programme, fiche)[0]
        par_programme.append({
            "programme": programme, "hommes": total["hommes"], "femmes": total["femmes"], "total": total["total"],
            "agents": total["agents"],
            "structures": _ventiler(membres, lambda a: presentees[a.matricule], fiche),
        })

    def tranche(agent: Agent) -> str:
        if agent.date_naissance is None:
            return VIDE
        age = _age(agent.date_naissance, jour)
        return next((libelle for libelle, bas, haut in TRANCHES if bas <= age <= haut), VIDE)

    ordre_tranches = {libelle: i for i, (libelle, _b, _h) in enumerate(TRANCHES)}
    par_tranche = sorted(_ventiler(agents, tranche, fiche), key=lambda ligne: ordre_tranches.get(ligne["libelle"], 99))
    return {
        "total": len(agents),
        "hommes": sum(1 for a in agents if a.sexe != "F"),
        "femmes": sum(1 for a in agents if a.sexe == "F"),
        "par_programme": par_programme,
        "par_categorie": sorted(_ventiler(agents, _categorie, fiche), key=lambda ligne: ligne["libelle"]),
        "par_grade": sorted(_ventiler(agents, lambda a: a.grade, fiche), key=lambda ligne: (ligne["libelle"] == VIDE, ligne["libelle"])),
        "par_statut": _ventiler(agents, lambda a: a.type_agent, fiche),
        "par_famille": _ventiler(agents, lambda a: _famille(a, familles), fiche),
        "par_tranche_age": par_tranche,
    }


def _date_limite(agent: Agent, dossier: DossierRetraite | None) -> tuple[date, int] | None:
    if agent.date_naissance is None:
        return None
    age = dossier.age_limite if dossier is not None else age_statutaire(agent)
    # Départ groupé au 31 décembre de l'année où l'âge limite est atteint.
    return date_depart(agent.date_naissance, age), age


def _sorties(agents: list[Agent], structures: dict, jour: date, debut: int, fin: int) -> dict:
    dossiers = {d.agent_id: d for d in DossierRetraite.objects.filter(agent__in=agents)}
    echeances = []
    for agent in agents:
        resultat = _date_limite(agent, dossiers.get(agent.id))
        if resultat is not None:
            echeances.append((agent, *resultat))

    projection = []
    deja = [e for e in echeances if e[1].year < jour.year]
    if deja:
        projection.append(_ligne_annee("Limite d'âge déjà atteinte", deja, structures, dossiers))
    for annee in range(jour.year, jour.year + HORIZON_PROJECTION + 1):
        projection.append(_ligne_annee(str(annee), [e for e in echeances if e[1].year == annee], structures, dossiers))

    admis = sorted((e for e in echeances if debut <= e[1].year <= fin), key=lambda e: (e[1], e[0].nom))
    return {
        "projection": projection,
        "admis": {
            "debut": debut, "fin": fin,
            "par_annee": [{"annee": a, "total": sum(1 for e in admis if e[1].year == a)} for a in range(debut, fin + 1)],
            "agents": [
                {
                    "matricule": agent.matricule, "nom_complet": agent.nom_complet, "grade": agent.grade, "sexe": agent.sexe,
                    "structure": _nom_structure(agent, structures), "age_limite": age, "date_limite": limite.isoformat(),
                    "annee": limite.year,
                    "dossier": dossiers[agent.id].get_statut_display() if agent.id in dossiers else "Dossier non ouvert",
                    "atteinte": limite <= jour,
                }
                for agent, limite, age in admis
            ],
        },
    }


def _ligne_annee(libelle: str, echeances: list, structures: dict, dossiers: dict) -> dict:
    tries = sorted(echeances, key=lambda echeance: (echeance[1], echeance[0].nom))
    return {
        "libelle": libelle,
        "total": len(echeances),
        "hommes": sum(1 for e in echeances if e[0].sexe != "F"),
        "femmes": sum(1 for e in echeances if e[0].sexe == "F"),
        "cadres_a": sum(1 for e in echeances if (e[0].grade or "").startswith("A")),
        "agents": [
            _personne(
                agent, structures,
                date_limite=limite.isoformat(), age_limite=age,
                dossier=dossiers[agent.id].get_statut_display() if agent.id in dossiers else "Dossier non ouvert",
                categorie_a=(agent.grade or "").startswith("A"),
            )
            for agent, limite, age in tries
        ],
    }


def _responsables(visibles: set[str] | None, structures: set[int] | None) -> dict:
    """Les agents qui occupent un poste de responsabilité, par structure telle que les effectifs la présentent : direction générale
    sur une ligne, Cabinet détaillé par ses directions. Le responsable d'une sous-direction ou d'un service figure sur la ligne de sa
    direction, avec le nom de la structure qu'il dirige. Le total ne compte que les structures du périmètre (`structures`, None pour
    l'administrateur)."""
    contexte = index_structures()
    _par_nom, par_id = contexte
    poles = dict(EntiteTutelle.objects.values_list("id", "pole__nom"))
    par_ligne: dict[int, dict] = {}
    for profil in Profil.objects.select_related("user", "structure", "interim").exclude(role__in=ROLES_SIMPLES):
        if visibles is not None and profil.user.username not in visibles:
            continue
        for structure, interim in ((profil.structure, False), (profil.interim, True)):
            if structure is None or structure.niveau == EntiteTutelle.Niveau.MINISTERE:
                continue
            chaine = chaine_retenue(structure, contexte)
            presentee, libelle = (entite_presentee(chaine), libelle_presente(chaine)) if chaine else (structure, structure.nom)
            ligne = par_ligne.setdefault(presentee.id, {
                "structure": libelle, "niveau": presentee.get_niveau_display(), "programme": poles.get(presentee.id) or "", "responsables": [],
            })
            ligne["responsables"].append({
                "matricule": profil.user.username, "nom_complet": profil.user.get_full_name() or profil.user.username,
                "fonction": profil.fonction, "role": profil.role, "interim": interim,
                # La structure dirigée, quand elle est plus bas que la ligne : sous-direction, service…
                "structure": "" if structure.id == presentee.id else structure.nom,
            })
    for ligne in par_ligne.values():
        # Le responsable de la structure elle-même d'abord, puis ceux des structures qu'elle contient.
        ligne["responsables"].sort(key=lambda r: (r["structure"] != "", r["structure"], r["interim"], r["nom_complet"]))
    lignes = sorted(par_ligne.values(), key=lambda ligne: (ligne["programme"], ligne["structure"]))
    possibles = set()
    for identifiant in par_id if structures is None else structures & par_id.keys():
        chaine = chaine_retenue(par_id[identifiant], contexte)
        possibles.add(entite_presentee(chaine).id if chaine else identifiant)
    return {"structures": lignes, "structures_total": len(possibles), "structures_pourvues": len(lignes), "agents": sum(len(ligne["responsables"]) for ligne in lignes)}


def _detail(agents: list[Agent], structures: dict, presentees: dict, familles: dict) -> list[dict]:
    """Les agents par famille d'emploi, emploi, grade, genre et structure (celle que présentent les effectifs)."""
    cumul: dict[tuple, list] = defaultdict(list)
    for agent in agents:
        cle = (_famille(agent, familles), agent.emploi or "Emploi non renseigné", agent.grade or VIDE, "Femme" if agent.sexe == "F" else "Homme", presentees[agent.matricule])
        cumul[cle].append(_personne(agent, structures))
    return [
        {"famille": f, "emploi": e, "grade": g, "genre": genre, "structure": s, "effectif": len(personnes), "agents": sorted(personnes, key=lambda p: p["nom_complet"])}
        for (f, e, g, genre, s), personnes in sorted(cumul.items(), key=lambda item: (item[0][0], item[0][1], item[0][2], item[0][4], item[0][3]))
    ]


def synthese(user, debut: int = PERIODE_PAR_DEFAUT[0], fin: int = PERIODE_PAR_DEFAUT[1], complet: bool = False) -> dict:
    # Même périmètre que le reste du tableau de bord : seul l'administrateur voit tout le ministère,
    # sauf sur le tableau de bord de la GRH (`complet`), qui porte sur tout le personnel.
    visibles = perimetre_tableau_de_bord(user, complet)
    agents = Agent.objects.all()
    if visibles is not None:
        agents = agents.filter(matricule__in=visibles)
    agents = list(agents)
    jour = timezone.localdate()
    structures, familles = _contexte(agents)
    presentees = _presentees(agents)
    return {
        "date": jour.isoformat(),
        "perimetre": visibles is not None,
        "socio_demographie": _socio_demographie(agents, structures, presentees, familles, jour),
        "sorties": _sorties(agents, structures, jour, debut, fin),
        "autres": {"responsables": _responsables(visibles, structures_tableau_de_bord(user, complet)), "detail": _detail(agents, structures, presentees, familles)},
    }


def _etats(request, complet: bool):
    try:
        debut = int(request.query_params.get("debut") or PERIODE_PAR_DEFAUT[0])
        fin = int(request.query_params.get("fin") or PERIODE_PAR_DEFAUT[1])
    except ValueError:
        return Response({"detail": "La période est invalide."}, status=400)
    if not 1990 <= debut <= fin <= 2100 or fin - debut > 40:
        return Response({"detail": "La période est invalide : début et fin entre 1990 et 2100, quarante ans au plus."}, status=400)
    return Response(synthese(request.user, debut, fin, complet))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def etats_personnel(request):
    """États du personnel pour le tableau de bord ; la période des départs à la retraite se règle par `debut` et `fin`."""
    return _etats(request, complet=False)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def etats_personnel_grh(request):
    """Les mêmes états sur tout le personnel, pour le tableau de bord de la GRH (garde : habilitation GRH)."""
    return _etats(request, complet=True)
