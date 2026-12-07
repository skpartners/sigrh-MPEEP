"""États du tableau de bord, lus en direct dans les registres.

Effectifs, dotations, absences et congés, mises en formation, visas : chaque état est calculé
à l'ouverture de l'écran, dans le périmètre de l'utilisateur (`perimetre_tableau_de_bord`).
Seul l'administrateur voit tout le ministère.
"""

from django.contrib.auth.models import User
from django.db.models import Count, Q, Sum
from django.utils import timezone

from .models import (
    Absence,
    Agent,
    BranchePlafond,
    DemandeDotation,
    Formation,
    InscriptionFormation,
    SessionFormation,
    VisaEnAttente,
)
from .effectifs import _appliquer_plafonds
from .statistiques_dynamiques import _tranche
from .utilisateurs import structures_tableau_de_bord

VIDE = "Non renseigné"
LIGNES_MAX = 12
CONGES_CLOS = (
    Absence.Instruction.SIGNE,
    Absence.Instruction.REJETE,
    Absence.Instruction.DECALE,
    Absence.Instruction.APPROBATION_AUTO,
)
AXES_EFFECTIFS = (
    ("categorie", "Catégorie", "categorie"),
    ("grade", "Grade", "grade"),
    ("emploi", "Emploi", "emploi"),
    ("structure", "Structure", "structure"),
    ("corps", "Type d'agent", "corps"),
    ("situation", "Situation", "situation"),
    ("tranche_age", "Tranche d'âge", None),
)


def _n(valeur) -> str:
    return f"{int(valeur or 0):_}".replace("_", " ")


def _pct(part, total) -> float:
    return round(part * 100 / total, 1) if total else 0.0


def _libelle(valeur, choix: dict | None = None) -> str:
    if valeur in (None, ""):
        return VIDE
    return (choix or {}).get(str(valeur), str(valeur))


def _plafonner(lignes: list[dict], champs: tuple[str, ...]) -> list[dict]:
    """Garde les plus fortes lignes ; les suivantes se regroupent dans « Autres »."""
    lignes = sorted(lignes, key=lambda item: (-item["total"], item["libelle"]))
    if len(lignes) <= LIGNES_MAX:
        return lignes
    gardees, reste = lignes[: LIGNES_MAX - 1], lignes[LIGNES_MAX - 1 :]
    autres = {"libelle": f"Autres ({len(reste)})"}
    for champ in champs:
        autres[champ] = sum(item[champ] for item in reste)
    return [*gardees, autres]


def visas_en_attente(matricules: set[str] | None):
    """La file des visas du tableau de bord : les actes des agents du périmètre (tous, pour l'administrateur)."""
    visas = VisaEnAttente.objects.filter(statut=VisaEnAttente.Statut.EN_ATTENTE)
    if matricules is not None:
        visas = visas.filter(agent__matricule__in=matricules)
    return visas


def etats(user: User, exercice: int, matricules: set[str] | None, complet: bool = False) -> dict:
    """`matricules` : le périmètre de `perimetre_tableau_de_bord`, calculé une fois par l'appelant.

    `complet` : tableau de bord de la GRH, sur tout le ministère.
    """
    agents = Agent.objects.all()
    if matricules is not None:
        agents = agents.filter(matricule__in=matricules)
    jour = timezone.localdate()
    return {
        "effectifs": _effectifs(agents),
        "dotations": _dotations(structures_tableau_de_bord(user, complet)),
        "absences": _absences(agents, jour, exercice),
        "formation": _formation(agents, jour, exercice),
        "perimetre": matricules is not None,
    }


def _part(part, total) -> str:
    return f"{_pct(part, total):.1f} %".replace(".", ",")


