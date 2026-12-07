"""Profil agent, onglet « Événements » : ce que l'équipe de communication RH a diffusé, lisible sans passer par son module."""

from pathlib import Path

from django.contrib.auth.models import User
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import relais
from .communication import NATURES, URGENCES, _quand, destinataires_de
from .models import Agent, LecturePublication, Notification, Publication, RelaiPublication

P = Publication.Perimetre


def _visible_pour(user, publication: Publication, memo: dict | None = None) -> bool:
    """Une publication diffusée se lit si le périmètre visé comprend le compte."""
    if publication.statut != Publication.Statut.DIFFUSE:
        return False
    if publication.perimetre == P.TOUS:
        return True
    if publication.perimetre in {P.STRUCTURE, P.RESPONSABLES}:
        # Une structure choisie en cascade (ses agents, ou ses responsables), ou la chaîne des relais d'une communication personnalisée.
        return user.username in destinataires_de(publication, memo=memo)
    profil = getattr(user, "profil", None)
    if publication.perimetre == P.CADRES:
        agent = Agent.objects.filter(matricule=user.username).only("categorie").first()
        return agent is not None and agent.categorie.upper().startswith("A")
    return profil is not None and "ressource" in (profil.fonction or "").lower()


def _publications(user) -> list[Publication]:
    diffusees = Publication.objects.filter(statut=Publication.Statut.DIFFUSE).order_by("-publiee_le", "-id")[:200]
    memo: dict = {}  # destinataires de chaque structure visée, calculés une fois
    return [item for item in diffusees if _visible_pour(user, item, memo)]


def _ligne(publication: Publication, vues: set[int], lues: set[int], recus: dict[int, RelaiPublication] | None = None, relayes: set[int] | None = None) -> dict:
    recu = (recus or {}).get(publication.id)
    return {
        "id": publication.id,
        "reference": publication.reference,
        "nature": publication.nature,
        "nature_libelle": NATURES[publication.nature],
        "urgence": publication.urgence,
        "urgence_libelle": URGENCES[publication.urgence],
        "intitule": publication.intitule,
        "corps": publication.corps,
        "signataire": publication.signataire,
        "echeance": publication.echeance.isoformat() if publication.echeance else None,
        "publiee_le": timezone.localtime(publication.publiee_le).isoformat() if publication.publiee_le else None,
        "publiee_libelle": _quand(publication.publiee_le or publication.creee_le),
        "piece_nom": Path(publication.piece.name).name if publication.piece else "",
        "accuse": publication.accuse,
        # Vu : le détail a été ouvert. Lu : l'agent a confirmé sa lecture.
        "vue": publication.id in vues,
        "lue": publication.id in lues,
        # Communication personnalisée : confiée à ce responsable, qui la fait suivre dans sa structure.
        "a_relayer": recu is not None,
        "relais_de": (recu.expediteur.get_full_name() or recu.expediteur.username) if recu is not None else "",
        "relais_message": recu.message if recu is not None else "",
        "deja_relaye": publication.id in (relayes or set()),
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def evenements(request):
    """Communications diffusées à l'utilisateur, les plus récentes d'abord ; aucune habilitation de communication n'est requise."""
    publications = _publications(request.user)
    lectures = list(LecturePublication.objects.filter(lecteur=request.user).values_list("publication_id", "lu_le"))
    vues = {identifiant for identifiant, _lu in lectures}
    lues = {identifiant for identifiant, lu_le in lectures if lu_le is not None}
    recus = {
        ligne.publication_id: ligne
        for ligne in RelaiPublication.objects.filter(destinataire=request.user, publication__in=[item.id for item in publications]).select_related("expediteur")
    }
    relayes = set(RelaiPublication.objects.filter(expediteur=request.user).values_list("publication_id", flat=True))
    return Response({"evenements": [_ligne(item, vues, lues, recus, relayes) for item in publications]})


def _suivre(request, pk: int, lu: bool) -> Response:
    publication = get_object_or_404(Publication, pk=pk)
    if not _visible_pour(request.user, publication):
        return Response({"detail": "Cette publication ne vous est pas destinée."}, status=403)
    lecture, _cree = LecturePublication.objects.get_or_create(publication=publication, lecteur=request.user)
    if lu and lecture.lu_le is None:
        lecture.lu_le = timezone.now()
        lecture.save(update_fields=["lu_le"])
    # Ouvrir la publication éteint aussi la notification qui l'annonçait.
    Notification.objects.filter(destinataire=request.user, lien=lien_evenement(publication), lue=False).update(lue=True)
    return Response({"id": publication.id, "vue": True, "lue": lecture.lu_le is not None})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def marquer_vu(request, pk: int):
    """Vu : l'ouverture du détail suffit, l'agent n'a rien à confirmer."""
    return _suivre(request, pk, lu=False)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def marquer_lu(request, pk: int):
    """Lu : l'agent confirme avoir lu le document (accusé de lecture). Cela vaut aussi « vu »."""
    return _suivre(request, pk, lu=True)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def piece(request, pk: int):
    publication = get_object_or_404(Publication, pk=pk)
    if not _visible_pour(request.user, publication):
        return Response({"detail": "Cette publication ne vous est pas destinée."}, status=403)
    if not publication.piece:
        return Response({"detail": "Cette publication n'a pas de pièce jointe."}, status=404)
    return FileResponse(publication.piece.open("rb"), as_attachment=True, filename=Path(publication.piece.name).name)


def lien_evenement(publication: Publication) -> str:
    """Route ouverte au clic d'une notification : l'onglet Événements du profil, sur la publication concernée."""
    return f"/app/agents?onglet=evenements&evenement={publication.id}"


def prevenir_destinataires(publication: Publication, auteur=None) -> int:
    """À la diffusion, chaque destinataire reçoit une notification qui l'amène sur l'onglet Événements de son profil."""
    if publication.perimetre == P.RESPONSABLES:
        # Personnalisée : seuls les responsables choisis sont prévenus ; les agents attendent leur relais.
        return relais.prevenir_responsables(publication)
    visees = destinataires_de(publication)
    comptes = User.objects.filter(is_active=True, username__in=visees, profil__isnull=False)
    if auteur is not None:
        comptes = comptes.exclude(pk=auteur.pk)
    maintenant = timezone.now()
    evenement = publication.nature == Publication.Nature.EVENEMENT
    notifications = [
        Notification(
            destinataire=compte,
            categorie=Notification.Categorie.SYSTEME,
            titre="Nouvel événement" if evenement else "Nouvelle communication de la DRH",
            message=publication.intitule[:280],
            lien=lien_evenement(publication),
            urgente=publication.urgence == Publication.Urgence.URGENT,
            creee_le=maintenant,
        )
        for compte in comptes
    ]
    Notification.objects.bulk_create(notifications)
    return len(notifications)
