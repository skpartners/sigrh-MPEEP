"""Tableau de bord de Mon équipe : ce qui sert au responsable pour conduire son équipe au quotidien.

Qui est là aujourd'hui, congés et permissions à venir, soldes de congés, plan de congés de la campagne,
échéances de position, départs à la retraite et formation. Le périmètre est celui du tableau de bord
(les agents que le responsable encadre, et ceux qu'ils encadrent) ; le responsable lui-même n'y figure pas.
Les agents sont nommés sans lien vers leur dossier : le responsable n'a pas accès au profil de ses agents.
"""

import re
from collections import defaultdict
from datetime import date, timedelta

from django.db.models import Q
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .droits_conges import est_reliquat
from .etats_rh import _date_limite
from .fin_carriere import _anniversaire
from .formation import ETAT_INSCRIPTION, etat_inscription
from .models import (
    Absence,
    Agent,
    CollecteBesoinFormation,
    CollecteReponseFormation,
    Demande,
    DossierRetraite,
    DroitConge,
    InscriptionFormation,
    PlanConge,
    PositionAdministrative,
)
from .positions import SITUATION_FORMATION, details_activite
from .rattachement import structure_de, structures_par_nom
from .utilisateurs import perimetre_tableau_de_bord
from .visibilite import hors_administrateur

PRESENT = "Présence au poste"
HORIZON_A_VENIR = 30  # jours : congés et permissions qui commencent bientôt
HORIZON_ECHEANCES = 90  # jours : fins de position à anticiper
HORIZON_DEPARTS = 3  # années : départs à la retraite pour préparer la relève
CONGE_ACCORDE = "Clôturée : congé accordé"
ACTE_DELIVRE = "Clôturée : acte délivré"


def _equipe(user) -> list[Agent]:
    matricules = perimetre_tableau_de_bord(user)
    agents = hors_administrateur(Agent.objects.exclude(matricule=user.username))
    if matricules is not None:
        agents = agents.filter(matricule__in=matricules)
    return list(agents.order_by("nom", "prenoms"))


class _Fiches:
    """Identité minimale d'un agent : nom, matricule et structure, calculée une fois."""

    def __init__(self, agents: list[Agent]):
        par_nom = structures_par_nom()
        self.structures = {agent.id: structure_de(agent, par_nom) for agent in agents}

    def __call__(self, agent: Agent, **extra) -> dict:
        entite = self.structures.get(agent.id)
        structure = entite.nom if entite else (agent.service or agent.sous_direction or agent.direction or agent.structure or "")
        return {"matricule": agent.matricule, "nom_complet": agent.nom_complet, "structure": structure, **extra}


def _iso(jour: date | None) -> str | None:
    return jour.isoformat() if jour else None


def _nature(demande: Demande) -> str:
    """« Congé annuel (15 j) » devient « Congé annuel » : la durée se lit dans les dates."""
    return re.sub(r"\s*\(\d+ j\)\s*$", "", demande.nature)


def _permission_en_vigueur():
    return Q(etape__startswith=ACTE_DELIVRE) | Q(etape__startswith="Validée")


def _presence(agents: list[Agent], fiche: _Fiches, jour: date) -> dict:
    """Ce que fait chaque agent aujourd'hui, et jusqu'à quand il est absent."""
    libelles = details_activite(agents, jour)
    ids = [agent.id for agent in agents]
    reprises: dict[int, date] = {}
    for demande in Demande.objects.filter(
        agent_id__in=ids, categorie="conge", etape__startswith=CONGE_ACCORDE, debut__lte=jour, fin__gt=jour,
    ).order_by("debut"):
        reprises.setdefault(demande.agent_id, demande.fin)
    absences: dict[int, date] = {}
    for absence in (
        Absence.objects.filter(agent_id__in=ids, debut__lte=jour, fin__gte=jour)
        .exclude(decision="invalidee")
        .exclude(instruction__in=["rejete", "decale"])
        .order_by("debut")
    ):
        absences.setdefault(absence.agent_id, absence.fin)
    permissions: dict[int, date] = {}
    for demande in Demande.objects.filter(agent_id__in=ids, categorie="acte", debut__lte=jour, fin__gte=jour).filter(_permission_en_vigueur()).order_by("debut"):
        permissions.setdefault(demande.agent_id, demande.fin)

    lignes = []
    for agent in agents:
        situation = libelles.get(agent.matricule) or agent.situation or "Situation non renseignée"
        jusqu_au, reprise = None, False
        if situation == PRESENT and agent.id in permissions:
            situation, jusqu_au = "En permission", permissions[agent.id]
        elif situation not in (PRESENT, SITUATION_FORMATION) and agent.id in reprises:
            jusqu_au, reprise = reprises[agent.id], True
        elif situation not in (PRESENT, SITUATION_FORMATION) and agent.id in absences:
            jusqu_au = absences[agent.id]
        lignes.append(fiche(agent, situation=situation, present=situation == PRESENT, jusqu_au=_iso(jusqu_au), reprise=reprise))
    # Les absents d'abord : c'est eux qu'il faut remplacer aujourd'hui.
    lignes.sort(key=lambda ligne: ligne["present"])
    presents = sum(1 for ligne in lignes if ligne["present"])
    return {"presents": presents, "absents": len(lignes) - presents, "agents": lignes}


