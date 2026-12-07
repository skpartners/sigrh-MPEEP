"""Mon équipe › Ma team : ajouter un collaborateur à son équipe, et confirmer les ajouts de ses collaborateurs.

La règle est celle du pouvoir hiérarchique. Le responsable (N) ajoute qui il veut à son équipe, mais l'ajout n'a d'effet qu'une fois
confirmé par son supérieur (N+1) ; si c'est N+1 qui ajoute, N+2 confirme, et ainsi de suite. Au sommet, personne à consulter :
l'ajout prend effet tout de suite. Un supérieur peut aussi ajouter d'autorité dans l'équipe d'un de ses collaborateurs : sans
confirmation, le collaborateur est seulement prévenu. Une fois confirmé, l'agent relève du responsable (son supérieur change).
"""

from django.contrib.auth.models import User
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Agent, Notification, Profil, RattachementEquipe
from .roles import ROLES_SIMPLES
from .utilisateurs import _descendants
from .visibilite import hors_administrateur

LIEN = "/app/mon-equipe/ma-team"
STATUTS = RattachementEquipe.Statut


def _profil(user: User):
    return getattr(user, "profil", None)


def _superieurs(user: User) -> list[User]:
    """La chaîne hiérarchique au-dessus du compte : N+1, N+2, et ainsi de suite."""
    chaine: list[User] = []
    vus = {user.pk}
    courant = user
    while True:
        profil = _profil(courant)
        parent = profil.superieur if profil is not None and profil.superieur_id else None
        if parent is None or parent.pk in vus:
            return chaine
        chaine.append(parent)
        vus.add(parent.pk)
        courant = parent


def _est_responsable(user: User) -> bool:
    """Qui peut avoir une équipe : un compte à responsabilité (ni agent simple, ni secrétaire, ni point focal RH), ou déjà encadrant."""
    profil = _profil(user)
    if profil is None or profil.administrateur:
        return False
    return profil.role not in ROLES_SIMPLES or Profil.objects.filter(superieur=user).exists()


def _fiche(user: User) -> dict:
    agent = Agent.objects.filter(matricule=user.username).first()
    profil = _profil(user)
    return {
        "matricule": user.username,
        "nom_complet": agent.nom_complet if agent else (user.get_full_name() or user.username),
        "fonction": (agent.fonction if agent else "") or (profil.fonction if profil is not None else ""),
        "structure": (agent.service or agent.structure) if agent else "",
    }


def _ligne(item: RattachementEquipe) -> dict:
    return {
        "id": item.pk,
        "membre": _fiche(item.membre),
        "responsable": _fiche(item.responsable),
        "propose_par": _fiche(item.propose_par),
        "valideur": _fiche(item.valideur) if item.valideur_id else None,
        "ancien_superieur": _fiche(item.ancien_superieur)["nom_complet"] if item.ancien_superieur_id else "",
        "statut": item.statut,
        "statut_libelle": item.get_statut_display(),
        "d_autorite": item.d_autorite,
        "motif": item.motif,
        "cree_le": item.cree_le.isoformat(),
        "decide_le": item.decide_le.isoformat() if item.decide_le else None,
    }


def _prevenir(destinataire: User | None, titre: str, message: str, categorie: str = Notification.Categorie.DOSSIER, urgente: bool = False) -> None:
    if destinataire is None:
        return
    Notification.objects.create(
        destinataire=destinataire, categorie=categorie, titre=titre[:160], message=message[:280], lien=LIEN,
        urgente=urgente, creee_le=timezone.now(),
    )


def _appliquer(item: RattachementEquipe) -> None:
    """L'agent relève désormais du responsable ; son ancien supérieur en est informé."""
    profil = Profil.objects.get(user=item.membre)
    item.ancien_superieur = profil.superieur
    Profil.objects.filter(pk=profil.pk).update(superieur=item.responsable)
    if item.ancien_superieur_id and item.ancien_superieur_id not in (item.responsable_id, item.propose_par_id):
        _prevenir(
            item.ancien_superieur, "Un agent change d'équipe",
            f"{_fiche(item.membre)['nom_complet']} rejoint l'équipe de {_fiche(item.responsable)['nom_complet']}.",
        )
    _prevenir(item.membre, "Votre équipe change", f"Vous relevez désormais de {_fiche(item.responsable)['nom_complet']}.")


