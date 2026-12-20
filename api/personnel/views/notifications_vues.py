"""Notifications de l'utilisateur et page d'un module."""


from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..models import (
    Acte,
    Notification,
)
from ..hors_ligne_catalogue import NOTIFICATION
from ..hors_ligne_droits import exiger_hors_ligne
from ..present import (
    acte_row,
    notification_row,
)
from .socle import _snapshot


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def module(_request, domaine: str):
    if domaine not in {Acte.Domaine.SOCIAL, Acte.Domaine.FORMATION, Acte.Domaine.CARRIERE}:
        return Response({"detail": "Module inconnu."}, status=404)
    snap = _snapshot()
    meta = (snap.modules or {}).get(domaine, {})
    actes = Acte.objects.filter(domaine=domaine).select_related("agent")
    return Response({**meta, "domaine": domaine, "actes": [acte_row(item) for item in actes]})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def notifications(request):
    from ..echeances import surveiller_si_besoin

    surveiller_si_besoin()
    # Une notification lue a rempli son rôle : elle disparaît de la liste (elle reste conservée en base).
    rows = Notification.objects.filter(destinataire=request.user, lue=False)[:30]
    return Response(
        {
            "non_lues": Notification.objects.filter(destinataire=request.user, lue=False).count(),
            "notifications": [notification_row(item) for item in rows],
        }
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@exiger_hors_ligne(NOTIFICATION)
def notification_lue(request, pk: int):
    notification = get_object_or_404(Notification, pk=pk, destinataire=request.user)
    notification.lue = True
    notification.save(update_fields=["lue"])
    return Response(notification_row(notification))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@exiger_hors_ligne(NOTIFICATION)
def notifications_toutes_lues(request):
    total = Notification.objects.filter(destinataire=request.user, lue=False).update(lue=True)
    return Response({"marquees": total})