def _a_venir(agents: list[Agent], fiche: _Fiches, jour: date) -> list[dict]:
    """Congés et permissions qui commencent dans les trente prochains jours, accordés ou encore en circuit."""
    par_id = {agent.id: agent for agent in agents}
    demandes = (
        Demande.objects.filter(agent_id__in=par_id, debut__gt=jour, debut__lte=jour + timedelta(days=HORIZON_A_VENIR))
        .filter(Q(categorie="conge") | Q(categorie="acte"))
        .filter(Q(etape__startswith=CONGE_ACCORDE) | _permission_en_vigueur() | ~Q(etape__startswith="Clôturée"))
        .order_by("debut", "agent__nom")
    )
    lignes = []
    for demande in demandes:
        if demande.etape.startswith("Clôturée"):
            statut = "Accordé" if demande.categorie == "conge" else "Accordée"
        elif demande.etape.startswith("Validée"):
            statut = "Validée, à signer"
        else:
            statut = "En cours de validation"
        lignes.append(
            fiche(
                par_id[demande.agent_id],
                nature=_nature(demande),
                type="conge" if demande.categorie == "conge" else "permission",
                debut=_iso(demande.debut),
                fin=_iso(demande.fin),
                statut=statut,
                accorde=demande.etape.startswith("Clôturée"),
            )
        )
    return lignes


def _soldes(agents: list[Agent], fiche: _Fiches) -> list[dict]:
    """Jours de congé annuel restants par agent ; les reliquats (avant N-1) sont à faire prendre en priorité."""
    par_id = {agent.id: agent for agent in agents}
    exercices: dict[int, list[DroitConge]] = defaultdict(list)
    for droit in DroitConge.objects.filter(agent_id__in=par_id).order_by("annee"):
        if droit.restant > 0:
            exercices[droit.agent_id].append(droit)
    lignes = [
        fiche(
            par_id[agent_id],
            restant=sum(droit.restant for droit in droits),
            reliquat=sum(droit.restant for droit in droits if est_reliquat(droit.annee)),
            exercices=[{"annee": droit.annee, "restant": droit.restant, "reliquat": est_reliquat(droit.annee)} for droit in droits],
        )
        for agent_id, droits in exercices.items()
    ]
    return sorted(lignes, key=lambda ligne: (-ligne["reliquat"], -ligne["restant"], ligne["nom_complet"]))


def _plan_conges(agents: list[Agent], fiche: _Fiches, user) -> dict | None:
    """Où en est chaque agent dans son calendrier de congés de l'année en cours."""
    exercice = timezone.localdate().year
    plans = {
        plan.agent.username: plan
        for plan in PlanConge.objects.filter(exercice=exercice, agent__username__in=[agent.matricule for agent in agents]).select_related("agent", "chez")
    }
    lignes = []
    for agent in agents:
        plan = plans.get(agent.matricule)
        if plan is None:
            lignes.append(fiche(agent, etat="Pas encore saisi", saisi=False, chez_moi=False, chez="", periodes=[]))
            continue
        periodes = [{"debut": _iso(plan.debut), "fin": _iso(plan.fin)}]
        if plan.debut2 and plan.fin2:
            periodes.append({"debut": _iso(plan.debut2), "fin": _iso(plan.fin2)})
        chez = (plan.chez.get_full_name() or plan.chez.username) if plan.chez_id else ""
        lignes.append(
            fiche(agent, etat=plan.get_palier_display(), saisi=True, chez_moi=plan.chez_id == user.id, chez=chez, periodes=periodes)
        )
    return {
        "exercice": exercice,
        "saisis": sum(1 for ligne in lignes if ligne["saisi"]),
        "chez_moi": sum(1 for ligne in lignes if ligne["chez_moi"]),
        "agents": lignes,
    }


def _echeances(agents: list[Agent], fiche: _Fiches, jour: date) -> list[dict]:
    """Détachements, mises à disposition, disponibilités… qui prennent fin dans les quatre-vingt-dix jours."""
    par_id = {agent.id: agent for agent in agents}
    periodes = PositionAdministrative.objects.filter(
        agent_id__in=par_id, date_debut__lte=jour, date_fin__gte=jour, date_fin__lte=jour + timedelta(days=HORIZON_ECHEANCES),
    ).order_by("date_fin")
    return [
        fiche(
            par_id[periode.agent_id],
            position=periode.get_type_display(),
            accueil=periode.structure_accueil,
            fin=_iso(periode.date_fin),
            jours=(periode.date_fin - jour).days,
        )
        for periode in periodes
    ]


