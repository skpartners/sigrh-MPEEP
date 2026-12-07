"""Communications personnalisées : le document est confié à des responsables choisis, qui le font suivre dans leur structure.

L'émetteur (gestionnaire principal) coche les responsables par qui le document doit passer. Ils reçoivent une notification,
le document en pièce jointe et son message, et le relaient à leur tour : à tout le personnel de leur structure, ou à des
responsables de leur structure, qui relaient encore. Les agents d'une structure ne reçoivent rien avant le relais de leur
responsable : la hiérarchie n'est jamais sautée.
"""

from django.contrib.auth.models import User
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Agent, EntiteTutelle, LecturePublication, Notification, Publication, RelaiPublication
from .rattachement import matricules_des_structures, structures_sous
from .roles import ROLES_SIMPLES

MESSAGE_MAX = 2000


def _liste(donnees, cle: str) -> list[str]:
    """Une liste de valeurs, qu'elle vienne d'un formulaire (champ répété) ou d'un corps JSON."""
    if hasattr(donnees, "getlist"):
        valeurs = donnees.getlist(cle)
    else:
        valeurs = donnees.get(cle) or []
    return [str(valeur).strip() for valeur in valeurs if str(valeur).strip()]


def _nom(user: User, agents: dict[str, Agent]) -> str:
    agent = agents.get(user.username)
    return agent.nom_complet if agent else (user.get_full_name() or user.username)


def _agents(comptes) -> dict[str, Agent]:
    return {agent.matricule: agent for agent in Agent.objects.filter(matricule__in=[compte.username for compte in comptes])}


def structures_du_responsable(user: User) -> set[int]:
    """La structure du compte, celle qu'il assure par intérim, et tout ce qu'elles contiennent."""
    profil = getattr(user, "profil", None)
    if profil is None:
        return set()
    racines = [structure for structure in (profil.structure, profil.interim) if structure is not None]
    return structures_sous(racines) if racines else set()


def responsables_dans(structures: set[int] | None, sauf: list[User] | None = None) -> list[User]:
    """Les responsables (tout rôle autre qu'agent, secrétaire ou gestionnaire RH) d'un ensemble de structures ; None : tout le ministère."""
    comptes = User.objects.filter(is_active=True, profil__isnull=False).exclude(profil__role__in=ROLES_SIMPLES).select_related("profil", "profil__structure")
    if structures is None:
        comptes = comptes.filter(profil__structure__isnull=False)
    else:
        comptes = comptes.filter(Q(profil__structure_id__in=structures) | Q(profil__interim_id__in=structures))
    if sauf:
        comptes = comptes.exclude(pk__in=[compte.pk for compte in sauf])
    return list(comptes.order_by("profil__structure__ordre", "profil__structure__nom", "last_name", "username"))


def _fiche(user: User, agents: dict[str, Agent]) -> dict:
    profil = user.profil
    structure = profil.structure
    agent = agents.get(user.username)
    return {
        "matricule": user.username,
        "nom_complet": _nom(user, agents),
        "fonction": (agent.fonction if agent else "") or profil.fonction or profil.role,
        "structure": structure.nom if structure is not None else "",
        "structure_id": structure.id if structure is not None else None,
        "niveau": structure.niveau if structure is not None else "",
        "niveau_libelle": structure.get_niveau_display() if structure is not None else "",
        "role": profil.role,
    }


def fiches(comptes: list[User]) -> list[dict]:
    agents = _agents(comptes)
    return [_fiche(compte, agents) for compte in comptes]


def choix_valides(donnees, auteur: User) -> list[User]:
    """Les responsables cochés par l'émetteur ; les comptes qui n'en sont pas sont ignorés."""
    voulus = set(_liste(donnees, "responsables"))
    return [compte for compte in responsables_dans(None, [auteur]) if compte.username in voulus]


def libelle_choix(choisis: list[User]) -> str:
    noms = [compte.get_full_name() or compte.username for compte in choisis]
    if len(noms) <= 3:
        return f"Responsables : {', '.join(noms)}"[:200]
    return f"{len(noms)} responsables choisis, qui relaient"


