"""Planification annuelle des congés : ouverture, remontée hiérarchique, arrêté du DRH."""

import re
from datetime import datetime, timedelta

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .taches import en_arriere_plan
from .models import Absence, Agent, CampagnePlanConge, Demande, MouvementPlanConge, Notification, PlanConge, Profil, Publication, RepriseConge

LIEN = "/app/carrieres/conges"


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
    # Le compte administrateur tient tous les droits : il lance et arrête la campagne comme le DRH.
    if profil.administrateur or profil.role == "DRH":
        return True
    return profil.role == "Directeur" and getattr(profil.structure, "code", "") == "drh"


def _est_drh_en_titre(user) -> bool:
    """Le DRH lui-même, pas le compte administrateur : seul lui ne dépose pas son calendrier, puisqu'il l'arrête."""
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


def _periode(corps) -> tuple | Response:
    """(début, fin, début2, fin2) lus dans la requête ; la seconde période est facultative."""
    return _valider_periodes(_date(corps.get("debut")), _date(corps.get("fin")), _date(corps.get("debut2")), _date(corps.get("fin2")))


def _droit(user) -> int | None:
    """Jours de congé annuel auxquels l'agent a réellement droit (acquis moins consommés) ; None si le compte n'a pas de dossier."""
    agent = Agent.objects.filter(matricule=user.username).first()
    return agent.reliquat_conges if agent else None


def _controler_droit(user, periode: tuple, qui: str = "Vos congés") -> Response | None:
    """Les deux temps réunis donnent exactement le congé auquel l'agent a droit."""
    droit = _droit(user)
    if not droit:
        return None
    total = sum((fin - debut).days + 1 for debut, fin in ((periode[0], periode[1]), (periode[2], periode[3])) if debut and fin)
    if total != droit:
        manque = droit - total
        precision = f"il en reste {manque} à placer" if manque > 0 else f"{-manque} de trop"
        return Response({"detail": f"{qui} doivent totaliser {droit} jours : {total} choisis, {precision}."}, status=400)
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


def _placer(plan: PlanConge, palier: str, chez) -> None:
    plan.palier = palier
    plan.chez = chez
    plan.save(update_fields=["palier", "chez", "debut", "fin", "debut2", "fin2", "origine"])


def _tracer(plan, auteur, action: str, motif: str = "") -> None:
    MouvementPlanConge.objects.create(
        plan=plan, auteur=auteur, action=action, motif=motif, debut=plan.debut, fin=plan.fin, debut2=plan.debut2, fin2=plan.fin2,
    )


def _campagne() -> CampagnePlanConge | None:
    return CampagnePlanConge.objects.order_by("-exercice").first()


def _duree_hierarchie(campagne: CampagnePlanConge) -> int:
    return max((campagne.limite_hierarchie - campagne.limite_agents).days, 1)


def _dans_le_delai(campagne: CampagnePlanConge, jour):
    return min(jour, campagne.delai)


def _avancer(campagne: CampagnePlanConge) -> None:
    """Ferme le choix des agents. Les dates manquantes restent à fixer par leur responsable."""
    if campagne.cloturee_le is not None or campagne.statut != CampagnePlanConge.Statut.OUVERTE or timezone.localdate() <= campagne.limite_agents:
        return
    campagne.statut = CampagnePlanConge.Statut.REMONTEE
    campagne.save(update_fields=["statut"])
    deja = set(campagne.plans.values_list("agent_id", flat=True))
    prevenus: dict[int, tuple] = {}
    for agent in _participants().exclude(id__in=deja):
        palier, chez = _prochain(agent)
        if chez is not None:
            prevenus[chez.id] = (chez, campagne.limite_hierarchie)
        elif palier == PlanConge.Palier.RH:
            for rh in _participants():
                if _est_rh(rh):
                    prevenus[rh.id] = (rh, campagne.limite_rh)
    for personne, echeance in prevenus.values():
        _notifier(
            personne, "Congés à fixer",
            f"La date limite des agents est passée. Fixez les dates de ceux qui n'ont pas choisi, avant le {echeance:%d/%m/%Y}.",
            urgente=True,
        )


def _peut_voir(user, plan: PlanConge) -> bool:
    if plan.agent_id == user.id or _est_drh(user) or _est_rh(user):
        return True
    return plan.chez_id == user.id or plan.reprises.filter(chez=user).exists()


