"""Limitation globale de débit de l'API : un compte valide, ou un visiteur anonyme, ne peut pas la saturer.

Les plafonds sont larges (l'application interroge souvent l'API : rafraîchissements, temps réel, saisie hors ligne
rejouée) et se règlent par SIGRH_LIMITE_UTILISATEUR et SIGRH_LIMITE_ANONYME (« 600/min »). Les points d'accès qui ont
leur propre limite (connexion, dépôt de ticket, vérification de QR code) la gardent en plus de celle-ci.
Le cache partagé (Redis en production) rend le décompte commun à tous les processus.
"""

from rest_framework.throttling import SimpleRateThrottle


def adresse(request) -> str:
    """Derrière Cloudflare, l'adresse du visiteur est dans CF-Connecting-IP."""
    return request.META.get("HTTP_CF_CONNECTING_IP") or request.META.get("REMOTE_ADDR", "") or "?"


class LimiteUtilisateur(SimpleRateThrottle):
    scope = "utilisateur"

    def get_cache_key(self, request, view):
        pk = getattr(getattr(request, "user", None), "pk", None)
        if pk is None:
            return None
        return self.cache_format % {"scope": self.scope, "ident": pk}


class LimiteAnonyme(SimpleRateThrottle):
    scope = "anonyme"

    def get_cache_key(self, request, view):
        if getattr(getattr(request, "user", None), "pk", None) is not None:
            return None
        return self.cache_format % {"scope": self.scope, "ident": adresse(request)}
