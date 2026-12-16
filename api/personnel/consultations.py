"""Journal des consultations de dossiers : qui a lu la fiche de qui, quand, et par quelle page."""

from datetime import timedelta

from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .authentification import adresse_appelant

# En-tête posé par le préchargement hors ligne : la lecture est tracée, mais n'est pas présentée comme un affichage.
EN_TETE_PRECHARGEMENT = "HTTP_X_PRECHARGEMENT"


def noter(request, matricule: str, rubrique: str) -> None:
    """Une ligne par lecteur, dossier et rubrique, au plus une fois par heure."""
    from .models import Consultation

    if request.method != "GET" or request.user.username == matricule:
        return
    prechargement = bool(request.META.get(EN_TETE_PRECHARGEMENT))
    ligne = {"lecteur": request.user.username, "matricule": matricule[:150], "rubrique": rubrique[:80], "prechargement": prechargement}
    if Consultation.objects.filter(**ligne, le__gte=timezone.now() - timedelta(hours=1)).exists():
        return
    Consultation.objects.create(**ligne, adresse=adresse_appelant(request))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def journal(request):
    """Réservé à l'administrateur. `matricule` : dossier consulté ou lecteur."""
    from django.contrib.auth.models import User
    from django.db.models import Q

    from .models import Agent, Consultation
    from .parametres import _peut_modifier

    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    lignes = Consultation.objects.order_by("-le")
    recherche = str(request.GET.get("matricule") or "").strip()
    if recherche:
        lignes = lignes.filter(Q(matricule__iexact=recherche) | Q(lecteur__iexact=recherche))
    lignes = list(lignes[:200])
    noms = {u.username: f"{u.last_name} {u.first_name}".strip() for u in User.objects.filter(username__in=[l.lecteur for l in lignes])}
    agents = {a.matricule: f"{a.nom} {a.prenoms}".strip() for a in Agent.objects.filter(matricule__in=[l.matricule for l in lignes]).only("matricule", "nom", "prenoms")}
    return Response({
        "lignes": [
            {
                "id": l.pk,
                "le": l.le.isoformat(),
                "lecteur": l.lecteur,
                "lecteur_nom": noms.get(l.lecteur, ""),
                "matricule": l.matricule,
                "agent_nom": agents.get(l.matricule, ""),
                "rubrique": l.rubrique,
                "prechargement": l.prechargement,
                "adresse": l.adresse,
            }
            for l in lignes
        ]
    })