def _fenetre(user, plan: PlanConge) -> str | None:
    """None si ce compte peut traiter le plan maintenant, sinon la raison du refus."""
    aujourd_hui = timezone.localdate()
    campagne = plan.campagne
    if plan.palier == PlanConge.Palier.HIERARCHIE and plan.chez_id == user.id:
        if aujourd_hui <= campagne.limite_agents:
            return (
                f"Les agents choisissent jusqu'au {campagne.limite_agents:%d/%m/%Y}. "
                f"Vous centraliserez ensuite, jusqu'au {campagne.limite_hierarchie:%d/%m/%Y}."
            )
        if plan.echeance and aujourd_hui > plan.echeance:
            return f"Votre date limite était le {plan.echeance:%d/%m/%Y}."
        return None
    if plan.palier == PlanConge.Palier.RH and _est_rh(user):
        borne = plan.echeance or campagne.limite_rh
        if aujourd_hui > borne:
            return f"La date limite de l'équipe RH était le {borne:%d/%m/%Y}."
        return None
    if plan.palier == PlanConge.Palier.DRH and _est_drh(user):
        borne = plan.echeance or campagne.limite_drh
        if aujourd_hui > borne:
            return f"La date limite du DRH était le {borne:%d/%m/%Y}."
        return None
    return "Ce plan n'est pas à votre niveau."


def _peut_traiter(user, plan: PlanConge) -> bool:
    return _fenetre(user, plan) is None


def _ligne(plan: PlanConge, user) -> dict:
    profil = _profil(plan.agent)
    return {
        "id": plan.id,
        "matricule": plan.agent.username,
        "nom": _nom(plan.agent),
        "fonction": profil.fonction if profil else "",
        "debut": plan.debut.isoformat(),
        "fin": plan.fin.isoformat(),
        "debut2": plan.debut2.isoformat() if plan.debut2 else None,
        "fin2": plan.fin2.isoformat() if plan.fin2 else None,
        "origine": plan.origine,
        "origine_libelle": plan.get_origine_display(),
        "echeance": plan.echeance.isoformat() if plan.echeance else None,
        "palier": plan.palier,
        "palier_libelle": plan.get_palier_display(),
        "chez": _nom(plan.chez) if plan.chez_id else "",
        "moi": plan.agent_id == user.id,
        "droit": _droit(plan.agent),
        "traitable": _peut_traiter(user, plan),
        "blocage": "" if (refus := _fenetre(user, plan)) in (None, "Ce plan n'est pas à votre niveau.") else refus,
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


def _reprise(item: RepriseConge, user) -> dict:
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
        or (item.palier == RepriseConge.Palier.DRH and _est_drh(user)),
    }


def _phase(campagne: CampagnePlanConge) -> str:
    if campagne.cloturee_le is not None:
        return "cloturee"
    if campagne.statut == CampagnePlanConge.Statut.ACCORD:
        return "accord"
    if campagne.statut == CampagnePlanConge.Statut.PUBLIEE:
        return "publiee"
    if campagne.statut == CampagnePlanConge.Statut.SOUMIS:
        return "drh"
    aujourd_hui = timezone.localdate()
    if campagne.statut == CampagnePlanConge.Statut.OUVERTE and aujourd_hui <= campagne.limite_agents:
        return "agents"
    if aujourd_hui <= campagne.limite_hierarchie:
        return "hierarchie"
    if aujourd_hui <= campagne.limite_rh:
        return "rh"
    return "drh"


def _sans_dates(user, campagne: CampagnePlanConge) -> list[dict]:
    if _phase(campagne) not in {"hierarchie", "rh"}:
        return []
    deja = set(campagne.plans.values_list("agent_id", flat=True))
    manquants = []
    for agent in _participants().exclude(id__in=deja).select_related("profil"):
        palier, chez = _prochain(agent)
        if chez is not None and chez.id == user.id and timezone.localdate() <= campagne.limite_hierarchie:
            manquants.append(agent)
        elif chez is None and palier == PlanConge.Palier.RH and _est_rh(user) and timezone.localdate() <= campagne.limite_rh:
            manquants.append(agent)
    return [
        {"matricule": agent.username, "nom": _nom(agent), "fonction": _profil(agent).fonction if _profil(agent) else "", "droit": _droit(agent)}
        for agent in manquants
    ]


