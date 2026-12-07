"""Projets et études RH : leurs organes (comités, groupes de travail), leurs membres par matricule, et les communications du projet.

La gestion est ouverte aux comptes habilités sur le module « Projets et études RH » (niveau saisie ou plus). Les autres comptes ne voient
que les projets dont ils sont membres : leurs organes, et les communications qui leur sont adressées.
"""

from datetime import date
from pathlib import Path

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .communication import EXTENSIONS, TAILLE_MAX
from .habilitations_defaut import FONCTION_PROJETS, MODULE_PROJETS
from .models import Agent, CommunicationProjet, MembreProjet, Notification, OrganeProjet, ProjetRH
from .utilisateurs import RANG, acces_menu

NATURES = {item.value: item.label for item in ProjetRH.Nature}
STATUTS = {item.value: item.label for item in ProjetRH.Statut}


def _niveau(user) -> int:
    profil = getattr(user, "profil", None)
    if profil is None:
        return 0
    acces = acces_menu(profil)
    return RANG.get(acces["fonctions"].get(f"{MODULE_PROJETS}|{FONCTION_PROJETS}") or acces["modules"].get(MODULE_PROJETS, "refus"), 0)


def peut_gerer(user) -> bool:
    return _niveau(user) >= RANG["saisie"]


def _voit_tout(user) -> bool:
    return _niveau(user) >= RANG["lecture"]


def _projets_visibles(user):
    if _voit_tout(user):
        return ProjetRH.objects.all()
    return ProjetRH.objects.filter(organes__membres__matricule=user.username).distinct()


def _projet_accessible(user, pk: int) -> ProjetRH | None:
    return _projets_visibles(user).filter(pk=pk).first()


def _texte(valeur, maximum: int) -> str:
    return str(valeur or "").strip()[:maximum]


def _date(valeur):
    texte = str(valeur or "").strip()
    if not texte:
        return None
    try:
        return date.fromisoformat(texte)
    except ValueError:
        raise ValueError("Une date n'est pas valide : indiquez-la au format AAAA-MM-JJ.") from None


def _quand(moment) -> str:
    return timezone.localtime(moment).strftime("%d/%m/%Y à %H:%M") if moment else ""


def _agents(matricules) -> dict[str, Agent]:
    return {agent.matricule: agent for agent in Agent.objects.filter(matricule__in=set(matricules))}


def _membre(membre: MembreProjet, agents: dict[str, Agent], comptes: set[str]) -> dict:
    agent = agents.get(membre.matricule)
    return {
        "id": membre.id,
        "matricule": membre.matricule,
        "nom_complet": agent.nom_complet if agent else "Matricule inconnu",
        "fonction": (agent.fonction if agent else "") or "",
        "structure": (agent.service or agent.structure) if agent else "",
        "role": membre.fonction,
        "compte": membre.matricule in comptes,
    }


def _resume(projet: ProjetRH, user) -> dict:
    organes = list(projet.organes.prefetch_related("membres"))
    matricules = {membre.matricule for organe in organes for membre in organe.membres.all()}
    derniere = projet.communications.first()
    return {
        "id": projet.id,
        "intitule": projet.intitule,
        "nature": projet.nature,
        "nature_libelle": NATURES[projet.nature],
        "statut": projet.statut,
        "statut_libelle": STATUTS[projet.statut],
        "echeance": projet.echeance.isoformat() if projet.echeance else None,
        "organes": len(organes),
        "membres": len(matricules),
        "derniere_communication": _quand(derniere.cree_le) if derniere else "",
        "membre": user.username in matricules,
    }