def _equipes_ouvertes(user: User) -> list[dict]:
    """Les équipes où l'utilisateur peut ajouter : la sienne, et celles de ses collaborateurs qui encadrent à leur tour."""
    equipes = [{**_fiche(user), "moi": True}]
    for collaborateur in User.objects.filter(pk__in=_descendants(user.pk)).select_related("profil").order_by("last_name", "username"):
        if _est_responsable(collaborateur):
            equipes.append({**_fiche(collaborateur), "moi": False})
    return equipes


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def rattachements(request):
    moi = request.user
    if request.method == "GET":
        mes = RattachementEquipe.objects.select_related("membre", "responsable", "propose_par", "valideur", "ancien_superieur")
        en_attente = mes.filter(statut=STATUTS.EN_ATTENTE)
        recents = mes.exclude(statut=STATUTS.EN_ATTENTE).filter(Q(responsable=moi) | Q(propose_par=moi) | Q(valideur=moi))[:10]
        return Response({
            "peut_ajouter": _est_responsable(moi),
            "equipes": _equipes_ouvertes(moi) if _est_responsable(moi) else [],
            "a_valider": [_ligne(item) for item in en_attente.filter(valideur=moi)],
            "en_attente": [_ligne(item) for item in en_attente.filter(Q(responsable=moi) | Q(propose_par=moi))],
            "recents": [_ligne(item) for item in recents],
        })

    if not _est_responsable(moi):
        return Response({"detail": "Seul un responsable d'équipe peut ajouter un collaborateur."}, status=403)
    matricule = str(request.data.get("membre") or "").strip()
    cible = str(request.data.get("responsable") or "").strip() or moi.username
    membre = User.objects.filter(username=matricule, profil__isnull=False).select_related("profil").first()
    responsable = User.objects.filter(username=cible, profil__isnull=False).select_related("profil").first()
    if membre is None or membre.profil.administrateur:
        return Response({"detail": "Cet agent n'a pas de compte : il ne peut pas être rattaché à une équipe."}, status=400)
    if responsable is None:
        return Response({"detail": "L'équipe indiquée n'existe pas."}, status=400)

    d_autorite = responsable.pk != moi.pk
    if d_autorite and moi not in _superieurs(responsable):
        return Response({"detail": "Vous ne pouvez ajouter qu'à votre équipe ou à celle d'un de vos collaborateurs."}, status=403)
    if membre.pk == responsable.pk or membre in _superieurs(responsable):
        return Response({"detail": "Un responsable ne peut pas être rattaché à l'équipe d'un de ses subordonnés, ni à la sienne."}, status=400)
    if membre.profil.superieur_id == responsable.pk:
        return Response({"detail": f"{_fiche(membre)['nom_complet']} fait déjà partie de cette équipe."}, status=409)
    if RattachementEquipe.objects.filter(membre=membre, responsable=responsable, statut=STATUTS.EN_ATTENTE).exists():
        return Response({"detail": "Cet ajout attend déjà la confirmation du supérieur."}, status=409)

    superieur = _profil(responsable).superieur if _profil(responsable) is not None else None
    item = RattachementEquipe(membre=membre, responsable=responsable, propose_par=moi, d_autorite=d_autorite)
    if d_autorite:
        item.statut, item.valideur, item.decide_le = STATUTS.VALIDE, moi, timezone.now()
        _prevenir(
            responsable, "Un agent est ajouté à votre équipe",
            f"{_fiche(moi)['nom_complet']} a ajouté {_fiche(membre)['nom_complet']} à votre équipe, d'autorité.",
        )
    elif superieur is None:
        # Au sommet de la hiérarchie : personne à consulter.
        item.statut, item.decide_le = STATUTS.VALIDE, timezone.now()
    else:
        item.valideur = superieur
        _prevenir(
            superieur, "Un ajout d'équipe à confirmer",
            f"{_fiche(moi)['nom_complet']} ajoute {_fiche(membre)['nom_complet']} à son équipe : votre confirmation est attendue.",
            Notification.Categorie.DEMANDE, urgente=True,
        )
    item.save()
    if item.statut == STATUTS.VALIDE:
        _appliquer(item)
        item.save(update_fields=["ancien_superieur"])
    return Response(_ligne(item), status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def candidats(request):
    """Agents qui ont un compte et qu'on peut ajouter à une équipe, recherchés par nom, prénoms ou matricule."""
    texte = str(request.query_params.get("q") or "").strip()
    if len(texte) < 2 or not _est_responsable(request.user):
        return Response([])
    comptes = set(User.objects.filter(profil__isnull=False).values_list("username", flat=True))
    lignes = hors_administrateur(Agent.objects.filter(matricule__in=comptes).exclude(matricule=request.user.username))
    for mot in texte.replace(",", " ").split():
        lignes = lignes.filter(Q(nom__icontains=mot) | Q(prenoms__icontains=mot) | Q(matricule__icontains=mot))
    superieurs = {chef.username for chef in _superieurs(request.user)}
    sortie = []
    for agent in lignes.order_by("nom", "prenoms")[:15]:
        if agent.matricule in superieurs:
            continue
        compte = User.objects.select_related("profil__superieur").get(username=agent.matricule)
        chef = compte.profil.superieur
        sortie.append({
            "matricule": agent.matricule,
            "nom_complet": agent.nom_complet,
            "fonction": agent.fonction or agent.emploi or "",
            "structure": agent.service or agent.structure,
            "superieur": _fiche(chef)["nom_complet"] if chef is not None else "",
            "deja_dans_mon_equipe": chef is not None and chef.pk == request.user.pk,
        })
    return Response(sortie)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def decision(request, pk: int):
    """Le supérieur du responsable (ou l'un de ses supérieurs) confirme ou refuse l'ajout."""
    item = get_object_or_404(RattachementEquipe.objects.select_related("membre", "responsable", "propose_par", "valideur"), pk=pk)
    if item.statut != STATUTS.EN_ATTENTE:
        return Response({"detail": "Cet ajout a déjà reçu une réponse."}, status=409)
    if request.user.pk != item.valideur_id and request.user not in _superieurs(item.responsable):
        return Response({"detail": "Seul le supérieur du responsable confirme cet ajout."}, status=403)
    choix = str(request.data.get("decision") or "")
    if choix not in ("valider", "refuser"):
        return Response({"detail": "Indiquez « valider » ou « refuser »."}, status=400)
    motif = " ".join(str(request.data.get("motif") or "").split())[:240]
    if choix == "refuser" and not motif:
        return Response({"detail": "Indiquez le motif du refus."}, status=400)
    item.valideur, item.motif, item.decide_le = request.user, motif, timezone.now()
    if choix == "valider":
        item.statut = STATUTS.VALIDE
        _appliquer(item)
        _prevenir(item.propose_par, "Ajout confirmé", f"{_fiche(request.user)['nom_complet']} a confirmé l'arrivée de {_fiche(item.membre)['nom_complet']} dans votre équipe.")
    else:
        item.statut = STATUTS.REFUSE
        _prevenir(item.propose_par, "Ajout refusé", f"{_fiche(request.user)['nom_complet']} n'a pas confirmé l'arrivée de {_fiche(item.membre)['nom_complet']} : {motif}")
    item.save()
    return Response(_ligne(item))


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def rattachement(request, pk: int):
    """Celui qui a proposé l'ajout peut le retirer tant qu'il n'est pas confirmé."""
    item = get_object_or_404(RattachementEquipe, pk=pk)
    if item.propose_par_id != request.user.pk:
        return Response({"detail": "Seul l'auteur de la demande peut l'annuler."}, status=403)
    if item.statut != STATUTS.EN_ATTENTE:
        return Response({"detail": "Cet ajout a déjà reçu une réponse."}, status=409)
    item.statut, item.decide_le = STATUTS.ANNULE, timezone.now()
    item.save(update_fields=["statut", "decide_le"])
    return Response(status=204)