def _limites(campagne: CampagnePlanConge) -> list[dict]:
    return [
        {"niveau": "agents", "libelle": "Agents", "date": campagne.limite_agents.isoformat()},
        {"niveau": "hierarchie", "libelle": "Responsables", "date": campagne.limite_hierarchie.isoformat()},
        {"niveau": "rh", "libelle": "Équipe RH", "date": campagne.limite_rh.isoformat()},
        {"niveau": "drh", "libelle": "DRH", "date": campagne.limite_drh.isoformat()},
    ]


def _collegues(user, campagne: CampagnePlanConge | None) -> list[dict]:
    """Les plages déjà prises par les collègues de la même structure, pour ne pas se placer dessus.

    Ce sont les congés choisis à la campagne (validés ou non), puis les congés demandés ou accordés depuis, hors refus.
    """
    from datetime import date, timedelta

    agent = Agent.objects.filter(matricule=user.username).first()
    if agent is None or not agent.structure:
        return []
    pairs = list(Agent.objects.filter(structure=agent.structure).exclude(matricule=user.username).values_list("matricule", flat=True))
    collegues: dict[str, dict] = {}
    if campagne is not None:
        for plan in campagne.plans.filter(agent__username__in=pairs).select_related("agent", "agent__profil"):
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
    debut_annee = date(timezone.localdate().year - 1, 1, 1)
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


def _tableau(user) -> dict:
    campagne = _campagne()
    if campagne:
        _avancer(campagne)
        campagne.refresh_from_db()
    plans = []
    reprises = []
    if campagne:
        visibles = campagne.plans.select_related("agent", "agent__profil", "chez", "campagne").prefetch_related("mouvements", "mouvements__auteur")
        if not _est_drh(user) and not _est_rh(user):
            visibles = visibles.filter(Q(agent=user) | Q(chez=user))
        plans = [_ligne(item, user) for item in visibles]
        reprises = [
            _reprise(item, user)
            for item in RepriseConge.objects.filter(plan__campagne=campagne).select_related("plan__agent", "demandeur", "chez")
            if _est_drh(user) or _est_rh(user) or item.demandeur_id == user.id or item.chez_id == user.id or item.plan.agent_id == user.id
        ]
    moi = next((item for item in plans if item["moi"]), None)
    phase = _phase(campagne) if campagne else ""
    formulaire = bool(
        campagne and phase == "agents" and not _est_drh_en_titre(user) and (moi is None or moi["palier"] == PlanConge.Palier.AGENT)
    )
    return {
        "droit_moi": _droit(user),
        "collegues": _collegues(user, campagne),
        "role": "drh" if _est_drh(user) else "rh" if _est_rh(user) else "chef" if Profil.objects.filter(superieur=user).exists() else "agent",
        "campagne": None if campagne is None else {
            "id": campagne.id,
            "exercice": campagne.exercice,
            "statut": campagne.statut,
            "statut_libelle": campagne.get_statut_display(),
            "phase": phase,
            # Close : arrêté publié, ou clôturée par l'équipe RH. L'espace de l'agent ne la montre plus.
            "cloturee": campagne.statut == CampagnePlanConge.Statut.PUBLIEE or campagne.cloturee_le is not None,
            "delai": campagne.delai.isoformat(),
            "limites": _limites(campagne),
            "communique": campagne.communique,
            "formulaire": formulaire,
            "sans_dates": _sans_dates(user, campagne),
            "en_attente_hierarchie": campagne.plans.filter(palier=PlanConge.Palier.HIERARCHIE).count(),
            "chez_rh": campagne.plans.filter(palier=PlanConge.Palier.RH).count(),
            "participants": _participants().count(),
        },
        "plans": plans,
        "reprises": reprises,
    }