def kpis(exercice: int, etats_calcules: dict, complet: bool = False, dossiers: dict | None = None) -> list[dict]:
    """Les indicateurs clés. Pas de carte « Visas en attente » (la file des visas a sa section) ni « Absents aujourd'hui » (le suivi
    des absences est dans Carrières). L'effectif et ses répartitions sont des statistiques : le tableau de bord de la GRH, qui
    porte sur tout le personnel, les laisse au module Statistiques ; celui de Mon équipe garde la taille de l'équipe."""
    effectifs = etats_calcules["effectifs"]
    absences = etats_calcules["absences"]
    formation = etats_calcules["formation"]
    total = effectifs["total"]
    # Fonctionnaires et contractuels ; un type d'agent non renseigné n'apparaît que s'il y en a.
    ventilation = [
        {"libelle": "Fonctionnaires", "valeur": _n(effectifs["fonctionnaires"])},
        {"libelle": "Contractuels", "valeur": _n(effectifs["contractuels"])},
    ]
    sans_type = total - effectifs["fonctionnaires"] - effectifs["contractuels"]
    if sans_type > 0:
        ventilation.append({"libelle": "Type non renseigné", "valeur": _n(sans_type)})
    effectif = [
        {
            "libelle": "Effectif",
            "valeur": _n(total),
            "unite": "",
            "icone": "groups",
            "ton": "primary",
            "badge": "",
            "badge_ton": "neutre",
            "detail": "",
            "tendance": "",
            "jauge": {
                "pourcentage": _pct(effectifs["femmes"], total),
                "gauche": f"{_n(effectifs['femmes'])} femmes · {_part(effectifs['femmes'], total)}",
                "droite": f"{_n(effectifs['hommes'])} hommes · {_part(effectifs['hommes'], total)}",
            },
            "ventilation": ventilation,
        },
    ]
    a_traiter = absences["a_decider"] + absences["conges"]["a_instruire"]
    # Les dossiers en cours de l'utilisateur (ceux qui lui sont imputés, qu'il suit ou qu'il a enregistrés) : la boussole du travail.
    boussole = []
    if dossiers and dossiers["ouverts"] > 0:
        boussole.append(
            {
                "libelle": "Dossiers en cours",
                "valeur": _n(dossiers["ouverts"]),
                "unite": "",
                "icone": "folder_open",
                "ton": "secondary",
                "badge": f"{dossiers['en_retard']} en retard" if dossiers["en_retard"] else "",
                "badge_ton": "alerte" if dossiers["en_retard"] else "neutre",
                "detail": "",
                "tendance": "",
                "ventilation": [
                    {"libelle": "À traiter par moi", "valeur": _n(dossiers["a_traiter"])},
                    {"libelle": "En retard", "valeur": _n(dossiers["en_retard"])},
                    {"libelle": "À relancer", "valeur": _n(dossiers["a_relancer"])},
                ],
            }
        )
    return [
        *([] if complet else effectif),
        {
            "libelle": "Demandes à traiter",
            "valeur": _n(a_traiter),
            "unite": "",
            "icone": "pending_actions",
            "ton": "primary",
            "badge": "",
            "badge_ton": "neutre",
            "detail": "",
            "tendance": "",
            "ventilation": [
                {"libelle": "Absences à décider", "valeur": _n(absences["a_decider"])},
                {"libelle": "Congés à instruire", "valeur": _n(absences["conges"]["a_instruire"])},
            ],
        },
        *boussole,
        {
            "libelle": "Agents en formation",
            "valeur": _n(formation["agents_en_cours"]),
            "unite": "",
            "icone": "school",
            "ton": "secondary",
            "badge": f"{formation['sessions_ouvertes']} session{'s' if formation['sessions_ouvertes'] > 1 else ''} ouverte{'s' if formation['sessions_ouvertes'] > 1 else ''}",
            "badge_ton": "neutre",
            "detail": f"{_n(formation['inscrits'])} inscrits aux sessions de {exercice}",
            "tendance": "",
            "jauge": {
                "pourcentage": _pct(formation["agents_formes"], total),
                "gauche": f"{_n(formation['agents_formes'])} agents formés en {exercice}",
                "droite": f"{_pct(formation['agents_formes'], total):.1f} %".replace(".", ","),
            },
        },
    ]


def _effectifs(agents) -> dict:
    total = agents.count()
    femmes = agents.filter(sexe="F").count()
    axes = []
    for code, libelle, champ in AXES_EFFECTIFS:
        qs = agents.order_by()
        if champ is None:
            qs = qs.annotate(valeur=_tranche("date_naissance"))
            champ = "valeur"
        brutes = qs.values(champ).annotate(total=Count("pk"), femmes=Count("pk", filter=Q(sexe="F")))
        regroupees: dict[str, dict] = {}
        for ligne in brutes:
            nom = _libelle(ligne[champ])
            cible = regroupees.setdefault(nom, {"libelle": nom, "total": 0, "femmes": 0})
            cible["total"] += ligne["total"]
            cible["femmes"] += ligne["femmes"]
        for ligne in regroupees.values():
            ligne["hommes"] = ligne["total"] - ligne["femmes"]
        axes.append({
            "code": code,
            "libelle": libelle,
            "modalites": len(regroupees),
            "lignes": _plafonner(list(regroupees.values()), ("total", "femmes", "hommes")),
            # Toutes les modalités, pour l'export : l'écran n'en montre que les plus fortes.
            "toutes": sorted(regroupees.values(), key=lambda item: (-item["total"], item["libelle"])),
        })
    return {
        "total": total, "femmes": femmes, "hommes": total - femmes, "axes": axes,
        # Le type d'agent saisi à l'import (« Fonctionnaire » ou « Contractuel »).
        "fonctionnaires": agents.filter(type_agent__iexact="Fonctionnaire").count(),
        "contractuels": agents.filter(type_agent__iexact="Contractuel").count(),
    }