def confier(publication: Publication, auteur: User, choisis: list[User], message: str) -> None:
    """Enregistre les responsables choisis. Personne n'est prévenu avant la diffusion (visa du DRH)."""
    for compte in choisis:
        RelaiPublication.objects.get_or_create(
            publication=publication, destinataire=compte, defaults={"expediteur": auteur, "message": message[:MESSAGE_MAX]},
        )


def atteints(publication: Publication) -> set[str]:
    """Matricules de ceux que la communication a atteints jusqu'ici : les responsables choisis, ceux à qui ils l'ont fait suivre,
    et le personnel des structures où elle a été diffusée."""
    comptes: set[str] = set()
    structures: set[int] = set()
    for relais in publication.relais.select_related("destinataire"):
        if relais.destinataire_id:
            comptes.add(relais.destinataire.username)
        elif relais.structure_id:
            structures.add(relais.structure_id)
    if structures:
        comptes |= matricules_des_structures(structures_sous(EntiteTutelle.objects.filter(pk__in=structures)))
    return comptes


def suivi(publication: Publication) -> dict:
    """Pour l'émetteur : qui a reçu le document, qui l'a ouvert, qui l'a fait suivre, et dans quelles structures il a été diffusé."""
    lignes = list(publication.relais.select_related("expediteur", "destinataire", "destinataire__profil", "destinataire__profil__structure", "structure"))
    comptes = [ligne.expediteur for ligne in lignes] + [ligne.destinataire for ligne in lignes if ligne.destinataire_id]
    agents = _agents(comptes)
    vus = set(LecturePublication.objects.filter(publication=publication).values_list("lecteur_id", flat=True))
    relayeurs = {ligne.expediteur_id for ligne in lignes}
    responsables, diffusions = [], []
    for ligne in lignes:
        if ligne.destinataire_id:
            fiche = _fiche(ligne.destinataire, agents)
            responsables.append(
                {
                    "nom": fiche["nom_complet"],
                    "fonction": fiche["fonction"],
                    "structure": fiche["structure"],
                    "par": _nom(ligne.expediteur, agents),
                    "vu": ligne.destinataire_id in vus,
                    "relaye": ligne.destinataire_id in relayeurs,
                }
            )
        elif ligne.structure_id:
            diffusions.append({"structure": ligne.structure.nom, "par": _nom(ligne.expediteur, agents)})
    return {"responsables": responsables, "diffusions": diffusions}


def _prevenir(publication: Publication, comptes, titre: str, message: str) -> int:
    from .evenements import lien_evenement

    maintenant = timezone.now()
    notifications = [
        Notification(
            destinataire=compte,
            categorie=Notification.Categorie.SYSTEME,
            titre=titre,
            message=message[:280],
            lien=lien_evenement(publication),
            urgente=publication.urgence == Publication.Urgence.URGENT,
            creee_le=maintenant,
        )
        for compte in comptes
    ]
    Notification.objects.bulk_create(notifications)
    return len(notifications)


def prevenir_responsables(publication: Publication) -> int:
    """À la diffusion : chaque responsable choisi apprend qu'une communication lui est confiée à relayer."""
    relais = list(publication.relais.select_related("destinataire", "expediteur").filter(destinataire__isnull=False))
    total = 0
    for ligne in relais:
        if not ligne.destinataire.is_active:
            continue
        texte = f"À relayer dans votre structure : {publication.intitule}"
        total += _prevenir(publication, [ligne.destinataire], "Une communication à relayer", texte)
    return total


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def responsables(request):
    """Les responsables que l'émetteur peut cocher comme destinataires d'une communication personnalisée."""
    from .communications import _interdit

    refus = _interdit(request.user, "saisie")
    if refus:
        return refus
    return Response({"responsables": fiches(responsables_dans(None, [request.user]))})


def _relais_recu(user: User, publication: Publication) -> RelaiPublication | None:
    if publication.perimetre != Publication.Perimetre.RESPONSABLES or publication.statut != Publication.Statut.DIFFUSE:
        return None
    return publication.relais.select_related("expediteur").filter(destinataire=user).first()