def _publier_communique(campagne: CampagnePlanConge, user) -> None:
    # La référence est unique : une campagne supprimée laisse son communiqué. On le remet à jour.
    Publication.objects.update_or_create(
        reference=f"PLAN-CONGES-{campagne.exercice}",
        defaults={
            "nature": Publication.Nature.COMMUNIQUE,
            "urgence": Publication.Urgence.IMPORTANT,
            "intitule": f"Planification des congés annuels {campagne.exercice}",
            "corps": campagne.communique,
            "perimetre": Publication.Perimetre.TOUS,
            "statut": Publication.Statut.DIFFUSE,
            "signataire": _nom(user),
            "auteur": user,
            "publiee_le": timezone.now(),
            "accuse": False,
        },
    )
    # Un seul enregistrement pour tous les agents : une notification par personne
    # bloquait la réponse, alors que la campagne était déjà ouverte.
    maintenant = timezone.now()
    titre = f"Planification des congés {campagne.exercice}"
    message = f"Choisissez vos dates avant le {campagne.limite_agents:%d/%m/%Y}. Passé ce délai, votre responsable les fixera."[:280]
    Notification.objects.bulk_create(
        [
            Notification(
                destinataire=agent, categorie="demande", titre=titre, message=message,
                lien=LIEN, urgente=True, creee_le=maintenant,
            )
            for agent in _participants()
        ],
        batch_size=400,
    )


def _bornes(corps) -> tuple | Response:
    delai = _date(corps.get("delai"))
    agents = _date(corps.get("limite_agents"))
    hierarchie = _date(corps.get("limite_hierarchie"))
    rh = _date(corps.get("limite_rh"))
    drh = _date(corps.get("limite_drh"))
    if delai is None or agents is None or hierarchie is None or rh is None or drh is None:
        return Response({"detail": "Indiquez le délai de la campagne et l'échéance de chaque niveau."}, status=400)
    if not agents < hierarchie < rh < drh <= delai:
        return Response({"detail": "Chaque échéance suit celle du niveau précédent, et toutes restent dans le délai de la campagne."}, status=400)
    return delai, agents, hierarchie, rh, drh


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def tableau(request):
    return Response(_tableau(request.user))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@en_arriere_plan("État des congés")
