"""Visibilité des agents : tout écran qui liste ou calcule sur des agents passe par ces aides.

Le périmètre dépend de l'utilisateur connecté (voir `rattachement.py`). `None` signifie tout le ministère.
"""

from functools import wraps

from rest_framework.response import Response

from .utilisateurs import perimetre_matricules


def matricules_visibles(user) -> set[str] | None:
    return perimetre_matricules(user)


def matricules_administrateur() -> set[str]:
    """Le compte administrateur du système n'est pas un agent du ministère."""
    from .models import ParametresMinistere, Profil

    matricules = set(Profil.objects.filter(administrateur=True).values_list("user__username", flat=True))
    objet = ParametresMinistere.objects.filter(pk=1).only("admin_matricule").first()
    if objet and objet.admin_matricule:
        matricules.add(objet.admin_matricule)
    return {matricule for matricule in matricules if matricule}


def hors_administrateur(qs, champ: str = "matricule"):
    """Retire l'administrateur du système d'une liste d'agents."""
    exclus = matricules_administrateur()
    return qs.exclude(**{f"{champ}__in": exclus}) if exclus else qs


def agents_visibles(qs, user, champ: str = "matricule"):
    """Restreint un queryset au périmètre ; `champ` désigne le matricule de l'agent (ex. « agent__matricule »)."""
    qs = hors_administrateur(qs, champ)
    visibles = matricules_visibles(user)
    return qs if visibles is None else qs.filter(**{f"{champ}__in": visibles})


def agent_visible(user, agent) -> bool:
    visibles = matricules_visibles(user)
    return visibles is None or agent.matricule in visibles


def refus_hors_perimetre() -> Response:
    return Response({"detail": "Ce dossier est hors de votre supervision."}, status=404)


def dans_le_perimetre(vue):
    """Décorateur d'une route `…/<matricule>/…` : 404 quand l'agent n'est pas sous la supervision de l'utilisateur."""

    @wraps(vue)
    def enveloppe(request, matricule, *args, **kwargs):
        from .models import Agent

        agent = Agent.objects.filter(matricule=matricule).first()
        if agent is not None and not agent_visible(request.user, agent):
            return refus_hors_perimetre()
        reponse = vue(request, matricule, *args, **kwargs)
        if agent is not None and reponse.status_code < 300:
            from .consultations import noter

            noter(request, matricule, vue.__name__)
        return reponse

    return enveloppe
