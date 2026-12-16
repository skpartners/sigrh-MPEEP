"""Jeton d'API (durée de vie, mot de passe à changer), limite des essais de connexion, auteur des documents."""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth.backends import BaseBackend
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.core.exceptions import PermissionDenied
from django.dispatch import receiver
from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.exceptions import PermissionDenied as RefusApi

from .rapports.auteur import noter_auteur, oublier_auteur

FENETRE = timedelta(minutes=15)
ESSAIS_PAR_COMPTE = 5
# Large : tout un service peut sortir par la même adresse.
ESSAIS_PAR_ADRESSE = 50
# Seules routes ouvertes à un compte qui doit changer son mot de passe.
ROUTES_DU_CHANGEMENT = ("/api/v1/me/", "/api/v1/me/mot-de-passe/", "/api/v1/auth/logout/")


def jeton_expire(jeton) -> bool:
    return jeton.created < timezone.now() - timedelta(hours=settings.JETON_HEURES)


class JetonSigrh(TokenAuthentication):
    def authenticate(self, request):
        resultat = super().authenticate(request)
        if resultat is None:
            return None
        user = resultat[0]
        profil = getattr(user, "profil", None)
        if profil is not None and profil.mot_de_passe_a_changer and not request.path.endswith(ROUTES_DU_CHANGEMENT):
            raise RefusApi({"detail": "Changez d'abord votre mot de passe.", "code": "mot_de_passe_a_changer"})
        noter_auteur(user)
        return resultat

    def authenticate_credentials(self, key):
        user, jeton = super().authenticate_credentials(key)
        if jeton_expire(jeton):
            jeton.delete()
            raise AuthenticationFailed("Votre session a expiré. Reconnectez-vous.")
        return user, jeton


def adresse_appelant(request) -> str:
    """Derrière le tunnel, l'adresse réelle est celle qu'il ajoute ; l'en-tête saisi par l'appelant ne compte pas."""
    if request is None:
        return ""
    transmise = request.META.get("HTTP_CF_CONNECTING_IP") or request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[-1]
    return (transmise.strip() or request.META.get("REMOTE_ADDR") or "")[:45]


def connexion_bloquee(matricule: str, request=None) -> bool:
    from .models import EchecConnexion

    recents = EchecConnexion.objects.filter(le__gte=timezone.now() - FENETRE)
    if recents.filter(matricule=matricule.lower()[:150]).count() >= ESSAIS_PAR_COMPTE:
        return True
    adresse = adresse_appelant(request)
    return bool(adresse) and recents.filter(adresse=adresse).count() >= ESSAIS_PAR_ADRESSE


class ConnexionLimitee(BaseBackend):
    """Placé avant le contrôle du mot de passe : il arrête tout, écran d'administration compris."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username and connexion_bloquee(str(username), request):
            raise PermissionDenied
        return None


@receiver(user_login_failed)
def _noter_echec(sender, credentials, request=None, **kwargs):
    from .models import EchecConnexion

    matricule = str(credentials.get("username") or "")
    # Un essai refusé par le blocage ne le prolonge pas.
    if not matricule or connexion_bloquee(matricule, request):
        return
    EchecConnexion.objects.filter(le__lt=timezone.now() - timedelta(days=1)).delete()
    EchecConnexion.objects.create(matricule=matricule.lower()[:150], adresse=adresse_appelant(request))


@receiver(user_logged_in)
def _oublier_echecs(sender, request, user, **kwargs):
    from .models import EchecConnexion

    EchecConnexion.objects.filter(matricule=user.username.lower()).delete()


class AuteurPdfMiddleware:
    """Oublie le compte à la fin de la requête, pour ne pas le prêter à la suivante."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            return self.get_response(request)
        finally:
            oublier_auteur()
