"""Tableaux de bord et rapports de pilotage."""


from django.http import HttpResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..taches import en_arriere_plan
from ..models import (
    Absence,
    Agent,
    DossierRetraite,
    DemandeDotation,
    EntiteTutelle,
    FicheBesoin,
    PrestationSociale,
    ProcedureDisciplinaire,
    Publication,
    SessionFormation,
    InscriptionFormation,
)
from ..present import (
    visa_row,
)
from .socle import EXERCICE, _snapshot


def _n(valeur: int) -> str:
    return f"{valeur:_}".replace("_", " ")


def _activite() -> list[dict]:
    """Compteurs lus dans les registres, pour le tableau de bord."""
    conges_clos = [
        Absence.Instruction.SIGNE,
        Absence.Instruction.REJETE,
        Absence.Instruction.DECALE,
        Absence.Instruction.APPROBATION_AUTO,
    ]
    return [
        {
            "cle": "dossiers",
            "libelle": "Dossiers agents",
            "valeur": _n(Agent.objects.count()),
            "detail": f"{_n(EntiteTutelle.objects.count())} structures",
            "icone": "badge",
            "lien": "/app/dossiers",
        },
        {
            "cle": "absences",
            "libelle": "Absences",
            "valeur": _n(Absence.objects.count()),
            "detail": f"{_n(Absence.objects.filter(decision=Absence.Decision.EN_ATTENTE).count())} en attente de décision",
            "icone": "event_busy",
            "lien": "/app/carrieres/absences",
        },
        {
            "cle": "conges",
            "libelle": "Congés",
            "valeur": _n(Absence.objects.exclude(instruction="").count()),
            "detail": f"{_n(Absence.objects.exclude(instruction='').exclude(instruction__in=conges_clos).count())} à instruire",
            "icone": "beach_access",
            "lien": "/app/carrieres/conges",
        },
        {
            "cle": "discipline",
            "libelle": "Discipline",
            "valeur": _n(
                ProcedureDisciplinaire.objects.exclude(
                    avis__in=[ProcedureDisciplinaire.Avis.SANCTION, ProcedureDisciplinaire.Avis.CLASSEE]
                ).count()
            ),
            "detail": "procédures encore ouvertes",
            "icone": "gavel",
            "lien": "/app/carrieres/procedures-disciplinaires",
        },
        {
            "cle": "fin",
            "libelle": "Fin de carrière",
            "valeur": _n(DossierRetraite.objects.count()),
            "detail": "dossiers de départ à la retraite",
            "icone": "elderly",
            "lien": "/app/carrieres/fin-de-carriere",
        },
        {
            "cle": "social",
            "libelle": "Action sociale",
            "valeur": _n(PrestationSociale.objects.count()),
            "detail": f"{_n(PrestationSociale.objects.exclude(etat__in=['', PrestationSociale.Etat.MANDATEE]).count())} dossiers encore ouverts",
            "icone": "volunteer_activism",
            "lien": "/app/action-sociale",
        },
        {
            "cle": "formation",
            "libelle": "Formation",
            "valeur": _n(SessionFormation.objects.filter(ouverte=True, annulee=False).count()),
            "detail": f"{_n(InscriptionFormation.objects.count())} inscriptions",
            "icone": "school",
            "lien": "/app/formation",
        },
        {
            "cle": "besoins",
            "libelle": "Besoins GPEC",
            "valeur": _n(FicheBesoin.objects.filter(campagne__ouverte=True).count()),
            "detail": f"{_n(FicheBesoin.objects.filter(campagne__ouverte=True).values('entite').distinct().count())} structures ont répondu",
            "icone": "groups",
            "lien": "/app/gpec/expression-des-besoins",
        },
        {
            "cle": "recrutement",
            "libelle": "Recrutement",
            "valeur": _n(
                DemandeDotation.objects.exclude(
                    statut__in=[DemandeDotation.Statut.ACTE, DemandeDotation.Statut.REJET]
                ).count()
            ),
            "detail": "demandes de poste encore ouvertes",
            "icone": "person_add",
            "lien": "/app/gpec/recrutement",
        },
        {
            "cle": "communication",
            "libelle": "Communication",
            "valeur": _n(Publication.objects.filter(statut=Publication.Statut.DIFFUSE).count()),
            "detail": f"{_n(Publication.objects.filter(statut=Publication.Statut.VISA).count())} en attente du visa du DRH",
            "icone": "campaign",
            "lien": "/app/communication",
        },
    ]


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard(request):
    """Tableau de bord de Mon équipe, limité au périmètre de l'utilisateur : seul l'administrateur voit tout le ministère."""
    return _tableau_de_bord(request, complet=False)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_grh(request):
    """Tableau de bord de la GRH : le même, sur tout le personnel, pour les gestionnaires (garde : habilitation GRH)."""
    return _tableau_de_bord(request, complet=True)


def _tableau_de_bord(request, complet: bool):
    from ..dossiers_en_cours import compter
    from ..tableau_de_bord import etats, kpis, visas_en_attente
    from ..utilisateurs import perimetre_tableau_de_bord

    _snapshot()  # crée l'instantané de l'exercice s'il manque
    matricules = perimetre_tableau_de_bord(request.user, complet)
    visas = visas_en_attente(matricules)
    etats_calcules = etats(request.user, EXERCICE, matricules, complet)
    return Response(
        {
            "exercice": EXERCICE,
            "campagne": None,
            # Indicateurs et états lus en direct, à la place des chiffres figés de l'instantané.
            "kpis": kpis(EXERCICE, etats_calcules, complet, compter(request.user)),
            "etats": etats_calcules,
            # Compteurs des registres du ministère entier : réservés à l'administrateur.
            "modules": _activite() if matricules is None else [],
            "visas": [visa_row(item) for item in visas.select_related("agent")],
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@en_arriere_plan("Rapport de pilotage")
def exporter_pilotage(request):
    return _rapport_pilotage(request, ministere=False)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@en_arriere_plan("Rapport de pilotage du ministère")
def exporter_pilotage_grh(request):
    return _rapport_pilotage(request, ministere=True)


def _rapport_pilotage(request, ministere: bool):
    from ..rapports.pilotage import rendre_pilotage

    contenu = rendre_pilotage(request.user, ministere)
    reponse = HttpResponse(contenu, content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="rapport-pilotage-{EXERCICE}.pdf"'
    return reponse
