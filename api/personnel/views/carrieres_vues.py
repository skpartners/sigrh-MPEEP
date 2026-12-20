"""Carrières : types de fin de carrière et registres."""


from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..models import (
    Absence,
    Acte,
    Agent,
    AlerteReleve,
    LigneAvancement,
    MouvementStrategique,
    TypeFinCarriere,
)
from .. import resume_carrieres
from ..visibilite import agents_visibles
from ..present import (
    acte_row,
    absence_row,
    alerte_row,
    avancement_row,
    mouvement_row,
    registre_agent,
)
from .socle import SNAPSHOT_PAR_DEFAUT, _snapshot


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def types_fin_carriere(_request):
    return Response([{"code": item.code, "libelle": item.libelle} for item in TypeFinCarriere.objects.all()])


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def carrieres(request):
    snap = _snapshot()
    lignes = agents_visibles(LigneAvancement.objects.select_related("agent"), request.user, "agent__matricule")
    mouvements = agents_visibles(MouvementStrategique.objects.select_related("agent"), request.user, "agent__matricule")
    alertes = agents_visibles(AlerteReleve.objects.select_related("titulaire"), request.user, "titulaire__matricule")
    return Response(
        {
            "titre": snap.carriere.get("titre", SNAPSHOT_PAR_DEFAUT["carriere"]["titre"]),
            "chapo": snap.carriere.get("chapo", SNAPSHOT_PAR_DEFAUT["carriere"]["chapo"]),
            **resume_carrieres.resume(request.user, timezone.localdate()),
            "lignes": [avancement_row(item) for item in lignes],
            "mouvements": [mouvement_row(item) for item in mouvements],
            "alertes": [alerte_row(item) for item in alertes],
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def carrieres_registres(request):
    agents = agents_visibles(Agent.objects.all().prefetch_related("actes"), request.user)
    absences = agents_visibles(Absence.objects.select_related("agent"), request.user, "agent__matricule")
    actes = agents_visibles(
        Acte.objects.filter(domaine__in=[Acte.Domaine.CARRIERE, Acte.Domaine.CONGE]).select_related("agent"),
        request.user, "agent__matricule",
    )
    return Response(
        {
            "agents": [registre_agent(agent) for agent in agents],
            "absences": [absence_row(item) for item in absences],
            "actes": [acte_row(item) for item in actes],
        }
    )