def _detail(projet: ProjetRH, user) -> dict:
    gerer = peut_gerer(user)
    voit_tout = _voit_tout(user)
    organes = list(projet.organes.prefetch_related("membres"))
    if not voit_tout:
        # Un simple membre ne voit que les organes où il siège.
        organes = [organe for organe in organes if any(membre.matricule == user.username for membre in organe.membres.all())]
    matricules = {membre.matricule for organe in organes for membre in organe.membres.all()}
    agents = _agents(matricules)
    comptes = set(User.objects.filter(username__in=matricules, is_active=True).values_list("username", flat=True))
    mes_organes = {organe.id for organe in organes}
    communications = []
    for communication in projet.communications.select_related("auteur").prefetch_related("organes"):
        visees = list(communication.organes.all())
        if not voit_tout and visees and not ({organe.id for organe in visees} & mes_organes):
            continue
        communications.append(
            {
                "id": communication.id,
                "objet": communication.objet,
                "message": communication.message,
                "auteur": (communication.auteur.get_full_name() or communication.auteur.username) if communication.auteur else "",
                "cree_le": _quand(communication.cree_le),
                "destinataires": ", ".join(organe.nom for organe in visees) if visees else "Tous les membres du projet",
                "organes": [organe.id for organe in visees],
                "piece_nom": Path(communication.piece.name).name if communication.piece else "",
            }
        )
    return {
        **_resume(projet, user),
        "description": projet.description,
        "debut": projet.debut.isoformat() if projet.debut else None,
        "cree_par": (projet.cree_par.get_full_name() or projet.cree_par.username) if projet.cree_par else "",
        "peut_gerer": gerer,
        "organes_detail": [
            {
                "id": organe.id,
                "nom": organe.nom,
                "description": organe.description,
                "membres": [_membre(membre, agents, comptes) for membre in organe.membres.all()],
            }
            for organe in organes
        ],
        "communications": communications,
    }


def _refus_gestion(user):
    if not peut_gerer(user):
        return Response({"detail": "Votre habilitation ne permet pas de gérer les projets et études RH."}, status=403)
    return None


