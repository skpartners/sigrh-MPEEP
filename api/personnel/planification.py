"""Calendrier annuel des congés : toujours ouvert chez l'agent, harmonisé par son N+1, puis validé.

Plus de campagne lancée : chaque agent garde son calendrier ouvert et le dépose quand il le souhaite. Le plan remonte alors
la hiérarchie : le N+1 voit les calendriers de tous ses collaborateurs, repère les chevauchements, harmonise puis valide
l'équipe pour l'année. Il passe ensuite à l'équipe RH, puis à la validation finale : le DRH, qui englobe les fonctions du sous-directeur du
personnel et valide le calendrier. Tant qu'il n'est pas nommé, le sous-directeur du personnel valide avant le DAAF, qui
assume son intérim et valide en dernier.
"""

import re
from datetime import date, datetime

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .hors_ligne import idempotente, instant
from .hors_ligne_catalogue import CONGE
from .hors_ligne_droits import ENTETE_DIFFERE, exiger_hors_ligne
from .taches import en_arriere_plan
from .models import Absence, Agent, Demande, MouvementPlanConge, Notification, PlanConge, Profil, RepriseConge

LIEN = "/app/carrieres/conges"
# Structure du DRH : il valide les calendriers ; le DAAF qui assume son intérim le fait tant qu'il n'est pas nommé.
STRUCTURE_DRH = "drh"
# Le sous-directeur du personnel (DAAF) joue son rôle d'étape avant le DAAF intérimaire ; il disparaît du circuit à la nomination du DRH.
STRUCTURE_SD_PERSONNEL = "sous-direction-du-personnel"
PAS_A_VOTRE_NIVEAU = "Ce plan n'est pas à votre niveau."
# Rôles qui voient tous les calendriers et la situation centralisée.
ROLES_CENTRALISES = {"final", "sd", "drh", "rh"}


def _nom(user) -> str:
    if user is None:
        return "la hiérarchie"
    return user.get_full_name() or user.username


def _profil(user):
    return getattr(user, "profil", None)


def _est_drh(user) -> bool:
    profil = _profil(user)
    if profil is None:
        return False
    # Le compte administrateur tient tous les droits : il valide les calendriers comme le DRH.
    if profil.administrateur or profil.role == "DRH":
        return True
    return profil.role == "Directeur" and getattr(profil.structure, "code", "") == "drh"


def _est_drh_en_titre(user) -> bool:
    """Le DRH lui-même, pas le compte administrateur."""
    profil = _profil(user)
    if profil is None:
        return False
    return profil.role == "DRH" or (profil.role == "Directeur" and getattr(profil.structure, "code", "") == "drh")


def _est_rh(user) -> bool:
    profil = _profil(user)
    if profil is None or _est_drh(user):
        return False
    texte = f"{profil.role} {profil.fonction}".lower()
    # « Responsable RH » compte comme « ressources humaines » : le sigle est cherché comme un mot entier.
    return "carrière" in texte or "carriere" in texte or "ressource" in texte or re.search(r"\brh\b", texte) is not None


def _titulaires_drh() -> list:
    """Les comptes du DRH nommé."""
    return list(
        User.objects.filter(is_active=True)
        .filter(Q(profil__role="DRH") | Q(profil__role="Directeur", profil__structure__code=STRUCTURE_DRH))
        .select_related("profil")
    )


def _interimaires_drh() -> list:
    """Le compte qui tient le rôle du DRH tant qu'il n'est pas nommé : celui dont la case « Intérimaire du DRH » est cochée. Rien n'est déduit."""
    return list(User.objects.filter(is_active=True, profil__interim_drh=True).select_related("profil"))


def _est_sd_personnel(user) -> bool:
    """Compte à qui le DAAF a délégué le rôle de la DRH (case « Délégué de la DRH » du compte) : aucun nom de structure n'y entre."""
    profil = _profil(user)
    return bool(profil is not None and user.is_active and profil.delegue_drh and profil.superieur_id in {compte.id for compte in _interimaires_drh()})


def _sd_en_poste() -> list:
    """Les sous-directeurs délégués, placés sous la supervision de l'intérimaire du DRH : sous un autre supérieur, la délégation ne vaut pas."""
    interimaires = [compte.id for compte in _interimaires_drh()]
    return list(User.objects.filter(is_active=True, profil__delegue_drh=True, profil__superieur_id__in=interimaires).select_related("profil", "profil__structure", "profil__interim"))


class _Acteurs:
    """Qui valide à la fin du circuit, lu une seule fois pour toute une réponse.

    Le DRH nommé valide les calendriers et englobe les fonctions du sous-directeur du personnel, qui disparaît du circuit.
    Tant qu'il n'est pas nommé, le DAAF qui assume son intérim valide en dernier, et le sous-directeur du personnel valide avant lui.
    """

    def __init__(self) -> None:
        titulaires = _titulaires_drh()
        self.drh_nomme = bool(titulaires)
        self.finaux_comptes = titulaires or _interimaires_drh()
        self.finaux = {compte.id for compte in self.finaux_comptes}
        self.sd_comptes = [] if self.drh_nomme else _sd_en_poste()
        self.sd = {compte.id for compte in self.sd_comptes}

    @property
    def libelle_final(self) -> str:
        return "DRH" if self.drh_nomme else "DAAF (intérim du DRH)"

    @property
    def apres_rh(self) -> str:
        """Palier qui reçoit le plan de l'équipe RH."""
        return PlanConge.Palier.SD if self.sd else PlanConge.Palier.DRH

    @property
    def apres_rh_reprise(self) -> str:
        return RepriseConge.Palier.SD if self.sd else RepriseConge.Palier.DRH


def _est_valideur_final(user, agent=None, acteurs=None) -> bool:
    """Valide en dernier ressort. Nul ne valide son propre calendrier, hors compte administrateur."""
    profil = _profil(user)
    if profil is None:
        return False
    if profil.administrateur:
        return True
    acteurs = acteurs or _Acteurs()
    return user.id in acteurs.finaux and (agent is None or agent.id != user.id)


