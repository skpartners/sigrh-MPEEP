"""Toute saisie est rejouable : la même garantie sur toutes les routes, posée à leur entrée.

Une saisie envoyée avec une clé d'idempotence ne s'exécute qu'une fois. Une saisie rejouée depuis la file d'attente d'un
appareil (en-tête `X-Hors-Ligne`) exige en plus que le rôle ait le droit d'agir hors ligne ; la vue applique ensuite ses
contrôles habituels sur l'état du dossier au moment de l'envoi.
"""

from __future__ import annotations

import functools

from django.http import JsonResponse
from django.urls.resolvers import URLPattern, URLResolver
from rest_framework.response import Response

from .authentification import JetonSigrh
from .hors_ligne import AVEC_IDEMPOTENCE_PROPRE, ENTETE_CLE, idempotente
from .hors_ligne_catalogue import SAISIE
from .hors_ligne_droits import AVEC_CAPACITE_PROPRE, ENTETE_DIFFERE, REFUS_DIFFERE, capacites_de

# Ouverture de session, comptes, habilitations et réglages : jamais différés. La même liste existe côté application (differe.ts).
INTERDITES = ("auth/", "adhesion/", "utilisateurs/", "circuits/", "parametres/", "structures/", "hors-ligne/", "taches/", "public/", "me/")
ECRITURES = {"POST", "PUT", "PATCH", "DELETE"}


def _rejouable(vue, route: str):
    classe = getattr(vue, "cls", vue)  # `@api_view` nomme sa classe d'après la fonction décorée
    nom = (getattr(classe, "__module__", ""), getattr(classe, "__name__", ""))
    propre, deja_rejouable = nom in AVEC_CAPACITE_PROPRE, nom in AVEC_IDEMPOTENCE_PROPRE
    interdite = route.startswith(INTERDITES)

    @functools.wraps(vue)
    def enveloppe(request, *args, **kwargs):
        differe = bool(request.headers.get(ENTETE_DIFFERE))
        if request.method not in ECRITURES or not (differe or request.headers.get(ENTETE_CLE)):
            return vue(request, *args, **kwargs)
        try:
            identifie = JetonSigrh().authenticate(request)
        except Exception:  # noqa: BLE001 : jeton absent ou invalide : la vue répond elle-même 401
            identifie = None
        if identifie is None:
            return vue(request, *args, **kwargs)
        user = identifie[0]
        if differe and (interdite or (not propre and SAISIE not in capacites_de(user))):
            return JsonResponse({"detail": REFUS_DIFFERE, "code": "hors_ligne_refuse"}, status=403)
        if interdite or deja_rejouable or not request.headers.get(ENTETE_CLE):
            return vue(request, *args, **kwargs)

        # `idempotente` attend la requête DRF pour lire le compte : on lui présente la requête d'origine et son utilisateur.
        request.user = user
        reponse = idempotente(vue)(request, *args, **kwargs)
        if isinstance(reponse, Response) and not hasattr(reponse, "accepted_renderer"):
            entetes = {"Idempotent-Replayed": "true"} if reponse.has_header("Idempotent-Replayed") else None
            return JsonResponse(reponse.data, status=reponse.status_code, safe=False, headers=entetes)
        return reponse

    return enveloppe


def rendre_rejouables(patterns: list, prefixe: str = "") -> list:
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            rendre_rejouables(pattern.url_patterns, prefixe + str(pattern.pattern))
        elif isinstance(pattern, URLPattern):
            pattern.callback = _rejouable(pattern.callback, prefixe + str(pattern.pattern))
    return patterns
