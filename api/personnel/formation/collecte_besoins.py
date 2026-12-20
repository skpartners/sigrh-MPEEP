"""Collecte des besoins de formation et fiches de besoin."""


from django.contrib.auth.models import User
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..models import (
    Agent,
    BesoinFormation,
    CollecteBesoinFormation,
    CollecteReponseFormation,
    Notification,
    EntiteTutelle,
    TypeFormation,
)
from .socle import EXERCICE, Invalide, _date, _entier, _erreur, _identifiant, _texte


TITRE_COLLECTE = "Exprimez vos besoins de formation"


def _besoin_row(b: BesoinFormation) -> dict:
    return {
        "id": b.id,
        "intitule": b.intitule,
        "effectif": b.effectif,
        "priorite": b.priorite,
        "priorite_libelle": b.get_priorite_display(),
        "statut": b.statut,
        "statut_libelle": b.get_statut_display(),
        "exprime_le": b.exprime_le.isoformat(),
        "structure": {"id": b.structure_id, "nom": b.structure.nom},
        "agent": {"matricule": b.agent.matricule, "nom_complet": b.agent.nom_complet} if b.agent_id else None,
        "type": b.type_formation.code,
        "type_libelle": b.type_formation.libelle,
        "session": {"code": b.session.code, "libelle": b.session.libelle} if b.session else None,
    }


def cloturer_echues() -> None:
    """La clôture est automatique : une campagne dont la date limite est passée est close, et ses rappels sont soldés."""
    echues = CollecteBesoinFormation.objects.filter(cloturee_le=None, date_limite__lt=timezone.localdate())
    if echues.update(cloturee_le=timezone.now()):
        Notification.objects.filter(titre=TITRE_COLLECTE, lue=False).update(lue=True)


def _collecte_ouverte() -> CollecteBesoinFormation | None:
    cloturer_echues()
    return CollecteBesoinFormation.objects.filter(annee=EXERCICE, cloturee_le=None).order_by("-lancee_le").first()


def _peut_piloter_collecte(user) -> bool:
    """Seuls le responsable de la formation et le DRH lancent ou clôturent une campagne : droit de validation sur « Besoins de formation »."""
    from ..utilisateurs import RANG, acces_menu

    profil = getattr(user, "profil", None)
    if profil is None:
        return False
    acces = acces_menu(profil)
    droit = acces["fonctions"].get("Formations|Besoins de formation") or acces["modules"].get("Formations", "refus")
    return RANG.get(droit, 0) >= RANG["validation"]


REFUS_COLLECTE = "Seuls le responsable de la formation et le DRH peuvent lancer ou clôturer une campagne."


def _collecte_row() -> dict | None:
    collecte = CollecteBesoinFormation.objects.filter(annee=EXERCICE).order_by("-lancee_le").first()
    if collecte is None:
        return None
    reponses = list(collecte.reponses.select_related("agent"))
    comptes = _comptes_agents().count()
    return {
        "id": collecte.id,
        "annee": collecte.annee,
        "ouverte": collecte.ouverte,
        "date_limite": collecte.date_limite.isoformat(),
        "communique": collecte.communique,
        "lancee_le": collecte.lancee_le.isoformat(),
        "cloturee_le": collecte.cloturee_le.isoformat() if collecte.cloturee_le else None,
        "destinataires": comptes,
        "repondu": len(reponses),
        "ras": sum(1 for r in reponses if r.ras),
        "en_attente": max(0, comptes - len(reponses)),
        "reponses": [
            {
                "matricule": r.agent.matricule,
                "nom_complet": r.agent.nom_complet,
                "ras": r.ras,
                "repondu_le": r.repondu_le.isoformat(),
            }
            for r in reponses
        ],
    }


def _comptes_agents():
    matricules = Agent.objects.values_list("matricule", flat=True)
    return User.objects.filter(username__in=matricules)