def exporter(_request):
    """PDF de l'état des congés : soldes, campagne et plans arrêtés ou en cours."""
    from .rapports.documents import rendre_etat_conges

    annee = timezone.localdate().year
    totaux = Agent.objects.aggregate(acquis=Sum("conges_acquis"), consommes=Sum("conges_consommes"), reports=Sum("report_conges"))
    campagne = _campagne()
    plans = list(campagne.plans.select_related("agent", "agent__profil")) if campagne is not None else []
    cloturees = {Absence.Instruction.SIGNE, Absence.Instruction.REJETE, Absence.Instruction.DECALE}
    demandes = list(Absence.objects.exclude(instruction="").exclude(instruction__in=cloturees).select_related("agent").order_by("debut"))
    contenu = rendre_etat_conges(annee, totaux, campagne, plans, demandes)
    nom = f"etat-conges-{annee}.pdf"
    reponse = HttpResponse(contenu, content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{nom}"'
    return reponse


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def ouvrir(request):
    resultat = _ouvrir(request)
    if isinstance(resultat, Response):
        return resultat
    return Response(_tableau(request.user), status=201)


def _ouvrir(request) -> Response | CampagnePlanConge:
    if not (_est_rh(request.user) or _est_drh(request.user)):
        return Response({"detail": "L'équipe RH ouvre la planification, avec l'accord du DRH."}, status=403)
    if CampagnePlanConge.objects.exclude(statut=CampagnePlanConge.Statut.PUBLIEE).filter(cloturee_le__isnull=True).exists():
        return Response({"detail": "Une planification est déjà en cours : clôturez-la ou supprimez-la avant d'en ouvrir une autre."}, status=409)
    bornes = _bornes(request.data)
    if isinstance(bornes, Response):
        return bornes
    exercice = int(request.data.get("exercice") or timezone.localdate().year)
    communique = str(request.data.get("communique") or "").strip()
    if not communique:
        return Response({"detail": "Indiquez le texte du communiqué."}, status=400)
    if CampagnePlanConge.objects.filter(exercice=exercice).exists():
        return Response({"detail": f"L'exercice {exercice} a déjà une planification."}, status=409)
    directe = _est_drh(request.user)
    with transaction.atomic():
        campagne = CampagnePlanConge.objects.create(
            exercice=exercice, delai=bornes[0], limite_agents=bornes[1], limite_hierarchie=bornes[2], limite_rh=bornes[3], limite_drh=bornes[4],
            communique=communique,
            statut=CampagnePlanConge.Statut.OUVERTE if directe else CampagnePlanConge.Statut.ACCORD,
            ouverte_par=request.user, accordee_par=request.user if directe else None,
        )
        if directe:
            _publier_communique(campagne, request.user)
        else:
            for drh in User.objects.filter(profil__role="DRH"):
                _notifier(drh, "Accord sur la planification des congés", f"L'équipe RH propose d'ouvrir la campagne {exercice}. Votre accord est attendu.", urgente=True)
    return campagne


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def accorder(request):
    if not _est_drh(request.user):
        return Response({"detail": "Seul le DRH accorde l'ouverture."}, status=403)
    campagne = get_object_or_404(CampagnePlanConge, statut=CampagnePlanConge.Statut.ACCORD)
    campagne.statut = CampagnePlanConge.Statut.OUVERTE
    campagne.accordee_par = request.user
    campagne.save(update_fields=["statut", "accordee_par"])
    _publier_communique(campagne, request.user)
    return Response(_tableau(request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def deposer(request):
    campagne = _campagne()
    if campagne is not None:
        _avancer(campagne)
        campagne.refresh_from_db()
    if campagne is None or campagne.statut != CampagnePlanConge.Statut.OUVERTE or timezone.localdate() > campagne.limite_agents:
        detail = "La date limite des agents est passée. Votre responsable fixera vos dates." if campagne and campagne.statut == CampagnePlanConge.Statut.REMONTEE else "La planification n'est pas ouverte."
        return Response({"detail": detail}, status=409)
    if _est_drh_en_titre(request.user):
        return Response({"detail": "Le DRH ne dépose pas son propre calendrier dans cette campagne."}, status=403)
    if PlanConge.objects.filter(campagne=campagne, agent=request.user).exclude(palier=PlanConge.Palier.AGENT).exists():
        return Response({"detail": "Vos dates sont déjà transmises."}, status=409)
    periode = _periode(request.data)
    if isinstance(periode, Response):
        return periode
    refus = _controler_droit(request.user, periode)
    if refus:
        return refus
    palier, chez = _prochain(request.user)
    plan, _cree = PlanConge.objects.update_or_create(
        campagne=campagne, agent=request.user,
        defaults={
            "debut": periode[0], "fin": periode[1], "debut2": periode[2], "fin2": periode[3], "origine": PlanConge.Origine.SAISIE,
            "palier": palier, "chez": chez,
            "echeance": campagne.limite_hierarchie if palier == PlanConge.Palier.HIERARCHIE else campagne.limite_rh,
        },
    )
    _tracer(plan, request.user, "soumis")
    if chez:
        _notifier(
            chez, "Congés reçus",
            f"{_nom(request.user)} a choisi {_texte_periodes(*periode)}. Vous les viserez après le {campagne.limite_agents:%d/%m/%Y}.",
        )
    return Response(_tableau(request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def fixer(request):
    campagne = _campagne()
    if campagne is None:
        return Response({"detail": "Aucune planification n'est ouverte."}, status=404)
    _avancer(campagne)
    campagne.refresh_from_db()
    if timezone.localdate() <= campagne.limite_agents:
        return Response({"detail": "Les agents choisissent encore leurs dates."}, status=409)
    if campagne.statut not in {CampagnePlanConge.Statut.OUVERTE, CampagnePlanConge.Statut.REMONTEE}:
        return Response({"detail": "Les dates ne se fixent plus à ce stade."}, status=409)
    agent = get_object_or_404(User, username=str(request.data.get("matricule") or "").strip())
    if PlanConge.objects.filter(campagne=campagne, agent=agent).exists():
        return Response({"detail": "Cet agent a déjà des dates."}, status=409)
    palier, chez = _prochain(agent)
    if chez is not None and chez.id == request.user.id:
        if timezone.localdate() > campagne.limite_hierarchie:
            return Response({"detail": f"Votre date limite était le {campagne.limite_hierarchie:%d/%m/%Y}."}, status=409)
        echeance = campagne.limite_hierarchie
    elif chez is None and palier == PlanConge.Palier.RH and _est_rh(request.user):
        if timezone.localdate() > campagne.limite_rh:
            return Response({"detail": f"La date limite de l'équipe RH était le {campagne.limite_rh:%d/%m/%Y}."}, status=409)
        echeance = campagne.limite_rh
    else:
        return Response({"detail": "Seul le responsable de cet agent fixe ses dates."}, status=403)
    periode = _periode(request.data)
    if isinstance(periode, Response):
        return periode
    refus = _controler_droit(agent, periode, f"Les congés de {_nom(agent)}")
    if refus:
        return refus
    plan = PlanConge.objects.create(
        campagne=campagne, agent=agent, debut=periode[0], fin=periode[1], debut2=periode[2], fin2=periode[3],
        origine=PlanConge.Origine.CHEF, palier=palier, chez=chez, echeance=echeance,
    )
    _tracer(plan, request.user, "fixe")
    _notifier(
        agent, "Vos congés ont été fixés",
        f"{_nom(request.user)} a fixé vos congés {_texte_periodes(*periode)}, vous n'aviez pas choisi vos dates.",
        urgente=True,
    )
    return Response(_tableau(request.user))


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


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def transmettre(request, pk: int):
    plan = get_object_or_404(PlanConge.objects.select_related("agent", "chez", "campagne"), pk=pk)
    _avancer(plan.campagne)
    plan.refresh_from_db()
    refus = _fenetre(request.user, plan)
    if refus:
        return Response({"detail": refus}, status=403 if refus == "Ce plan n'est pas à votre niveau." else 409)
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
    if plan.palier in {PlanConge.Palier.RH, PlanConge.Palier.DRH}:
        plan.save(update_fields=["debut", "fin", "debut2", "fin2"])
        return Response(_tableau(request.user))
    palier, chez = _prochain(request.user)
    plan.palier = palier
    plan.chez = chez
    if palier == PlanConge.Palier.HIERARCHIE:
        plan.echeance = _dans_le_delai(plan.campagne, timezone.localdate() + timedelta(days=_duree_hierarchie(plan.campagne)))
    else:
        plan.echeance = plan.campagne.limite_rh
    plan.save(update_fields=["debut", "fin", "debut2", "fin2", "palier", "chez", "echeance"])
    _tracer(plan, request.user, "transmis", motif)
    if chez:
        _notifier(chez, "Plan de congés à revoir", f"Les dates de {_nom(plan.agent)} vous sont transmises.")
    return Response(_tableau(request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def soumettre(request):
    if not _est_rh(request.user):
        return Response({"detail": "L'équipe RH soumet l'ensemble au DRH."}, status=403)
    campagne = _campagne()
    if campagne is None:
        return Response({"detail": "Aucune planification n'est ouverte."}, status=404)
    _avancer(campagne)
    campagne.refresh_from_db()
    if campagne.statut not in {CampagnePlanConge.Statut.OUVERTE, CampagnePlanConge.Statut.REMONTEE}:
        return Response({"detail": "L'ensemble a déjà été soumis."}, status=409)
    if timezone.localdate() > campagne.limite_rh:
        return Response({"detail": f"La date limite de l'équipe RH était le {campagne.limite_rh:%d/%m/%Y}."}, status=409)
    if _participants().exclude(plans_conges__campagne=campagne, plans_conges__palier=PlanConge.Palier.RH).exists():
        return Response({"detail": "Tous les plans ne sont pas encore parvenus à l'équipe RH."}, status=409)
    with transaction.atomic():
        campagne.plans.update(palier=PlanConge.Palier.DRH, chez=None, echeance=campagne.limite_drh)
        campagne.statut = CampagnePlanConge.Statut.SOUMIS
        campagne.save(update_fields=["statut"])
    for drh in User.objects.filter(profil__role="DRH"):
        _notifier(drh, "Planification des congés à viser", f"L'équipe RH vous soumet l'ensemble des congés {campagne.exercice}.", urgente=True)
    return Response(_tableau(request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def renvoyer(request, pk: int):
    if not _est_drh(request.user):
        return Response({"detail": "Seul le DRH renvoie un plan pour modification."}, status=403)
    plan = get_object_or_404(PlanConge.objects.select_related("campagne", "agent"), pk=pk, palier=PlanConge.Palier.DRH)
    refus = _fenetre(request.user, plan)
    if refus:
        return Response({"detail": refus}, status=409)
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
    plan.echeance = plan.campagne.limite_drh
    plan.save(update_fields=["debut", "fin", "debut2", "fin2", "palier", "chez", "echeance"])
    _tracer(plan, request.user, "demande", motif)
    _notifier(plan.agent, "Le DRH demande une modification", f"{_nom(request.user)} demande une modification. Motif : {motif}", urgente=True)
    for rh in _participants():
        if _est_rh(rh):
            _notifier(rh, "Plan renvoyé par le DRH", f"{_nom(plan.agent)} : {motif}")
    return Response(_tableau(request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def publier(request):
    if not _est_drh(request.user):
        return Response({"detail": "Seul le DRH publie l'arrêté des congés."}, status=403)
    campagne = get_object_or_404(CampagnePlanConge, statut=CampagnePlanConge.Statut.SOUMIS)
    with transaction.atomic():
        for plan in campagne.plans.select_related("agent"):
            plan.palier = PlanConge.Palier.PUBLIE
            plan.chez = None
            plan.save(update_fields=["palier", "chez"])
            _tracer(plan, request.user, "publie")
            _notifier(
                plan.agent, "Congés arrêtés",
                f"Vos congés {campagne.exercice} sont arrêtés {_texte_periodes(plan.debut, plan.fin, plan.debut2, plan.fin2)}.",
                urgente=True,
            )
        campagne.statut = CampagnePlanConge.Statut.PUBLIEE
        campagne.save(update_fields=["statut"])
    return Response(_tableau(request.user))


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
    if reprise.palier == RepriseConge.Palier.DRH and sens == "accepter":
        plan = reprise.plan
        _appliquer_periodes(plan, (reprise.debut, reprise.fin, reprise.debut2, reprise.fin2))
        plan.save(update_fields=["debut", "fin", "debut2", "fin2"])
        reprise.palier = RepriseConge.Palier.ACCEPTEE
        reprise.chez = None
        reprise.save(update_fields=["palier", "chez"])
        _tracer(plan, request.user, "reprise", reprise.motif)
        _notifier(plan.agent, "Modification de congés acceptée", f"{_nom(request.user)} a accepté {_texte_periodes(plan.debut, plan.fin, plan.debut2, plan.fin2)}. Motif initial : {reprise.motif}")
        return Response(_tableau(request.user))
    if reprise.palier == RepriseConge.Palier.DRH and sens == "refuser":
        if not motif:
            return Response({"detail": "Indiquez le motif du refus."}, status=400)
        reprise.palier = RepriseConge.Palier.REFUSEE
        reprise.chez = None
        reprise.save(update_fields=["palier", "chez"])
        _notifier(reprise.plan.agent, "Modification de congés refusée", f"{_nom(request.user)} a refusé. Motif : {motif}")
        return Response(_tableau(request.user))
    if reprise.palier == RepriseConge.Palier.RH:
        reprise.palier = RepriseConge.Palier.DRH
        reprise.chez = None
    else:
        palier, chez = _prochain(request.user)
        reprise.palier = RepriseConge.Palier.RH if palier == PlanConge.Palier.RH else RepriseConge.Palier.HIERARCHIE
        reprise.chez = chez
    reprise.save(update_fields=["palier", "chez"])
    if reprise.chez_id:
        _notifier(reprise.chez, "Demande de modification à transmettre", f"{_nom(reprise.plan.agent)} : {reprise.motif}")
    return Response(_tableau(request.user))


# --- Gestion des campagnes (équipe RH et DRH) : créer, consulter, modifier, clôturer, supprimer --------------------------


def _ligne_campagne(campagne: CampagnePlanConge) -> dict:
    cloturee = campagne.statut == CampagnePlanConge.Statut.PUBLIEE or campagne.cloturee_le is not None
    return {
        "id": campagne.id,
        "exercice": campagne.exercice,
        "statut": campagne.statut,
        "statut_libelle": "Clôturée" if campagne.cloturee_le is not None and campagne.statut != CampagnePlanConge.Statut.PUBLIEE else campagne.get_statut_display(),
        "phase": _phase(campagne),
        "cloturee": cloturee,
        "delai": campagne.delai.isoformat(),
        "limite_agents": campagne.limite_agents.isoformat(),
        "limite_hierarchie": campagne.limite_hierarchie.isoformat(),
        "limite_rh": campagne.limite_rh.isoformat(),
        "limite_drh": campagne.limite_drh.isoformat(),
        "communique": campagne.communique,
        "plans": campagne.plans.count(),
        "participants": _participants().count(),
        "creee_le": campagne.creee_le.isoformat(),
        "cloturee_le": campagne.cloturee_le.isoformat() if campagne.cloturee_le else "",
    }


def _liste_campagnes(user) -> dict:
    return {
        "role": "drh" if _est_drh(user) else "rh",
        "peut_ouvrir": not CampagnePlanConge.objects.exclude(statut=CampagnePlanConge.Statut.PUBLIEE).filter(cloturee_le__isnull=True).exists(),
        "campagnes": [_ligne_campagne(item) for item in CampagnePlanConge.objects.all()],
    }


def _gestionnaire_campagnes(user) -> Response | None:
    if not (_est_rh(user) or _est_drh(user)):
        return Response({"detail": "Seule l'équipe RH gère les campagnes de congés."}, status=403)
    return None


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def campagnes(request):
    """Liste de toutes les campagnes (GET) ; ouverture d'une nouvelle (POST)."""
    refus = _gestionnaire_campagnes(request.user)
    if refus:
        return refus
    if request.method == "POST":
        resultat = _ouvrir(request)
        if isinstance(resultat, Response):
            return resultat
        return Response(_liste_campagnes(request.user), status=201)
    return Response(_liste_campagnes(request.user))


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def campagne_detail(request, pk: int):
    """Modifie les échéances et le communiqué d'une campagne (PATCH), ou la supprime avec ses plans (DELETE)."""
    refus = _gestionnaire_campagnes(request.user)
    if refus:
        return refus
    campagne = get_object_or_404(CampagnePlanConge, pk=pk)
    if request.method == "DELETE":
        if campagne.statut == CampagnePlanConge.Statut.PUBLIEE and not _est_drh(request.user):
            return Response({"detail": "L'arrêté de cette campagne est publié : seul le DRH peut la supprimer."}, status=403)
        with transaction.atomic():
            campagne.delete()
        return Response(_liste_campagnes(request.user))
    if campagne.statut == CampagnePlanConge.Statut.PUBLIEE or campagne.cloturee_le is not None:
        return Response({"detail": "Une campagne clôturée ne se modifie plus."}, status=409)
    donnees = {
        "delai": request.data.get("delai", campagne.delai), "limite_agents": request.data.get("limite_agents", campagne.limite_agents),
        "limite_hierarchie": request.data.get("limite_hierarchie", campagne.limite_hierarchie),
        "limite_rh": request.data.get("limite_rh", campagne.limite_rh), "limite_drh": request.data.get("limite_drh", campagne.limite_drh),
    }
    bornes = _bornes(donnees)
    if isinstance(bornes, Response):
        return bornes
    communique = str(request.data.get("communique", campagne.communique) or "").strip()
    if not communique:
        return Response({"detail": "Indiquez le texte du communiqué."}, status=400)
    try:
        exercice = int(request.data.get("exercice", campagne.exercice))
    except (TypeError, ValueError):
        return Response({"detail": "L'exercice est invalide."}, status=400)
    if CampagnePlanConge.objects.exclude(pk=campagne.pk).filter(exercice=exercice).exists():
        return Response({"detail": f"L'exercice {exercice} a déjà une planification."}, status=409)
    campagne.exercice, campagne.delai, campagne.limite_agents, campagne.limite_hierarchie, campagne.limite_rh, campagne.limite_drh = (exercice, *bornes)
    campagne.communique = communique
    campagne.save()
    return Response(_liste_campagnes(request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cloturer_campagne(request, pk: int):
    """Clôture la campagne : elle n'est plus proposée aux agents, et plus aucune date ne s'y ajoute."""
    refus = _gestionnaire_campagnes(request.user)
    if refus:
        return refus
    campagne = get_object_or_404(CampagnePlanConge, pk=pk)
    if campagne.cloturee_le is not None or campagne.statut == CampagnePlanConge.Statut.PUBLIEE:
        return Response({"detail": "Cette campagne est déjà clôturée."}, status=409)
    campagne.cloturee_le = timezone.now()
    campagne.save(update_fields=["cloturee_le"])
    return Response(_liste_campagnes(request.user))