def _est_sd_etape(user, agent=None, acteurs=None) -> bool:
    """Valide à l'étape du sous-directeur du personnel, active tant que le DRH n'est pas nommé."""
    profil = _profil(user)
    if profil is None:
        return False
    acteurs = acteurs or _Acteurs()
    if not acteurs.sd:
        return False
    if profil.administrateur:
        return True
    return user.id in acteurs.sd and (agent is None or agent.id != user.id)


def _notifier(user, titre: str, message: str, urgente: bool = False) -> None:
    if user is None:
        return
    Notification.objects.create(
        destinataire=user, categorie="demande", titre=titre, message=message[:280],
        lien=LIEN, urgente=urgente, creee_le=timezone.now(),
    )


def _date(valeur):
    if not valeur:
        return None
    try:
        return datetime.strptime(str(valeur)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _exercice(corps=None) -> int:
    """Exercice demandé (année du calendrier) ; à défaut, l'année en cours."""
    try:
        exercice = int((corps or {}).get("exercice") or 0)
    except (TypeError, ValueError):
        exercice = 0
    return exercice or timezone.localdate().year


def _valider_periodes(debut, fin, debut2, fin2) -> tuple | Response:
    """Une ou deux périodes, rangées dans l'ordre du calendrier et sans chevauchement."""
    if debut is None or fin is None or fin < debut:
        return Response({"detail": "Indiquez une date de début et une date de fin, dans cet ordre."}, status=400)
    if debut2 is None and fin2 is None:
        return debut, fin, None, None
    if debut2 is None or fin2 is None or fin2 < debut2:
        return Response({"detail": "La seconde période demande un début et une fin, dans cet ordre."}, status=400)
    if debut2 < debut:  # la période la plus proche passe en premier
        debut, fin, debut2, fin2 = debut2, fin2, debut, fin
    if debut2 <= fin:
        return Response({"detail": "Les deux périodes ne peuvent pas se chevaucher."}, status=400)
    return debut, fin, debut2, fin2


def _dans_l_exercice(periode: tuple, exercice: int) -> Response | None:
    """Un congé commence dans l'exercice et peut finir l'année suivante, pas au-delà."""
    for debut, fin in ((periode[0], periode[1]), (periode[2], periode[3])):
        if debut and fin and (debut.year < exercice or fin.year > exercice + 1):
            return Response({"detail": f"Les congés {exercice} se placent entre le 1er janvier {exercice} et le 31 décembre {exercice + 1}."}, status=400)
    return None


def _periode(corps) -> tuple | Response:
    """(début, fin, début2, fin2) lus dans la requête ; la seconde période est facultative."""
    return _valider_periodes(_date(corps.get("debut")), _date(corps.get("fin")), _date(corps.get("debut2")), _date(corps.get("fin2")))


def _droit(user) -> int | None:
    """Jours de congé annuel auxquels l'agent a réellement droit (acquis moins consommés) ; None si le compte n'a pas de dossier."""
    agent = Agent.objects.filter(matricule=user.username).first()
    return agent.reliquat_conges if agent else None


def _controler_droit(user, periode: tuple, qui: str = "Vos congés") -> Response | None:
    """Les périodes choisies (un ou deux blocs) ne dépassent pas les jours dus : reliquat et congé récent confondus.

    L'agent planifie librement, tout ou partie de son droit ; la consommation du plus ancien avant le plus récent se fait à la prise du congé.
    """
    droit = _droit(user)
    if not droit:
        return None
    total = sum((fin - debut).days + 1 for debut, fin in ((periode[0], periode[1]), (periode[2], periode[3])) if debut and fin)
    if total > droit:
        return Response({"detail": f"{qui} ne peuvent pas dépasser {droit} jours : {total} choisis, {total - droit} de trop."}, status=400)
    return None


def _periode_du_plan(corps, plan) -> tuple | Response:
    """Les périodes de la requête, complétées par celles du plan pour ce qui n'est pas précisé."""
    debut2, fin2 = (_date(corps.get("debut2")), _date(corps.get("fin2"))) if ("debut2" in corps or "fin2" in corps) else (plan.debut2, plan.fin2)
    return _valider_periodes(_date(corps.get("debut")) or plan.debut, _date(corps.get("fin")) or plan.fin, debut2, fin2)


def _texte_periodes(debut, fin, debut2=None, fin2=None) -> str:
    texte = f"du {debut:%d/%m/%Y} au {fin:%d/%m/%Y}"
    return f"{texte} et du {debut2:%d/%m/%Y} au {fin2:%d/%m/%Y}" if debut2 and fin2 else texte


def _appliquer_periodes(plan: PlanConge, periode: tuple) -> None:
    plan.debut, plan.fin, plan.debut2, plan.fin2 = periode


def _participants():
    return User.objects.filter(profil__isnull=False).exclude(profil__role="DRH").select_related("profil")


def _prochain(user):
    """Le plan quitte ce compte vers son supérieur, ou vers l'équipe RH si la chaîne s'arrête."""
    profil = _profil(user)
    superieur = profil.superieur if profil else None
    if superieur is None or _est_drh(superieur):
        return PlanConge.Palier.RH, None
    return PlanConge.Palier.HIERARCHIE, superieur


def _tracer(plan, auteur, action: str, motif: str = "") -> None:
    MouvementPlanConge.objects.create(
        plan=plan, auteur=auteur, action=action, motif=motif, debut=plan.debut, fin=plan.fin, debut2=plan.debut2, fin2=plan.fin2,
    )


def _prevenir_rh(titre: str, message: str) -> None:
    for rh in _participants():
        if _est_rh(rh):
            _notifier(rh, titre, message)


def _prevenir_valideurs(titre: str, message: str, acteurs=None) -> None:
    for compte in (acteurs or _Acteurs()).finaux_comptes:
        _notifier(compte, titre, message, urgente=True)


def _prevenir_sd(titre: str, message: str, acteurs=None) -> None:
    for compte in (acteurs or _Acteurs()).sd_comptes:
        _notifier(compte, titre, message, urgente=True)


def _fenetre(user, plan: PlanConge, acteurs=None) -> str | None:
    """None si ce compte peut traiter le plan maintenant, sinon la raison du refus."""
    if plan.palier == PlanConge.Palier.HIERARCHIE and plan.chez_id == user.id:
        return None
    if plan.palier == PlanConge.Palier.RH and _est_rh(user):
        return None
    if plan.palier == PlanConge.Palier.SD and _est_sd_etape(user, plan.agent, acteurs):
        return None
    if plan.palier == PlanConge.Palier.DRH and _est_valideur_final(user, plan.agent, acteurs):
        return None
    return PAS_A_VOTRE_NIVEAU


def _periodes(plan: PlanConge) -> list[tuple[date, date]]:
    periodes = [(plan.debut, plan.fin)]
    if plan.debut2 and plan.fin2:
        periodes.append((plan.debut2, plan.fin2))
    return periodes


def _chevauchements(plans) -> list[dict]:
    """Les jours où deux agents du même ensemble sont absents en même temps."""
    elements = [(plan, debut, fin) for plan in plans for debut, fin in _periodes(plan)]
    trouves = []
    for rang, (premier, debut1, fin1) in enumerate(elements):
        for second, debut2, fin2 in elements[rang + 1:]:
            if premier.agent_id == second.agent_id:
                continue
            debut, fin = max(debut1, debut2), min(fin1, fin2)
            if debut <= fin:
                trouves.append({
                    "agents": [
                        {"matricule": premier.agent.username, "nom": _nom(premier.agent)},
                        {"matricule": second.agent.username, "nom": _nom(second.agent)},
                    ],
                    "debut": debut.isoformat(),
                    "fin": fin.isoformat(),
                    "jours": (fin - debut).days + 1,
                })
    return sorted(trouves, key=lambda item: (item["debut"], item["agents"][0]["nom"]))


def _texte_chevauchements(trouves: list[dict]) -> str:
    lignes = [
        f"{item['agents'][0]['nom']} et {item['agents'][1]['nom']} ({date.fromisoformat(item['debut']):%d/%m/%Y} – {date.fromisoformat(item['fin']):%d/%m/%Y})"
        for item in trouves[:3]
    ]
    reste = f" et {len(trouves) - 3} autre(s)" if len(trouves) > 3 else ""
    return "Des congés se chevauchent : " + " ; ".join(lignes) + reste + "."


def _etapes(plan: PlanConge, acteurs=None) -> list[dict]:
    """Le parcours de validation du calendrier, étape par étape, tel que l'agent le suit."""
    if plan.palier in {PlanConge.Palier.SD, PlanConge.Palier.DRH}:
        # Calendriers validés avant la règle du N+1 seul : ils finissent leur ancien parcours.
        etapes = [
            (PlanConge.Palier.AGENT, "Planification déposée par l'agent"),
            (PlanConge.Palier.HIERARCHIE, "Validation du supérieur"),
            (PlanConge.Palier.RH, "Équipe RH"),
            (PlanConge.Palier.SD, "Sous-directeur du personnel"),
            (PlanConge.Palier.DRH, f"Validation finale ({acteurs.libelle_final if acteurs is not None else 'DRH ou DAAF intérimaire'})"),
            (PlanConge.Palier.PUBLIE, "Calendrier validé"),
        ]
    else:
        # Le N+1 valide seul ; sans N+1, c'est l'équipe RH. Le DRH ne voit que la centralisation.
        sans_n1 = plan.palier == PlanConge.Palier.RH or (plan.palier == PlanConge.Palier.PUBLIE and plan.chez_id is None and _prochain(plan.agent)[0] == PlanConge.Palier.RH)
        etapes = [
            (PlanConge.Palier.AGENT, "Planification déposée par l'agent"),
            (PlanConge.Palier.RH if sans_n1 else PlanConge.Palier.HIERARCHIE, "Validation de l'équipe RH" if sans_n1 else "Validation du supérieur"),
            (PlanConge.Palier.PUBLIE, "Calendrier validé"),
        ]
    ordre = [code for code, _libelle in etapes]
    courant = ordre.index(plan.palier) if plan.palier in ordre else 0
    return [
        {
            "libelle": libelle,
            "etat": "fait" if rang < courant or plan.palier == PlanConge.Palier.PUBLIE else ("en_cours" if rang == courant else "attente"),
            "chez": _nom(plan.chez) if rang == courant and plan.chez_id else "",
        }
        for rang, (_code, libelle) in enumerate(etapes)
    ]


def _ligne(plan: PlanConge, user, acteurs=None) -> dict:
    profil = _profil(plan.agent)
    refus = _fenetre(user, plan, acteurs)
    return {
        "id": plan.id,
        "exercice": plan.exercice,
        "matricule": plan.agent.username,
        "nom": _nom(plan.agent),
        "fonction": profil.fonction if profil else "",
        "structure": _structure_de(plan.agent),
        "debut": plan.debut.isoformat(),
        "fin": plan.fin.isoformat(),
        "debut2": plan.debut2.isoformat() if plan.debut2 else None,
        "fin2": plan.fin2.isoformat() if plan.fin2 else None,
        "origine": plan.origine,
        "origine_libelle": plan.get_origine_display(),
        "palier": plan.palier,
        "palier_libelle": plan.get_palier_display(),
        "chez": _nom(plan.chez) if plan.chez_id else "",
        "etapes": _etapes(plan, acteurs),
        "moi": plan.agent_id == user.id,
        "droit": _droit(plan.agent),
        "traitable": refus is None,
        "blocage": "" if refus in (None, PAS_A_VOTRE_NIVEAU) else refus,
        "mouvements": [
            {
                "auteur": _nom(item.auteur),
                "action": item.action,
                "motif": item.motif,
                "debut": item.debut.isoformat() if item.debut else None,
                "fin": item.fin.isoformat() if item.fin else None,
                "debut2": item.debut2.isoformat() if item.debut2 else None,
                "fin2": item.fin2.isoformat() if item.fin2 else None,
                "quand": timezone.localtime(item.cree_le).strftime("%d/%m/%Y %H:%M"),
            }
            for item in plan.mouvements.all()[:6]
        ],
    }


def _structure_de(user) -> str:
    profil = _profil(user)
    return getattr(profil.structure, "nom", "") if profil and profil.structure_id else ""


def _reprise(item: RepriseConge, user, acteurs=None) -> dict:
    return {
        "id": item.id,
        "plan": item.plan_id,
        "agent": _nom(item.plan.agent),
        "demandeur": _nom(item.demandeur),
        "debut": item.debut.isoformat(),
        "fin": item.fin.isoformat(),
        "debut2": item.debut2.isoformat() if item.debut2 else None,
        "fin2": item.fin2.isoformat() if item.fin2 else None,
        "motif": item.motif,
        "palier": item.palier,
        "chez": _nom(item.chez) if item.chez_id else "",
        "traitable": (item.palier == RepriseConge.Palier.HIERARCHIE and item.chez_id == user.id)
        or (item.palier == RepriseConge.Palier.RH and _est_rh(user))
        or (item.palier == RepriseConge.Palier.SD and _est_sd_etape(user, item.plan.agent, acteurs))
        or (item.palier == RepriseConge.Palier.DRH and _est_valideur_final(user, item.plan.agent, acteurs)),
    }


def _brief(agent) -> dict:
    return {"matricule": agent.username, "nom": _nom(agent), "fonction": _profil(agent).fonction if _profil(agent) else "", "droit": _droit(agent)}


def _sans_dates(user, exercice: int) -> list[dict]:
    """Collaborateurs de ce compte (ou agents sans supérieur, pour l'équipe RH) qui n'ont pas encore de calendrier."""
    deja = set(PlanConge.objects.filter(exercice=exercice).values_list("agent_id", flat=True))
    manquants = []
    for agent in _participants().exclude(id__in=deja):
        palier, chez = _prochain(agent)
        if (chez is not None and chez.id == user.id) or (chez is None and palier == PlanConge.Palier.RH and _est_rh(user)):
            manquants.append(agent)
    return [_brief(agent) for agent in manquants]


def _collegues(user, exercice: int) -> list[dict]:
    """Les plages déjà prises par les collègues de la même structure, pour ne pas se placer dessus.

    Ce sont les calendriers de l'exercice (validés ou non), puis les congés demandés ou accordés depuis, hors refus.
    """
    from datetime import timedelta

    agent = Agent.objects.filter(matricule=user.username).first()
    if agent is None or not agent.structure:
        return []
    pairs = list(Agent.objects.filter(structure=agent.structure).exclude(matricule=user.username).values_list("matricule", flat=True))
    collegues: dict[str, dict] = {}
    for plan in PlanConge.objects.filter(exercice=exercice, agent__username__in=pairs).select_related("agent", "agent__profil"):
        collegues[plan.agent.username] = {
            "matricule": plan.agent.username,
            "nom": _nom(plan.agent),
            "debut": plan.debut.isoformat(),
            "fin": plan.fin.isoformat(),
            "debut2": plan.debut2.isoformat() if plan.debut2 else None,
            "fin2": plan.fin2.isoformat() if plan.fin2 else None,
            "palier": plan.palier,
            "palier_libelle": plan.get_palier_display(),
            "autres": [],
        }
    debut_annee = date(exercice - 1, 1, 1)
    demandes = (
        Demande.objects.filter(agent__matricule__in=pairs, categorie="conge", debut__isnull=False, fin__isnull=False, fin__gte=debut_annee)
        .exclude(etape__icontains="refus")
        .select_related("agent")
        .order_by("debut")
    )
    for demande in demandes:
        dernier = demande.fin - timedelta(days=1)  # `fin` est le jour de reprise
        entree = collegues.get(demande.agent.matricule)
        if entree is None:
            collegues[demande.agent.matricule] = {
                "matricule": demande.agent.matricule,
                "nom": demande.agent.nom_complet,
                "debut": demande.debut.isoformat(),
                "fin": dernier.isoformat(),
                "debut2": None,
                "fin2": None,
                "palier": "demande",
                "palier_libelle": "Congé demandé",
                "autres": [],
            }
            continue
        deja = {(entree["debut"], entree["fin"]), (entree["debut2"], entree["fin2"])} | {(a["debut"], a["fin"]) for a in entree["autres"]}
        if (demande.debut.isoformat(), dernier.isoformat()) not in deja:
            entree["autres"].append({"debut": demande.debut.isoformat(), "fin": dernier.isoformat()})
    return list(collegues.values())


def _chevauchements_du_chef(user, exercice: int) -> list[dict]:
    """Chevauchements entre les collaborateurs directs de ce compte, tous calendriers confondus."""
    plans = list(PlanConge.objects.filter(exercice=exercice, agent__profil__superieur=user).select_related("agent"))
    return _chevauchements(plans)


def _centralise(exercice: int) -> dict:
    """Situation centralisée des congés : par structure, où en sont les calendriers et où ils se chevauchent."""
    plans = list(PlanConge.objects.filter(exercice=exercice).select_related("agent", "agent__profil", "agent__profil__structure", "chez"))
    structures: dict[str, list[PlanConge]] = {}
    for plan in plans:
        structures.setdefault(_structure_de(plan.agent) or "Sans structure", []).append(plan)
    lignes = []
    for nom in sorted(structures):
        groupe = structures[nom]
        compte = {palier: sum(1 for plan in groupe if plan.palier == palier) for palier, _libelle in PlanConge.Palier.choices}
        lignes.append({
            "structure": nom,
            "plans": len(groupe),
            "par_palier": compte,
            "chevauchements": _chevauchements(groupe),
        })
    participants = _participants().count()
    return {
        "participants": participants,
        "deposes": len(plans),
        "sans_calendrier": max(participants - len(plans), 0),
        "structures": lignes,
    }


def _role(user, acteurs=None) -> str:
    if _est_valideur_final(user, None, acteurs):
        return "final"
    if _est_sd_etape(user, None, acteurs):
        return "sd"
    if _est_drh(user):
        return "drh"
    if _est_rh(user):
        return "rh"
    return "chef" if Profil.objects.filter(superieur=user).exists() else "agent"


def _realigner_n1() -> None:
    """Le N+1 d'un agent peut changer après le dépôt : les calendriers et les demandes de modification qui attendent encore son supérieur le suivent."""
    from .demande_acte import realigner_n1

    realigner_n1()
    for plan in PlanConge.objects.filter(palier=PlanConge.Palier.HIERARCHIE).select_related("agent", "agent__profil", "chez"):
        palier, chez = _prochain(plan.agent)
        if palier == PlanConge.Palier.HIERARCHIE and chez is not None and chez.id == plan.chez_id:
            continue
        plan.palier, plan.chez = palier, chez
        plan.save(update_fields=["palier", "chez"])
        if chez is not None:
            _notifier(chez, "Calendrier de congés à valider", f"Le calendrier de {_nom(plan.agent)} vous attend : vous êtes maintenant son supérieur.")
        else:
            _prevenir_rh("Calendrier de congés à valider", f"{_nom(plan.agent)} n'a plus de N+1 : son calendrier attend l'équipe RH.")
    for reprise in RepriseConge.objects.filter(palier=RepriseConge.Palier.HIERARCHIE).select_related("plan__agent", "plan__agent__profil", "chez"):
        palier, chez = _prochain(reprise.plan.agent)
        if palier == PlanConge.Palier.HIERARCHIE and chez is not None and chez.id == reprise.chez_id:
            continue
        reprise.palier = RepriseConge.Palier.HIERARCHIE if palier == PlanConge.Palier.HIERARCHIE else RepriseConge.Palier.RH
        reprise.chez = chez
        reprise.save(update_fields=["palier", "chez"])


def _tableau(user, exercice: int | None = None) -> dict:
    _realigner_n1()
    exercice = exercice or timezone.localdate().year
    acteurs = _Acteurs()
    role = _role(user, acteurs)
    visibles = PlanConge.objects.filter(exercice=exercice).select_related("agent", "agent__profil", "agent__profil__structure", "chez").prefetch_related("mouvements", "mouvements__auteur")
    if role not in ROLES_CENTRALISES:
        visibles = visibles.filter(Q(agent=user) | Q(chez=user) | Q(agent__profil__superieur=user))
    plans = [_ligne(item, user, acteurs) for item in visibles]
    reprises = [
        _reprise(item, user, acteurs)
        for item in RepriseConge.objects.filter(plan__exercice=exercice).select_related("plan__agent", "demandeur", "chez")
        if role in ROLES_CENTRALISES or item.demandeur_id == user.id or item.chez_id == user.id or item.plan.agent_id == user.id
    ]
    moi = next((item for item in plans if item["moi"]), None)
    # Le calendrier reste ouvert chez l'agent tant que son N+1 ne l'a pas validé.
    formulaire = not _est_drh_en_titre(user) and (moi is None or moi["palier"] in {PlanConge.Palier.AGENT, PlanConge.Palier.HIERARCHIE})
    existants = set(PlanConge.objects.values_list("exercice", flat=True))
    reponse = {
        "exercice": exercice,
        "exercices": sorted(existants | {timezone.localdate().year}, reverse=True),
        "droit_moi": _droit(user),
        "collegues": _collegues(user, exercice),
        "role": role,
        "formulaire": formulaire,
        "sans_dates": _sans_dates(user, exercice),
        "chevauchements": _chevauchements_du_chef(user, exercice) if role == "chef" else [],
        "compteurs": {
            "chez_moi": sum(1 for item in plans if item["traitable"]),
            "chez_hierarchie": PlanConge.objects.filter(exercice=exercice, palier=PlanConge.Palier.HIERARCHIE).count(),
            "chez_rh": PlanConge.objects.filter(exercice=exercice, palier=PlanConge.Palier.RH).count(),
            "chez_sd": PlanConge.objects.filter(exercice=exercice, palier=PlanConge.Palier.SD).count(),
            "chez_final": PlanConge.objects.filter(exercice=exercice, palier=PlanConge.Palier.DRH).count(),
            "publies": PlanConge.objects.filter(exercice=exercice, palier=PlanConge.Palier.PUBLIE).count(),
        },
        "valideur_final": acteurs.libelle_final,
        # Étape du sous-directeur du personnel : active seulement tant que le DRH n'est pas nommé.
        "etape_sd": bool(acteurs.sd),
        "apres_rh": "Sous-directeur du personnel" if acteurs.sd else acteurs.libelle_final,
        "plans": plans,
        "reprises": reprises,
    }
    if role in ROLES_CENTRALISES:
        reponse["centralise"] = _centralise(exercice)
    return reponse


def _choisir(corps, filtre):
    """Plans visés par une validation groupée : tous ceux du palier, ou la liste `ids` de la requête."""
    ids = corps.get("ids")
    if isinstance(ids, list) and ids:
        try:
            return filtre.filter(id__in=[int(item) for item in ids])
        except (TypeError, ValueError):
            return filtre.none()
    return filtre


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def tableau(request):
    return Response(_tableau(request.user, _exercice(request.query_params)))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@en_arriere_plan("État des congés")
def exporter(request):
    """PDF de l'état des congés : soldes, calendriers de l'exercice et demandes en cours."""
    # L'état couvre tout le ministère (soldes et demandes de chaque agent) : il est réservé à la DRH et à l'équipe RH.
    if not (_est_drh(request.user) or _est_rh(request.user)):
        return Response({"detail": "Cet état est réservé à la DRH et à l'équipe RH."}, status=403)
    from .rapports.documents import rendre_etat_conges

    annee = timezone.localdate().year
    totaux = Agent.objects.aggregate(acquis=Sum("conges_acquis"), consommes=Sum("conges_consommes"), reports=Sum("report_conges"))
    plans = list(PlanConge.objects.filter(exercice=annee).select_related("agent", "agent__profil"))
    cloturees = {Absence.Instruction.SIGNE, Absence.Instruction.REJETE, Absence.Instruction.DECALE}
    demandes = list(Absence.objects.exclude(instruction="").exclude(instruction__in=cloturees).select_related("agent").order_by("debut"))
    contenu = rendre_etat_conges(annee, totaux, plans, demandes)
    nom = f"etat-conges-{annee}.pdf"
    reponse = HttpResponse(contenu, content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{nom}"'
    return reponse


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@exiger_hors_ligne(CONGE)
@idempotente
def deposer(request):
    """L'agent dépose son calendrier, ou le modifie tant que son N+1 ne l'a pas validé.

    La saisie peut venir de la file hors ligne : rejouée, elle ne se fait qu'une fois, et elle est refusée si le N+1 a validé entre-temps.
    """
    if _est_drh_en_titre(request.user):
        return Response({"detail": "Le DRH ne dépose pas son propre calendrier : il valide celui des autres."}, status=403)
    exercice = _exercice(request.data)
    existant = PlanConge.objects.filter(exercice=exercice, agent=request.user).first()
    if existant is not None and existant.palier not in {PlanConge.Palier.AGENT, PlanConge.Palier.HIERARCHIE}:
        return Response({"detail": "Votre N+1 a déjà validé vos dates : demandez une modification motivée."}, status=409)
    periode = _periode(request.data)
    if isinstance(periode, Response):
        return periode
    refus = _dans_l_exercice(periode, exercice) or _controler_droit(request.user, periode)
    if refus:
        return refus
    palier, chez = _prochain(request.user)
    plan, _cree = PlanConge.objects.update_or_create(
        exercice=exercice, agent=request.user,
        defaults={"debut": periode[0], "fin": periode[1], "debut2": periode[2], "fin2": periode[3], "origine": PlanConge.Origine.SAISIE, "palier": palier, "chez": chez},
    )
    _tracer(plan, request.user, "soumis")
    if chez:
        _notifier(chez, "Congés reçus", f"{_nom(request.user)} a choisi {_texte_periodes(*periode)}. Vous pouvez les harmoniser avec ceux de votre équipe.")
    else:
        _prevenir_rh("Congés reçus", f"{_nom(request.user)} a choisi {_texte_periodes(*periode)}.")
    return Response(_tableau(request.user, exercice))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def fixer(request):
    """Le responsable fixe les dates d'un collaborateur qui n'a pas choisi les siennes."""
    exercice = _exercice(request.data)
    agent = get_object_or_404(User, username=str(request.data.get("matricule") or "").strip())
    if PlanConge.objects.filter(exercice=exercice, agent=agent).exists():
        return Response({"detail": "Cet agent a déjà des dates."}, status=409)
    palier, chez = _prochain(agent)
    if not ((chez is not None and chez.id == request.user.id) or (chez is None and palier == PlanConge.Palier.RH and _est_rh(request.user))):
        return Response({"detail": "Seul le responsable de cet agent fixe ses dates."}, status=403)
    periode = _periode(request.data)
    if isinstance(periode, Response):
        return periode
    refus = _dans_l_exercice(periode, exercice) or _controler_droit(agent, periode, f"Les congés de {_nom(agent)}")
    if refus:
        return refus
    plan = PlanConge.objects.create(
        exercice=exercice, agent=agent, debut=periode[0], fin=periode[1], debut2=periode[2], fin2=periode[3],
        origine=PlanConge.Origine.CHEF, palier=palier, chez=chez,
    )
    _tracer(plan, request.user, "fixe")
    _notifier(
        agent, "Vos congés ont été fixés",
        f"{_nom(request.user)} a fixé vos congés {_texte_periodes(*periode)}, vous n'aviez pas choisi vos dates.",
        urgente=True,
    )
    return Response(_tableau(request.user, exercice))


def _modifier(plan: PlanConge, user, periode: tuple, motif: str) -> Response | None:
    change = periode != (plan.debut, plan.fin, plan.debut2, plan.fin2)
    if change and not motif:
        return Response({"detail": "Joignez l'explication de la modification."}, status=400)
    _appliquer_periodes(plan, periode)
    if change:
        _tracer(plan, user, "modifie", motif)
        _notifier(
            plan.agent, "Vos congés ont été modifiés",
            f"{_nom(user)} a modifié vos dates : {_texte_periodes(*periode)}. Motif : {motif}",
            urgente=True,
        )
    return None


def _arreter(plan: PlanConge, user, motif: str = "") -> None:
    """Le N+1 (ou l'équipe RH, quand l'agent n'a pas de N+1) valide : le calendrier est validé. Le DRH n'a pas de visa à donner, il voit la centralisation."""
    plan.palier = PlanConge.Palier.PUBLIE
    plan.chez = None
    plan.save(update_fields=["debut", "fin", "debut2", "fin2", "palier", "chez"])
    _tracer(plan, user, "publie", motif)
    _notifier(
        plan.agent, "Calendrier validé",
        f"Votre calendrier de congés {plan.exercice} est validé {_texte_periodes(plan.debut, plan.fin, plan.debut2, plan.fin2)}.",
        urgente=True,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def transmettre(request, pk: int):
    """Valide (et au besoin modifie, avec motif) le calendrier d'un seul collaborateur."""
    plan = get_object_or_404(PlanConge.objects.select_related("agent", "chez"), pk=pk)
    refus = _fenetre(request.user, plan)
    if refus:
        return Response({"detail": refus}, status=403 if refus == PAS_A_VOTRE_NIVEAU else 409)
    periode = _periode_du_plan(request.data, plan)
    if isinstance(periode, Response):
        return periode
    refus = _controler_droit(plan.agent, periode, f"Les congés de {_nom(plan.agent)}")
    if refus:
        return refus
    motif = str(request.data.get("motif") or "").strip()
    refus = _modifier(plan, request.user, periode, motif)
    if refus:
        return refus
    if plan.palier in {PlanConge.Palier.SD, PlanConge.Palier.DRH}:
        plan.save(update_fields=["debut", "fin", "debut2", "fin2"])
        return Response(_tableau(request.user, plan.exercice))
    _arreter(plan, request.user, motif)
    return Response(_tableau(request.user, plan.exercice))


def _change_depuis_la_saisie(request, exercice: int) -> Response | None:
    """Une validation en bloc faite hors ligne ne doit pas porter sur des dates que le valideur n'a pas vues."""
    if not request.headers.get(ENTETE_DIFFERE):
        return None
    if not MouvementPlanConge.objects.filter(plan__exercice=exercice, cree_le__gt=instant()).exclude(auteur=request.user).exists():
        return None
    return Response({"detail": "Des calendriers ont changé depuis votre validation hors ligne : relisez-les, puis validez de nouveau."}, status=409)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def valider_equipe(request):
    """Le N+1 valide d'un coup le calendrier annuel de ses collaborateurs, après avoir vu les chevauchements."""
    exercice = _exercice(request.data)
    perime = _change_depuis_la_saisie(request, exercice)
    if perime:
        return perime
    plans = list(
        _choisir(
            request.data,
            PlanConge.objects.filter(exercice=exercice, palier=PlanConge.Palier.HIERARCHIE, chez=request.user).select_related("agent", "agent__profil"),
        )
    )
    if not plans:
        return Response({"detail": "Aucun calendrier de votre équipe n'attend votre validation."}, status=409)
    for plan in plans:
        refus = _controler_droit(plan.agent, (plan.debut, plan.fin, plan.debut2, plan.fin2), f"Les congés de {_nom(plan.agent)}")
        if refus:
            return refus
    trouves = _chevauchements_du_chef(request.user, exercice)
    if trouves and not request.data.get("chevauchements_acceptes"):
        return Response({"detail": _texte_chevauchements(trouves), "chevauchements": trouves}, status=409)
    motif = str(request.data.get("motif") or "").strip()
    with transaction.atomic():
        for plan in plans:
            _arreter(plan, request.user, motif)
    return Response(_tableau(request.user, exercice))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def soumettre(request):
    """L'équipe RH valide les calendriers des agents qui n'ont pas de N+1 : elle valide à sa place, sans autre visa."""
    if not _est_rh(request.user):
        return Response({"detail": "L'équipe RH transmet les calendriers à l'étape suivante."}, status=403)
    exercice = _exercice(request.data)
    perime = _change_depuis_la_saisie(request, exercice)
    if perime:
        return perime
    plans = list(_choisir(request.data, PlanConge.objects.filter(exercice=exercice, palier=PlanConge.Palier.RH).select_related("agent")))
    if not plans:
        return Response({"detail": "Aucun calendrier n'attend l'équipe RH."}, status=409)
    with transaction.atomic():
        for plan in plans:
            _arreter(plan, request.user)
    return Response(_tableau(request.user, exercice))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def transmettre_final(request):
    """Le sous-directeur du personnel valide les calendriers et les transmet au DAAF qui assume l'intérim du DRH."""
    exercice = _exercice(request.data)
    perime = _change_depuis_la_saisie(request, exercice)
    if perime:
        return perime
    acteurs = _Acteurs()
    attendus = list(_choisir(request.data, PlanConge.objects.filter(exercice=exercice, palier=PlanConge.Palier.SD).select_related("agent")))
    plans = [plan for plan in attendus if _est_sd_etape(request.user, plan.agent, acteurs)]
    if not plans:
        if not _est_sd_etape(request.user, None, acteurs):
            return Response({"detail": "Seul le sous-directeur du personnel valide à cette étape, tant que le DRH n'est pas nommé."}, status=403)
        return Response({"detail": "Aucun calendrier n'attend le sous-directeur du personnel."}, status=409)
    with transaction.atomic():
        for plan in plans:
            plan.palier = PlanConge.Palier.DRH
            plan.chez = None
            plan.save(update_fields=["palier", "chez"])
            _tracer(plan, request.user, "transmis")
    _prevenir_valideurs("Calendriers de congés à valider", f"{_nom(request.user)} vous transmet {len(plans)} calendrier(s) de congés {exercice}.", acteurs)
    return Response(_tableau(request.user, exercice))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def renvoyer(request, pk: int):
    """Le sous-directeur du personnel ou la validation finale renvoie un calendrier à l'équipe RH, avec la modification demandée."""
    plan = get_object_or_404(PlanConge.objects.select_related("agent"), pk=pk, palier__in=[PlanConge.Palier.SD, PlanConge.Palier.DRH])
    acteurs = _Acteurs()
    habilite = _est_sd_etape(request.user, plan.agent, acteurs) if plan.palier == PlanConge.Palier.SD else _est_valideur_final(request.user, plan.agent, acteurs)
    if not habilite:
        return Response({"detail": "Seul celui qui a le plan à son niveau le renvoie pour modification."}, status=403)
    motif = str(request.data.get("motif") or "").strip()
    if not motif:
        return Response({"detail": "Indiquez la modification demandée."}, status=400)
    periode = _periode_du_plan(request.data, plan)
    if isinstance(periode, Response):
        return periode
    refus = _controler_droit(plan.agent, periode, f"Les congés de {_nom(plan.agent)}")
    if refus:
        return refus
    _appliquer_periodes(plan, periode)
    plan.palier = PlanConge.Palier.RH
    plan.chez = None
    plan.save(update_fields=["debut", "fin", "debut2", "fin2", "palier", "chez"])
    _tracer(plan, request.user, "demande", motif)
    _notifier(plan.agent, "Une modification de vos congés est demandée", f"{_nom(request.user)} demande une modification. Motif : {motif}", urgente=True)
    _prevenir_rh("Plan renvoyé par la validation", f"{_nom(plan.agent)} : {motif}")
    return Response(_tableau(request.user, plan.exercice))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def publier(request):
    """La validation finale valide les calendriers qui lui sont parvenus."""
    exercice = _exercice(request.data)
    perime = _change_depuis_la_saisie(request, exercice)
    if perime:
        return perime
    acteurs = _Acteurs()
    attendus = list(_choisir(request.data, PlanConge.objects.filter(exercice=exercice, palier=PlanConge.Palier.DRH).select_related("agent")))
    plans = [plan for plan in attendus if _est_valideur_final(request.user, plan.agent, acteurs)]
    if not plans:
        if not _est_valideur_final(request.user, None, acteurs):
            return Response({"detail": "Seul le DRH, ou le DAAF qui assume son intérim, valide le calendrier."}, status=403)
        return Response({"detail": "Aucun calendrier n'attend la validation finale."}, status=409)
    with transaction.atomic():
        for plan in plans:
            plan.palier = PlanConge.Palier.PUBLIE
            plan.chez = None
            plan.save(update_fields=["palier", "chez"])
            _tracer(plan, request.user, "publie")
            _notifier(
                plan.agent, "Calendrier validé",
                f"Votre calendrier de congés {exercice} est validé {_texte_periodes(plan.debut, plan.fin, plan.debut2, plan.fin2)}.",
                urgente=True,
            )
    return Response(_tableau(request.user, exercice))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def reprendre(request, pk: int):
    plan = get_object_or_404(PlanConge.objects.select_related("agent"), pk=pk, palier=PlanConge.Palier.PUBLIE)
    if plan.agent_id != request.user.id and not _est_rh(request.user):
        return Response({"detail": "L'agent, ou l'équipe RH pour lui, demande la modification."}, status=403)
    if plan.reprises.exclude(palier__in=[RepriseConge.Palier.ACCEPTEE, RepriseConge.Palier.REFUSEE]).exists():
        return Response({"detail": "Une demande de modification est déjà en cours."}, status=409)
    periode = _periode(request.data)
    if isinstance(periode, Response):
        return periode
    refus = _controler_droit(plan.agent, periode, f"Les congés de {_nom(plan.agent)}")
    if refus:
        return refus
    motif = str(request.data.get("motif") or "").strip()
    if not motif:
        return Response({"detail": "Indiquez le motif de la demande."}, status=400)
    palier, chez = _prochain(plan.agent)
    if palier == PlanConge.Palier.RH:
        palier = RepriseConge.Palier.RH
    reprise = RepriseConge.objects.create(
        plan=plan, demandeur=request.user, debut=periode[0], fin=periode[1], debut2=periode[2], fin2=periode[3], motif=motif, palier=palier, chez=chez,
    )
    if chez:
        _notifier(chez, "Demande de modification de congés", f"{_nom(plan.agent)} demande {_texte_periodes(*periode)}. Motif : {motif}")
    return Response(_reprise(reprise, request.user), status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def suivre_reprise(request, pk: int):
    reprise = get_object_or_404(RepriseConge.objects.select_related("plan__agent", "demandeur", "chez"), pk=pk)
    ligne = _reprise(reprise, request.user)
    if not ligne["traitable"]:
        return Response({"detail": "Cette demande n'est pas à votre niveau."}, status=403)
    sens = str(request.data.get("sens") or "transmettre")
    motif = str(request.data.get("motif") or "").strip()
    decide = reprise.palier in {RepriseConge.Palier.HIERARCHIE, RepriseConge.Palier.RH, RepriseConge.Palier.DRH}
    if decide and (sens == "accepter" or (sens == "transmettre" and reprise.palier != RepriseConge.Palier.DRH)):
        plan = reprise.plan
        _appliquer_periodes(plan, (reprise.debut, reprise.fin, reprise.debut2, reprise.fin2))
        plan.save(update_fields=["debut", "fin", "debut2", "fin2"])
        reprise.palier = RepriseConge.Palier.ACCEPTEE
        reprise.chez = None
        reprise.save(update_fields=["palier", "chez"])
        _tracer(plan, request.user, "reprise", reprise.motif)
        _notifier(plan.agent, "Modification de congés acceptée", f"{_nom(request.user)} a accepté {_texte_periodes(plan.debut, plan.fin, plan.debut2, plan.fin2)}. Motif initial : {reprise.motif}")
        return Response(_tableau(request.user, plan.exercice))
    if decide and sens == "refuser":
        if not motif:
            return Response({"detail": "Indiquez le motif du refus."}, status=400)
        reprise.palier = RepriseConge.Palier.REFUSEE
        reprise.chez = None
        reprise.save(update_fields=["palier", "chez"])
        _notifier(reprise.plan.agent, "Modification de congés refusée", f"{_nom(request.user)} a refusé. Motif : {motif}")
        return Response(_tableau(request.user, reprise.plan.exercice))
    if reprise.palier == RepriseConge.Palier.RH:
        reprise.palier = _Acteurs().apres_rh_reprise
        reprise.chez = None
    elif reprise.palier == RepriseConge.Palier.SD:
        reprise.palier = RepriseConge.Palier.DRH
        reprise.chez = None
    else:
        palier, chez = _prochain(request.user)
        reprise.palier = RepriseConge.Palier.RH if palier == PlanConge.Palier.RH else RepriseConge.Palier.HIERARCHIE
        reprise.chez = chez
    reprise.save(update_fields=["palier", "chez"])
    if reprise.chez_id:
        _notifier(reprise.chez, "Demande de modification à transmettre", f"{_nom(reprise.plan.agent)} : {reprise.motif}")
    elif reprise.palier == RepriseConge.Palier.SD:
        _prevenir_sd("Demande de modification de congés", f"{_nom(reprise.plan.agent)} : {reprise.motif}")
    elif reprise.palier == RepriseConge.Palier.DRH:
        _prevenir_valideurs("Demande de modification de congés", f"{_nom(reprise.plan.agent)} : {reprise.motif}")
    return Response(_tableau(request.user, reprise.plan.exercice))
