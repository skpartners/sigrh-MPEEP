"""Statistiques : catalogue, cube, compositions, exports et planification."""


from django.utils import timezone
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..taches import en_arriere_plan
from ..models import (
    Notification,
    CompositionStatistique,
)
from ..utilisateurs import perimetre_matricules
from ..statistiques import FiltreInconnu, calculer, classeur, diaporama, lire_echeance, synthese
from ..statistiques_dynamiques import (
    CompositionInvalide,
    calculer_cube,
    lister_agents,
    configuration_de,
    decrire_catalogue,
    presenter,
    valider_tableau,
)



@api_view(["GET"])
@permission_classes([IsAuthenticated])
def statistiques(request):
    try:
        return Response(calculer(
            request.GET.get("structure", ""),
            request.GET.get("segment", ""),
            request.GET.get("exercice", ""),
            perimetre_matricules(request.user),
        ))
    except FiltreInconnu as exc:
        return Response({"detail": str(exc)}, status=400)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@en_arriere_plan("Export des statistiques")
def export_statistiques(request, format_export):
    try:
        corps = calculer(
            request.GET.get("structure", ""),
            request.GET.get("segment", ""),
            request.GET.get("exercice", ""),
            perimetre_matricules(request.user),
        )
    except FiltreInconnu as exc:
        return Response({"detail": str(exc)}, status=400)
    if format_export == "xlsx":
        contenu, type_mime, extension = classeur(corps), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"
    elif format_export == "pdf":
        contenu, type_mime, extension = synthese(corps), "application/pdf", "pdf"
    elif format_export == "pptx":
        contenu, type_mime, extension = diaporama(corps), "application/vnd.openxmlformats-officedocument.presentationml.presentation", "pptx"
    else:
        return Response({"detail": "Ce format d'export n'est pas disponible."}, status=404)
    reponse = HttpResponse(contenu, content_type=type_mime)
    reponse["Content-Disposition"] = f'attachment; filename="statistiques-{corps["exercice"]}.{extension}"'
    return reponse


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def planifier_statistiques(request):
    try:
        echeance = lire_echeance(str(request.data.get("echeance", "")))
    except FiltreInconnu as exc:
        return Response({"detail": str(exc)}, status=400)
    if echeance < timezone.localdate():
        return Response({"detail": "La date du point ne peut pas être passée."}, status=400)
    objet = str(request.data.get("objet", "")).strip()
    if not objet:
        return Response({"detail": "Indiquez l'objet du point."}, status=400)
    Notification.objects.create(
        destinataire=request.user,
        categorie=Notification.Categorie.SYSTEME,
        titre="Point statistique au Cabinet",
        message=f"Point prévu le {echeance.strftime('%d/%m/%Y')} — {objet}"[:280],
        lien="/app/statistiques",
        creee_le=timezone.now(),
    )
    return Response({"detail": "Le point est inscrit dans vos notifications."}, status=201)


def _reponse_composition(exc: CompositionInvalide):
    return Response({"detail": str(exc)}, status=400)


def _corps_composition(data, composition=None) -> dict:
    nom = data["nom"] if "nom" in data else (composition.nom if composition else "")
    if "configuration" in data:
        configuration = data["configuration"]
    else:
        configuration = configuration_de(composition) if composition else None
    return valider_tableau(nom, configuration)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def catalogue_statistiques(_request):
    return Response(decrire_catalogue())


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def cube_statistiques(request):
    try:
        return Response(calculer_cube(
            request.GET.get("source", ""),
            request.GET.get("champs", ""),
            request.GET.get("croisements", ""),
            request.GET.get("periodes", ""),
            perimetre_matricules(request.user),
        ))
    except CompositionInvalide as exc:
        return _reponse_composition(exc)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def agents_statistiques(request):
    """Noms des agents qui composent le graphique, dans le périmètre de l'utilisateur."""
    try:
        return Response(lister_agents(
            request.GET.get("source", ""),
            request.GET.get("champs", ""),
            request.GET.get("croisements", ""),
            request.GET.get("periodes", ""),
            perimetre_matricules(request.user),
        ))
    except CompositionInvalide as exc:
        return _reponse_composition(exc)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def compositions_statistiques(request):
    if request.method == "GET":
        lignes = CompositionStatistique.objects.select_related("auteur")
        return Response([presenter(item, request.user) for item in lignes])
    try:
        corps = _corps_composition(request.data)
    except CompositionInvalide as exc:
        return _reponse_composition(exc)
    composition = CompositionStatistique.objects.create(auteur=request.user, **corps)
    return Response(presenter(composition, request.user), status=201)


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def composition_statistique(request, pk: int):
    composition = get_object_or_404(CompositionStatistique.objects.select_related("auteur"), pk=pk)
    if request.method == "GET":
        return Response(presenter(composition, request.user))
    if composition.auteur_id != request.user.id:
        return Response({"detail": "Ce tableau ne vous appartient pas."}, status=403)
    if request.method == "DELETE":
        composition.delete()
        return Response(status=204)
    try:
        corps = _corps_composition(request.data, composition)
    except CompositionInvalide as exc:
        return _reponse_composition(exc)
    for cle, valeur in corps.items():
        setattr(composition, cle, valeur)
    composition.save()
    return Response(presenter(composition, request.user))
