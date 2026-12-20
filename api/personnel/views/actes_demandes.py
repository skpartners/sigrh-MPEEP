"""Demandes d'actes administratifs et leurs documents."""


from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..models import (
    Agent,
    Demande,
)
from ..hors_ligne import idempotente
from ..hors_ligne_catalogue import ACTE
from ..hors_ligne_droits import exiger_hors_ligne
from .dossier_agent import _detail


def _demande_acte_row(demande) -> dict:
    from ..present import _pieces_demande

    return {
        "reference": demande.reference,
        "nature": demande.nature,
        "type_acte": demande.type_acte,
        "agent": {"matricule": demande.agent.matricule, "nom_complet": demande.agent.nom_complet},
        "categorie": demande.categorie,
        "motif": demande.motif or (demande.visas.order_by("ordre").values_list("commentaire", flat=True).first() or ""),
        "debut": demande.debut.isoformat() if demande.debut else "",
        "fin": demande.fin.isoformat() if demande.fin else "",
        "destinataire": demande.destinataire,
        "justificatif_url": demande.justificatif.url if demande.justificatif else "",
        "pieces": _pieces_demande(demande),
        "etape": demande.etape,
        "depose_le": demande.depose_le.isoformat(),
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def demandes_actes(request):
    """Actes demandables et demandes qui attendent le visa de l'utilisateur : celles de son équipe arrivées à son
    niveau (Mon espace › Mon équipe › Demandes en attente de validation)."""
    from ..demande_acte import CATEGORIE, PorteeValideurs, peut_decider, realigner_n1, types

    realigner_n1()
    en_cours = Demande.objects.filter(categorie__in=[CATEGORIE, "conge", "mutation"]).select_related("agent").prefetch_related("pieces_jointes").order_by("depose_le", "id")
    portee = PorteeValideurs()  # le périmètre de l'utilisateur, calculé une fois pour toute la liste
    a_traiter = [_demande_acte_row(item) for item in en_cours if peut_decider(request.user, item, portee)]
    return Response({"types": types(), "a_traiter": a_traiter})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser, MultiPartParser, FormParser])
@exiger_hors_ligne(ACTE)
@idempotente
def deposer_demande_acte(request, matricule: str):
    """L'agent demande un acte en son nom : attestation, permission ou autorisation d'absence."""
    from ..demande_acte import deposer

    if request.user.username != matricule:
        return Response({"detail": "Vous ne pouvez demander un acte qu'en votre nom."}, status=403)
    agent = get_object_or_404(Agent.objects.all(), matricule=matricule)
    fichiers = list(request.FILES.getlist("pieces"))
    principal = request.FILES.get("justificatif")
    if principal is not None:
        fichiers.insert(0, principal)
    erreur = deposer(agent, request.data, pieces=fichiers)
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(_detail(agent, request.user), status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def decider_demande_acte(request, reference: str):
    """Vise ou refuse une demande d'acte à l'étape qui revient à l'utilisateur."""
    from ..demande_acte import CATEGORIE, decider, peut_decider

    demande = get_object_or_404(Demande.objects.select_related("agent"), reference=reference, categorie__in=[CATEGORIE, "conge", "mutation"])
    from ..demande_acte import realigner_n1

    realigner_n1()
    if not peut_decider(request.user, demande):
        return Response({"detail": "Cette demande n'attend pas votre visa."}, status=403)
    erreur = decider(demande, request.user, str(request.data.get("sens") or ""), str(request.data.get("motif") or ""))
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(_detail(demande.agent, request.user))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def document_demande_acte(request, reference: str):
    """PDF de l'acte délivré, pour l'agent concerné ou pour un responsable."""
    from ..demande_acte import CATEGORIE, ROLES_CHEF, delivree, visa_final
    from ..rapports.convocation import Signataire
    from ..rapports.documents import rendre_acte_demande

    demande = get_object_or_404(Demande.objects.select_related("agent"), reference=reference, categorie=CATEGORIE)
    role = getattr(getattr(request.user, "profil", None), "role", "")
    if request.user.username != demande.agent.matricule and role not in ROLES_CHEF:
        return Response({"detail": "Cet acte ne vous est pas destiné."}, status=403)
    if demande.document_signe:
        from ..secretariat import _reponse_fichier

        return _reponse_fichier(demande)
    from ..acte_conge import a_un_parcours

    # Un acte qui suit le parcours papier n'est disponible qu'une fois signé, daté et scanné par le service courrier.
    if not delivree(demande) or a_un_parcours(demande):
        return Response({"detail": "Cet acte n'est pas encore délivré."}, status=409)
    visa = visa_final(demande)
    image = None
    if visa is not None and visa.signature:
        try:
            with visa.signature.open("rb") as source:
                image = source.read()
        except (OSError, ValueError):
            image = None
    qualite = "Le Directeur des ressources humaines" if visa is None or visa.instance == "Visa DRH" else (visa.fonction or visa.instance)
    signataire = Signataire(visa.titulaire if visa else "", qualite, f"Visa {visa.reference}" if visa and visa.reference else "", image)
    reponse = HttpResponse(rendre_acte_demande(demande, signataire), content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="{demande.reference}.pdf"'
    return reponse