def _prevenir(projet: ProjetRH, matricules, titre: str, message: str, exclure=None) -> int:
    comptes = User.objects.filter(is_active=True, profil__isnull=False, username__in=set(matricules))
    if exclure is not None:
        comptes = comptes.exclude(pk=exclure.pk)
    maintenant = timezone.now()
    notifications = [
        Notification(
            destinataire=compte,
            categorie=Notification.Categorie.SYSTEME,
            titre=titre,
            message=message[:280],
            lien=f"/app/projets-etudes-rh?projet={projet.id}",
            creee_le=maintenant,
        )
        for compte in comptes
    ]
    Notification.objects.bulk_create(notifications)
    return len(notifications)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def projets(request):
    if request.method == "GET":
        lignes = [_resume(projet, request.user) for projet in _projets_visibles(request.user)]
        return Response(
            {
                "peut_gerer": peut_gerer(request.user),
                "natures": [{"code": code, "libelle": libelle} for code, libelle in NATURES.items()],
                "statuts": [{"code": code, "libelle": libelle} for code, libelle in STATUTS.items()],
                "projets": lignes,
            }
        )
    refus = _refus_gestion(request.user)
    if refus:
        return refus
    intitule = _texte(request.data.get("intitule"), 200)
    nature = str(request.data.get("nature") or ProjetRH.Nature.PROJET)
    if not intitule:
        return Response({"detail": "Indiquez l'intitulé du projet."}, status=400)
    if nature not in NATURES:
        return Response({"detail": "Choisissez s'il s'agit d'un projet ou d'une étude."}, status=400)
    try:
        debut, echeance = _date(request.data.get("debut")), _date(request.data.get("echeance"))
    except ValueError as erreur:
        return Response({"detail": str(erreur)}, status=400)
    projet = ProjetRH.objects.create(
        intitule=intitule, nature=nature, description=_texte(request.data.get("description"), 4000), debut=debut, echeance=echeance, cree_par=request.user,
    )
    return Response(_detail(projet, request.user), status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def agents(request):
    """Recherche d'un agent par matricule, nom ou prénoms, pour l'associer à un organe."""
    refus = _refus_gestion(request.user)
    if refus:
        return refus
    terme = str(request.query_params.get("q") or "").strip()
    if len(terme) < 2:
        return Response([])
    trouves = Agent.objects.filter(Q(matricule__icontains=terme) | Q(nom__icontains=terme) | Q(prenoms__icontains=terme)).order_by("nom", "prenoms")[:15]
    comptes = set(User.objects.filter(username__in=[agent.matricule for agent in trouves], is_active=True).values_list("username", flat=True))
    return Response(
        [
            {
                "matricule": agent.matricule,
                "nom_complet": agent.nom_complet,
                "fonction": agent.fonction or "",
                "structure": agent.service or agent.structure,
                "compte": agent.matricule in comptes,
            }
            for agent in trouves
        ]
    )


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def projet(request, pk: int):
    existant = _projet_accessible(request.user, pk)
    if existant is None:
        return Response({"detail": "Projet introuvable."}, status=404)
    if request.method == "GET":
        return Response(_detail(existant, request.user))
    refus = _refus_gestion(request.user)
    if refus:
        return refus
    donnees = request.data
    try:
        if "intitule" in donnees:
            intitule = _texte(donnees.get("intitule"), 200)
            if not intitule:
                return Response({"detail": "L'intitulé ne peut pas être vide."}, status=400)
            existant.intitule = intitule
        if "description" in donnees:
            existant.description = _texte(donnees.get("description"), 4000)
        if "nature" in donnees:
            if donnees["nature"] not in NATURES:
                return Response({"detail": "Choisissez s'il s'agit d'un projet ou d'une étude."}, status=400)
            existant.nature = donnees["nature"]
        if "statut" in donnees:
            if donnees["statut"] not in STATUTS:
                return Response({"detail": "Statut inconnu."}, status=400)
            existant.statut = donnees["statut"]
        if "debut" in donnees:
            existant.debut = _date(donnees.get("debut"))
        if "echeance" in donnees:
            existant.echeance = _date(donnees.get("echeance"))
    except ValueError as erreur:
        return Response({"detail": str(erreur)}, status=400)
    existant.save()
    return Response(_detail(existant, request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def organes(request, pk: int):
    refus = _refus_gestion(request.user)
    if refus:
        return refus
    existant = get_object_or_404(ProjetRH, pk=pk)
    nom = _texte(request.data.get("nom"), 120)
    if not nom:
        return Response({"detail": "Indiquez le nom de l'organe (comité technique, groupe de travail, secrétariat…)."}, status=400)
    if existant.organes.filter(nom__iexact=nom).exists():
        return Response({"detail": "Ce projet a déjà un organe de ce nom."}, status=409)
    ordre = existant.organes.count()
    OrganeProjet.objects.create(projet=existant, nom=nom, description=_texte(request.data.get("description"), 240), ordre=ordre)
    return Response(_detail(existant, request.user), status=201)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def organe(request, pk: int):
    refus = _refus_gestion(request.user)
    if refus:
        return refus
    existant = get_object_or_404(OrganeProjet, pk=pk)
    parent = existant.projet
    if request.method == "DELETE":
        existant.delete()
        return Response(_detail(parent, request.user))
    nom = _texte(request.data.get("nom"), 120) or existant.nom
    if parent.organes.filter(nom__iexact=nom).exclude(pk=existant.pk).exists():
        return Response({"detail": "Ce projet a déjà un organe de ce nom."}, status=409)
    existant.nom = nom
    if "description" in request.data:
        existant.description = _texte(request.data.get("description"), 240)
    existant.save()
    return Response(_detail(parent, request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def membres(request, pk: int):
    """Associe des agents à un organe par leur matricule ; les matricules inconnus sont signalés, pas ajoutés."""
    refus = _refus_gestion(request.user)
    if refus:
        return refus
    cible = get_object_or_404(OrganeProjet.objects.select_related("projet"), pk=pk)
    brut = request.data.get("matricules") or []
    if isinstance(brut, str):
        brut = brut.replace(";", ",").replace("\n", ",").split(",")
    matricules = [_texte(valeur, 40) for valeur in brut]
    matricules = list(dict.fromkeys(valeur for valeur in matricules if valeur))
    if not matricules:
        return Response({"detail": "Indiquez au moins un matricule."}, status=400)
    connus = _agents(matricules)
    inconnus = [valeur for valeur in matricules if valeur not in connus]
    role = _texte(request.data.get("fonction"), 120)
    deja = set(cible.membres.values_list("matricule", flat=True))
    nouveaux = [valeur for valeur in matricules if valeur in connus and valeur not in deja]
    with transaction.atomic():
        for valeur in nouveaux:
            MembreProjet.objects.create(organe=cible, matricule=valeur, fonction=role)
    prevenus = _prevenir(
        cible.projet, nouveaux, f"Projet « {cible.projet.intitule} »", f"Vous êtes associé à l'organe « {cible.nom} ».", exclure=request.user,
    )
    corps = _detail(cible.projet, request.user)
    corps["ajoutes"] = len(nouveaux)
    corps["inconnus"] = inconnus
    corps["deja"] = [valeur for valeur in matricules if valeur in deja]
    corps["prevenus"] = prevenus
    return Response(corps, status=201 if nouveaux else 200)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def membre(request, pk: int):
    refus = _refus_gestion(request.user)
    if refus:
        return refus
    existant = get_object_or_404(MembreProjet.objects.select_related("organe__projet"), pk=pk)
    parent = existant.organe.projet
    if request.method == "DELETE":
        existant.delete()
    else:
        existant.fonction = _texte(request.data.get("fonction"), 120)
        existant.save(update_fields=["fonction"])
    return Response(_detail(parent, request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def communiquer(request, pk: int):
    """Un message aux membres du projet : à tous, ou à certains organes. Les membres qui ont un compte reçoivent une notification."""
    refus = _refus_gestion(request.user)
    if refus:
        return refus
    existant = get_object_or_404(ProjetRH, pk=pk)
    objet = _texte(request.data.get("objet"), 200)
    message = _texte(request.data.get("message"), 5000)
    if not objet or not message:
        return Response({"detail": "Indiquez l'objet et le message."}, status=400)
    voulus = set()
    liste = request.data.getlist("organes") if hasattr(request.data, "getlist") else (request.data.get("organes") or [])
    for valeur in liste:
        if str(valeur).isdigit():
            voulus.add(int(valeur))
    visees = list(existant.organes.filter(pk__in=voulus)) if voulus else []
    if voulus and len(visees) != len(voulus):
        return Response({"detail": "Un des organes choisis n'appartient pas à ce projet."}, status=400)
    fichier = request.FILES.get("fichier")
    if fichier is not None:
        if Path(fichier.name).suffix.lower() not in EXTENSIONS:
            return Response({"detail": "Joignez un PDF, un document bureautique ou une image."}, status=400)
        if fichier.size > TAILLE_MAX:
            return Response({"detail": "La pièce jointe dépasse 10 Mo."}, status=400)
    organes_cibles = visees or list(existant.organes.all())
    matricules = set(MembreProjet.objects.filter(organe__in=organes_cibles).values_list("matricule", flat=True))
    if not matricules:
        return Response({"detail": "Aucun membre n'est encore associé à ce projet : ajoutez des membres avant de communiquer."}, status=400)
    communication = CommunicationProjet.objects.create(projet=existant, auteur=request.user, objet=objet, message=message, piece=fichier or "")
    communication.organes.set(visees)
    prevenus = _prevenir(existant, matricules, f"Projet « {existant.intitule} »", objet, exclure=request.user)
    corps = _detail(existant, request.user)
    corps["prevenus"] = prevenus
    corps["sans_compte"] = len(matricules) - User.objects.filter(username__in=matricules, is_active=True).count()
    return Response(corps, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def piece(request, pk: int):
    communication = get_object_or_404(CommunicationProjet.objects.prefetch_related("organes"), pk=pk)
    projet_visible = _projet_accessible(request.user, communication.projet_id)
    if projet_visible is None:
        return Response({"detail": "Cette pièce ne vous est pas destinée."}, status=403)
    if not _voit_tout(request.user):
        visees = {organe.id for organe in communication.organes.all()}
        mes = set(
            OrganeProjet.objects.filter(projet_id=communication.projet_id, membres__matricule=request.user.username).values_list("id", flat=True)
        )
        if visees and not (visees & mes):
            return Response({"detail": "Cette pièce ne vous est pas destinée."}, status=403)
    if not communication.piece:
        return Response({"detail": "Cette communication n'a pas de pièce jointe."}, status=404)
    return FileResponse(communication.piece.open("rb"), as_attachment=True, filename=Path(communication.piece.name).name)