def _notifier_agents(titre: str, message: str, urgente: bool = False, lien: str = "") -> int:
    maintenant = timezone.now()
    envois = []
    for compte in _comptes_agents():
        envois.append(
            Notification(
                destinataire=compte,
                categorie=Notification.Categorie.DOSSIER,
                titre=titre,
                message=message[:280],
                lien=lien or f"/app/agents/{compte.username}?onglet=formation",
                urgente=urgente,
                creee_le=maintenant,
            )
        )
    Notification.objects.bulk_create(envois)
    return len(envois)


def _marquer_collecte_lue(user) -> None:
    Notification.objects.filter(destinataire=user, titre=TITRE_COLLECTE, lue=False).update(lue=True)


def _structure_de_l_agent(agent: Agent):
    from ..rattachement import structure_de, structures_par_nom

    return structure_de(agent, structures_par_nom()) or EntiteTutelle.objects.exclude(niveau="ministere").order_by("ordre", "nom").first()


def _type_par_defaut():
    return TypeFormation.objects.order_by("ordre", "libelle").first()


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def lancer_collecte(request):
    if not _peut_piloter_collecte(request.user):
        return _erreur(REFUS_COLLECTE, 403)
    if _collecte_ouverte() is not None:
        return _erreur("Une collecte est déjà ouverte pour cet exercice.", 409)
    try:
        date_limite = _date(request.data, "date_limite", "date limite", obligatoire=True)
        communique = _texte(request.data, "communique", "message aux agents", 280)
    except Invalide as exc:
        return _erreur(exc.message)
    if date_limite < timezone.localdate():
        return _erreur("La date limite ne peut pas être passée : la campagne se clôt automatiquement à cette date.")
    with transaction.atomic():
        CollecteBesoinFormation.objects.create(
            annee=EXERCICE,
            date_limite=date_limite,
            communique=communique,
            lancee_le=timezone.now(),
            lancee_par=request.user,
        )
        _notifier_agents(
            TITRE_COLLECTE,
            communique or "Le ministère recueille vos besoins de formation. Renseignez-les ou indiquez RAS.",
            urgente=True,
        )
    return Response(_collecte_row(), status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cloturer_collecte(request):
    if not _peut_piloter_collecte(request.user):
        return _erreur(REFUS_COLLECTE, 403)
    collecte = _collecte_ouverte()
    if collecte is None:
        return _erreur("Aucune collecte n'est ouverte.", 409)
    collecte.cloturee_le = timezone.now()
    collecte.save(update_fields=["cloturee_le"])
    Notification.objects.filter(titre=TITRE_COLLECTE, lue=False).update(lue=True)
    return Response(_collecte_row())


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def repondre_collecte(request):
    collecte = _collecte_ouverte()
    if collecte is None:
        return _erreur("Aucune collecte n'est ouverte.", 409)
    agent = Agent.objects.filter(matricule=request.user.username).first()
    if agent is None:
        return _erreur("Seul un agent peut répondre à la collecte.", 403)
    if CollecteReponseFormation.objects.filter(collecte=collecte, agent=agent).exists():
        return _erreur("Vous avez déjà répondu à cette collecte.", 409)
    ras = bool(request.data.get("ras"))
    lignes = request.data.get("besoins") or []
    if not ras and not isinstance(lignes, list):
        return _erreur("Indiquez vos besoins, ou répondez RAS.")
    if not ras and not lignes:
        return _erreur("Saisissez au moins un besoin, ou indiquez RAS.")
    structure = _structure_de_l_agent(agent)
    type_formation = _type_par_defaut()
    if structure is None or type_formation is None:
        return _erreur("La collecte n'est pas encore prête : structure ou cycle manquant.")
    maintenant = timezone.now()
    with transaction.atomic():
        CollecteReponseFormation.objects.create(collecte=collecte, agent=agent, ras=ras, repondu_le=maintenant)
        if not ras:
            for ligne in lignes:
                try:
                    intitule = _texte(ligne if isinstance(ligne, dict) else {"intitule": ligne}, "intitule", "besoin", 200, obligatoire=True)
                    priorite = str((ligne or {}).get("priorite") if isinstance(ligne, dict) else "") or BesoinFormation.Priorite.MOYENNE
                    if priorite not in BesoinFormation.Priorite.values:
                        priorite = BesoinFormation.Priorite.MOYENNE
                except Invalide as exc:
                    return _erreur(exc.message)
                BesoinFormation.objects.create(
                    annee=EXERCICE,
                    structure=structure,
                    agent=agent,
                    collecte=collecte,
                    type_formation=type_formation,
                    intitule=intitule,
                    effectif=1,
                    priorite=priorite,
                    exprime_le=maintenant.date(),
                )
        _marquer_collecte_lue(request.user)
    return Response({"ok": True, "ras": ras})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def fusionner_besoins(request):
    identifiants = request.data.get("ids") or []
    if not isinstance(identifiants, list) or len(identifiants) < 2:
        return _erreur("Sélectionnez au moins deux besoins à fusionner.")
    try:
        intitule = _texte(request.data, "intitule", "intitulé formulé", 200, obligatoire=True)
    except Invalide as exc:
        return _erreur(exc.message)
    lignes = list(BesoinFormation.objects.filter(pk__in=identifiants).select_related("structure", "type_formation", "session", "agent"))
    if len(lignes) < 2:
        return _erreur("Ces besoins n'ont pas été trouvés.")
    if any(b.statut == BesoinFormation.Statut.COUVERT for b in lignes):
        return _erreur("Un besoin déjà couvert par un module ne se fusionne plus.", 409)
    premier, *autres = lignes
    with transaction.atomic():
        premier.intitule = intitule
        premier.effectif = sum(b.effectif for b in lignes)
        premier.statut = BesoinFormation.Statut.RETENU
        premier.save(update_fields=["intitule", "effectif", "statut"])
        BesoinFormation.objects.filter(pk__in=[b.pk for b in autres]).delete()
    premier.refresh_from_db()
    return Response(_besoin_row(premier))


def _lire_besoin(data) -> dict:
    structure = EntiteTutelle.objects.exclude(niveau="ministere").filter(pk=_identifiant(data.get("structure"))).first()
    if structure is None:
        raise Invalide("Choisissez la structure qui exprime le besoin.")
    type_formation = TypeFormation.objects.filter(code=str(data.get("type") or "")).first()
    if type_formation is None:
        raise Invalide("Choisissez le cycle de formation.")
    priorite = str(data.get("priorite") or "")
    statut = str(data.get("statut") or BesoinFormation.Statut.EXPRIME)
    if priorite not in BesoinFormation.Priorite.values:
        raise Invalide("Choisissez la priorité.")
    if statut not in BesoinFormation.Statut.values:
        raise Invalide("Le statut est inconnu.")
    return {
        "structure": structure,
        "type_formation": type_formation,
        "intitule": _texte(data, "intitule", "besoin", 200, obligatoire=True),
        "effectif": _entier(data, "effectif", "nombre d'agents", 1, 5000),
        "priorite": priorite,
        "statut": statut,
    }


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def creer_besoin(request):
    try:
        valeurs = _lire_besoin(request.data)
    except Invalide as exc:
        return _erreur(exc.message)
    item = BesoinFormation.objects.create(annee=EXERCICE, exprime_le=timezone.localdate(), **valeurs)
    return Response({"id": item.id}, status=201)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def besoin(request, pk: int):
    item = get_object_or_404(BesoinFormation, pk=pk)
    if request.method == "DELETE":
        item.delete()
        return Response(status=204)
    if request.data.get("intitule") and not request.data.get("structure"):
        try:
            item.intitule = _texte(request.data, "intitule", "intitulé formulé", 200, obligatoire=True)
        except Invalide as exc:
            return _erreur(exc.message)
        if item.statut == BesoinFormation.Statut.EXPRIME:
            item.statut = BesoinFormation.Statut.RETENU
        item.save(update_fields=["intitule", "statut"])
        return Response(_besoin_row(item))
    try:
        valeurs = _lire_besoin(request.data)
    except Invalide as exc:
        return _erreur(exc.message)
    if valeurs["statut"] != BesoinFormation.Statut.COUVERT:
        item.session = None
    for champ, valeur in valeurs.items():
        setattr(item, champ, valeur)
    item.save()
    return Response(_besoin_row(item))