def _departs(agents: list[Agent], fiche: _Fiches, jour: date) -> list[dict]:
    """Agents qui atteignent la limite d'âge dans les trois ans (ou l'ont déjà atteinte) : la relève à préparer."""
    dossiers = {dossier.agent_id: dossier for dossier in DossierRetraite.objects.filter(agent__in=agents)}
    horizon = _anniversaire(jour, HORIZON_DEPARTS)
    lignes = []
    for agent in agents:
        resultat = _date_limite(agent, dossiers.get(agent.id))
        if resultat is None or resultat[0] >= horizon:
            continue
        limite, age = resultat
        dossier = dossiers.get(agent.id)
        lignes.append(
            fiche(
                agent,
                grade=agent.grade,
                fonction=agent.fonction,
                date_limite=_iso(limite),
                age_limite=age,
                atteinte=limite <= jour,
                dossier=dossier.get_statut_display() if dossier else "Dossier non ouvert",
            )
        )
    return sorted(lignes, key=lambda ligne: (ligne["date_limite"], ligne["nom_complet"]))


def _formation(agents: list[Agent], fiche: _Fiches, jour: date) -> dict:
    """La collecte des besoins (qui n'a pas répondu) et les formations en cours ou à venir de l'équipe."""
    par_id = {agent.id: agent for agent in agents}
    collecte = CollecteBesoinFormation.objects.order_by("-lancee_le").first()
    resume = None
    if collecte is not None:
        reponses = {reponse.agent_id: reponse for reponse in CollecteReponseFormation.objects.filter(collecte=collecte, agent_id__in=par_id)}
        resume = {
            "annee": collecte.annee,
            "date_limite": _iso(collecte.date_limite),
            "ouverte": collecte.ouverte,
            "besoins": sum(1 for reponse in reponses.values() if not reponse.ras),
            "ras": sum(1 for reponse in reponses.values() if reponse.ras),
            "sans_reponse": [fiche(agent) for agent in agents if agent.id not in reponses],
        }
    inscriptions = (
        InscriptionFormation.objects.filter(demande__agent_id__in=par_id, issue="", session__annulee=False)
        .filter(Q(session__date_fin__gte=jour) | Q(session__date_fin__isnull=True, session__cloturee_le__isnull=True))
        .select_related("demande", "session", "session__type_formation")
        .order_by("session__date_debut", "demande__agent__nom")
    )
    suivies = []
    for inscription in inscriptions:
        etat = etat_inscription(inscription)
        if etat == "refusee":
            continue
        session = inscription.session
        suivies.append(
            fiche(
                par_id[inscription.demande.agent_id],
                module=session.libelle or session.type_formation.libelle,
                debut=_iso(session.date_debut),
                fin=_iso(session.date_fin),
                lieu=session.lieu,
                etat=ETAT_INSCRIPTION[etat],
                en_cours=bool(session.date_debut and session.date_debut <= jour),
            )
        )
    return {"collecte": resume, "inscriptions": suivies}


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def tableau_equipe(request):
    """Les sections du tableau de bord de Mon équipe (garde : la rubrique « Tableau de bord »)."""
    jour = timezone.localdate()
    agents = _equipe(request.user)
    fiche = _Fiches(agents)
    return Response(
        {
            "date": jour.isoformat(),
            "effectif": len(agents),
            "presence": _presence(agents, fiche, jour),
            "a_venir": _a_venir(agents, fiche, jour),
            "soldes": _soldes(agents, fiche),
            "plan_conges": _plan_conges(agents, fiche, request.user),
            "echeances": _echeances(agents, fiche, jour),
            "departs": _departs(agents, fiche, jour),
            "formation": _formation(agents, fiche, jour),
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def suivi_conges(request):
    """Le suivi des congés de la seule équipe : radar annuel de présence, demandes et calendriers avec l'avancement de chaque circuit.

    Le responsable suit son équipe ici, sans entrer dans le module GRH. La route est gardée par la rubrique « Tableau de bord ».
    """
    from django.utils import timezone

    from .absences import radar_presence
    from .parametres import quorum_presence
    from .suivi_conges import suivi

    equipe = {agent.matricule for agent in _equipe(request.user)}
    aujourd_hui, seuil = timezone.localdate(), quorum_presence()
    radar = radar_presence(aujourd_hui.year, seuil, aujourd_hui, equipe)
    return Response({"suivi": suivi(equipe), "seuil": seuil, "trimestres": radar["trimestres"], "mensuel": radar["mensuel"]})