def _dotations(structures: set[int] | None) -> dict:
    """Plafonds d'emplois et demandes de dotation. Les plafonds sont ceux du ministère : l'administrateur seul les voit ;
    les autres ne voient que les demandes des structures de leur périmètre (`structures`)."""
    branches = _appliquer_plafonds(list(BranchePlafond.objects.order_by("ordre", "id"))) if structures is None else []
    effectif = sum(item.effectif for item in branches)
    plafond = sum(item.plafond for item in branches)
    demandes = DemandeDotation.objects.order_by()
    if structures is not None:
        demandes = demandes.filter(entite_id__in=structures)
    ouvertes = demandes.exclude(statut__in=[DemandeDotation.Statut.ACTE, DemandeDotation.Statut.REJET])
    statuts = dict(DemandeDotation.Statut.choices)
    natures = dict(DemandeDotation.Nature.choices)
    return {
        "effectif": effectif,
        "plafond": plafond,
        "occupation": _pct(effectif, plafond),
        "branches": [
            {"libelle": item.libelle, "effectif": item.effectif, "plafond": item.plafond, "occupation": _pct(item.effectif, item.plafond)}
            for item in branches
        ],
        "demandes": demandes.count(),
        "ouvertes": ouvertes.count(),
        "impact_ouvert": ouvertes.aggregate(total=Sum("impact"))["total"] or 0,
        "par_statut": [
            {"libelle": statuts.get(ligne["statut"], ligne["statut"]), "total": ligne["total"]}
            for ligne in demandes.values("statut").annotate(total=Count("pk")).order_by("-total")
        ],
        "par_nature": [
            {"libelle": natures.get(ligne["nature"], ligne["nature"]), "total": ligne["total"]}
            for ligne in demandes.values("nature").annotate(total=Count("pk")).order_by("-total")
        ],
    }


def _absences(agents, jour, exercice: int) -> dict:
    absences = Absence.objects.filter(agent__in=agents).exclude(decision=Absence.Decision.INVALIDEE).order_by()
    en_cours = absences.filter(debut__lte=jour, fin__gte=jour)
    annee = absences.filter(debut__year=exercice)
    conges = Absence.objects.filter(agent__in=agents).exclude(instruction="").order_by()
    soldes = agents.aggregate(acquis=Sum("conges_acquis"), consommes=Sum("conges_consommes"), report=Sum("report_conges"))
    acquis = (soldes["acquis"] or 0) + (soldes["report"] or 0)
    consommes = soldes["consommes"] or 0
    natures = [
        {"libelle": _libelle(ligne["nature"]), "total": ligne["total"], "jours": ligne["jours"] or 0}
        for ligne in annee.values("nature").annotate(total=Count("pk"), jours=Sum("jours"))
    ]
    return {
        "absents": en_cours.values("agent").distinct().count(),
        "en_cours": [
            {"libelle": _libelle(ligne["nature"]), "total": ligne["total"]}
            for ligne in en_cours.values("nature").annotate(total=Count("agent", distinct=True)).order_by("-total")[:6]
        ],
        "a_decider": Absence.objects.filter(agent__in=agents, decision=Absence.Decision.EN_ATTENTE).count(),
        "annee": {
            "absences": annee.count(),
            "jours": annee.aggregate(total=Sum("jours"))["total"] or 0,
            "par_nature": _plafonner(list(natures), ("total", "jours"))[:8],
            "toutes_natures": sorted(natures, key=lambda item: (-item["jours"], item["libelle"])),
        },
        "conges": {
            "a_instruire": conges.exclude(instruction__in=CONGES_CLOS).count(),
            "signes": conges.filter(instruction=Absence.Instruction.SIGNE).count(),
            "acquis": acquis,
            "consommes": consommes,
            "reliquat": acquis - consommes,
            "consommation": _pct(consommes, acquis),
        },
    }


def _formation(agents, jour, exercice: int) -> dict:
    sessions = SessionFormation.objects.filter(annulee=False).order_by()
    inscriptions = InscriptionFormation.objects.filter(demande__agent__in=agents, session__annulee=False).order_by()
    en_cours = inscriptions.filter(session__date_debut__lte=jour, session__date_fin__gte=jour)
    de_l_annee = inscriptions.filter(Q(session__date_debut__year=exercice) | Q(session__date_debut__isnull=True, session__ouverte=True))
    suivies = Formation.objects.filter(agent__in=agents, debut__year=exercice).order_by()
    prochaines = (
        sessions.filter(date_debut__gte=jour)
        .select_related("type_formation")
        .annotate(inscrits=Count("inscriptions", filter=Q(inscriptions__demande__agent__in=agents)))
        .order_by("date_debut")[:5]
    )
    return {
        "sessions_ouvertes": sessions.filter(ouverte=True, cloturee_le__isnull=True).count(),
        "sessions_en_cours": sessions.filter(date_debut__lte=jour, date_fin__gte=jour).count(),
        "agents_en_cours": en_cours.values("demande__agent").distinct().count(),
        "inscrits": de_l_annee.count(),
        "presents": inscriptions.filter(present=True).count(),
        "agents_formes": suivies.values("agent").distinct().count(),
        "heures": suivies.aggregate(total=Sum("heures"))["total"] or 0,
        "par_type": [
            {"libelle": _libelle(ligne["session__type_formation__libelle"]), "total": ligne["total"]}
            for ligne in de_l_annee.values("session__type_formation__libelle").annotate(total=Count("pk")).order_by("-total")[:6]
        ],
        "prochaines": [
            {
                "libelle": item.libelle or item.type_formation.libelle,
                "debut": item.date_debut.isoformat() if item.date_debut else None,
                "lieu": item.lieu,
                "inscrits": item.inscrits,
                "places": item.places,
            }
            for item in prochaines
        ],
    }