def informations(user: User, publication: Publication) -> dict | None:
    """Ce qu'un responsable à qui l'on a confié la communication voit avant de la relayer ; None s'il n'en est pas destinataire."""
    recu = _relais_recu(user, publication)
    if recu is None:
        return None
    profil = user.profil
    structure = profil.structure or profil.interim
    mes = list(publication.relais.filter(expediteur=user).select_related("destinataire", "structure"))
    deja = {ligne.destinataire_id for ligne in publication.relais.filter(destinataire__isnull=False)}
    candidats = responsables_dans(structures_du_responsable(user), [user])
    fiches_candidats = fiches(candidats)
    for fiche, compte in zip(fiches_candidats, candidats):
        fiche["deja"] = compte.pk in deja
    agents = _agents([recu.expediteur])
    return {
        "de": _nom(recu.expediteur, agents),
        "message": recu.message,
        "structure": None
        if structure is None
        else {
            "id": structure.id,
            "nom": structure.nom,
            "effectif": len(matricules_des_structures(structures_sous([structure]))),
        },
        "personnel_relaye": any(ligne.destinataire_id is None and ligne.structure_id for ligne in mes),
        "relayes": [ligne.destinataire.get_full_name() or ligne.destinataire.username for ligne in mes if ligne.destinataire_id],
        "candidats": fiches_candidats,
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def consulter(request, pk: int):
    publication = get_object_or_404(Publication, pk=pk)
    corps = informations(request.user, publication)
    if corps is None:
        return Response({"detail": "Cette communication ne vous a pas été confiée pour relais."}, status=403)
    return Response(corps)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def relayer(request, pk: int):
    """Le responsable fait suivre la communication : à tout le personnel de sa structure, ou à des responsables de sa structure."""
    publication = get_object_or_404(Publication, pk=pk)
    if _relais_recu(request.user, publication) is None:
        return Response({"detail": "Cette communication ne vous a pas été confiée pour relais."}, status=403)
    moi = request.user
    profil = moi.profil
    message = str(request.data.get("message") or "").strip()[:MESSAGE_MAX]
    nom = moi.get_full_name() or moi.username
    portee = str(request.data.get("portee") or "")

    if portee == "personnel":
        structure = profil.structure or profil.interim
        if structure is None:
            return Response({"detail": "Votre compte n'est rattaché à aucune structure : vous ne pouvez pas diffuser à son personnel."}, status=400)
        if publication.relais.filter(destinataire__isnull=True, structure=structure).exists():
            return Response({"detail": "Cette communication a déjà été diffusée au personnel de votre structure."}, status=409)
        RelaiPublication.objects.create(publication=publication, expediteur=moi, structure=structure, message=message)
        matricules = matricules_des_structures(structures_sous([structure]))
        comptes = User.objects.filter(is_active=True, profil__isnull=False, username__in=matricules).exclude(pk=moi.pk)
        prevenus = _prevenir(publication, comptes, "Nouvelle communication de la DRH", f"Relayée par {nom} : {publication.intitule}")
        return Response({"portee": "personnel", "prevenus": prevenus}, status=201)

    if portee == "responsables":
        voulus = set(_liste(request.data, "responsables"))
        permis = [compte for compte in responsables_dans(structures_du_responsable(moi), [moi]) if compte.username in voulus]
        deja = set(publication.relais.filter(destinataire__isnull=False).values_list("destinataire_id", flat=True))
        nouveaux = [compte for compte in permis if compte.pk not in deja]
        if not permis:
            return Response({"detail": "Choisissez au moins un responsable de votre structure."}, status=400)
        if not nouveaux:
            return Response({"detail": "Ces responsables ont déjà reçu cette communication."}, status=409)
        for compte in nouveaux:
            RelaiPublication.objects.create(publication=publication, expediteur=moi, destinataire=compte, message=message)
        prevenus = _prevenir(publication, nouveaux, "Une communication à relayer", f"{nom} vous demande de la relayer : {publication.intitule}")
        return Response({"portee": "responsables", "prevenus": prevenus}, status=201)

    return Response({"detail": "Indiquez si vous relayez à tout le personnel de votre structure ou à des responsables."}, status=400)
