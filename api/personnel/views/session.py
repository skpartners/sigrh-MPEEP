"""Santé du service, accueil public, connexion et compte de l'utilisateur."""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from ..models import (
    EchecConnexion,
    Acte,
    Agent,
    EntiteTutelle,
    Profil,
    Notification,
)
from .. import mots_de_passe, sante
from ..authentification import connexion_bloquee, jeton_expire
from ..parametres import identite_ministre, portrait_url
from ..present import (
    acte_row,
)
from .socle import EXERCICE, _me, _snapshot


@api_view(["GET"])
@permission_classes([AllowAny])
def health(_request):
    return Response({"status": "ok", "service": "sigrh-api", "version": settings.VERSION_APPLICATION})


@api_view(["GET"])
@permission_classes([AllowAny])
def health_detail(_request):
    """Contrôle des dépendances (base, cache, antivirus, worker, disque, sauvegarde) pour la supervision : 503 si la base ou le cache sont en panne."""
    global_, composants = sante.etat()
    return Response(
        {"status": global_, "service": "sigrh-api", "version": settings.VERSION_APPLICATION, "composants": composants},
        status=503 if global_ == "ko" else 200,
    )


def _entier(valeur: int) -> str:
    return f"{valeur:_}".replace("_", " ")


def _chiffres_intro() -> list[dict]:
    """Comptes du registre. Pas de taux inventé (dématerialisation, disponibilité)."""
    return [
        {
            "valeur": _entier(Agent.objects.count()),
            "libelle": "Dossiers ouverts",
            "detail": "Agents enregistrés dans le registre",
            "icone": "groups",
        },
        {
            "valeur": _entier(EntiteTutelle.objects.count()),
            "libelle": "Structures du ministère",
            "detail": "Directions, services et cellules",
            "icone": "account_tree",
        },
        {
            "valeur": _entier(Acte.objects.filter(publie=True).count()),
            "libelle": "Actes publiés",
            "detail": "Actes versés au registre",
            "icone": "description",
        },
    ]


@api_view(["GET"])
@permission_classes([AllowAny])
def accueil(_request):
    snap = _snapshot()
    actes = Acte.objects.filter(publie=True).select_related("agent")[:6]
    return Response(
        {
            "exercice": EXERCICE,
            "marque": {
                "sigle": "SIGRH-PORTEFEUILLE",
                "ministere": "Ministère du Portefeuille de l'État et des Entreprises Publiques",
                "devise": "Union - Discipline - Travail",
            },
            "photo_ministre_url": portrait_url(),
            "ministre": identite_ministre(),
            **snap.accueil,
            "piliers": [{cle: valeur for cle, valeur in pilier.items() if cle != "indicateur"} for pilier in snap.accueil.get("piliers", [])],
            "chiffres": _chiffres_intro(),
            "actes_recents": [acte_row(acte) for acte in actes],
        }
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def etat_connexion(_request):
    from ..connexion_admin import assurer_administrateur, connexion_active, detail_ouverture

    assurer_administrateur()
    return Response({"active": connexion_active(), "detail": detail_ouverture()})


# Durée d'une session ouverte avec « Se souvenir de moi ».
JOURS_SE_SOUVENIR = 3


@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    from ..connexion_admin import assurer_administrateur
    from ..import_effectif import MOT_DE_PASSE_INITIAL

    assurer_administrateur()
    matricule = str(request.data.get("matricule") or "").strip()
    password = str(request.data.get("password") or "")
    if connexion_bloquee(matricule, request):
        return Response(
            {"detail": "Trop d'essais manqués. Patientez un quart d'heure, ou voyez un administrateur."},
            status=429,
        )
    user = authenticate(request, username=matricule, password=password)
    if user is None or not hasattr(user, "profil"):
        return Response(
            {"detail": "Matricule ou mot de passe incorrect."},
            status=401,
        )
    EchecConnexion.objects.filter(matricule=user.username.lower()).delete()
    # Seul le mot de passe d'origine (matricule@2026) impose le changement. Un mot de passe choisi par l'agent n'est pas remis en cause.
    if not user.profil.mot_de_passe_a_changer and password == MOT_DE_PASSE_INITIAL.format(matricule=user.username):
        user.profil.mot_de_passe_a_changer = True
        user.profil.save(update_fields=["mot_de_passe_a_changer"])
    for ancien in Token.objects.filter(user=user):
        if jeton_expire(ancien):
            ancien.delete()
    token, _created = Token.objects.get_or_create(user=user)
    if request.data.get("remember") is True:
        # « Se souvenir de moi » : la session dure 3 jours au lieu de la durée ordinaire (la date de création du jeton est avancée d'autant).
        Token.objects.filter(pk=token.pk).update(created=timezone.now() + timedelta(days=JOURS_SE_SOUVENIR) - timedelta(hours=settings.JETON_HEURES))
    return Response({"token": token.key, "user": _me(user, request)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout(request):
    Token.objects.filter(user=request.user).delete()
    return Response({"detail": "Session fermée."})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me(request):
    return Response(_me(request.user, request))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def changer_mot_de_passe(request):
    """Chaque utilisateur change son propre mot de passe, en confirmant l'ancien.

    Le jeton est renouvelé : la session en cours continue avec le nouveau, les autres
    appareils doivent se reconnecter.
    """
    user = request.user
    actuel = str(request.data.get("actuel") or "")
    nouveau = str(request.data.get("nouveau") or "")
    confirmation = str(request.data.get("confirmation") or "")
    if not user.check_password(actuel):
        return Response({"detail": "Le mot de passe actuel est incorrect."}, status=400)
    if not nouveau:
        return Response({"detail": "Saisissez le nouveau mot de passe."}, status=400)
    if nouveau != confirmation:
        return Response({"detail": "La confirmation ne correspond pas au nouveau mot de passe."}, status=400)
    if nouveau == actuel:
        return Response({"detail": "Le nouveau mot de passe doit être différent de l'actuel."}, status=400)
    motif = mots_de_passe.refus(nouveau, user)
    if motif:
        return Response({"detail": motif}, status=400)
    user.set_password(nouveau)
    user.save(update_fields=["password"])
    Profil.objects.filter(user=user).update(mot_de_passe_a_changer=False)
    creation = Token.objects.filter(user=user).values_list("created", flat=True).first()
    Token.objects.filter(user=user).delete()
    token = Token.objects.create(user=user)
    if creation is not None:
        # La session en cours garde sa durée (3 jours si l'agent a coché « Se souvenir de moi »).
        Token.objects.filter(pk=token.pk).update(created=creation)
    Notification.objects.create(
        destinataire=user,
        categorie=Notification.Categorie.SYSTEME,
        titre="Mot de passe modifié",
        message="Votre mot de passe a été changé. Si vous n'êtes pas à l'origine de ce changement, prévenez un administrateur.",
        lien="/app",
        creee_le=timezone.now(),
    )
    return Response({"detail": "Votre mot de passe est modifié.", "token": token.key})


@api_view(["POST", "DELETE"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def deposer_signature(request):
    """Le responsable dépose l'image de sa signature, réutilisée à chaque visa, ou la retire (DELETE)."""
    from pathlib import Path

    if request.method == "DELETE":
        profil = request.user.profil
        if profil.signature:
            profil.signature.delete(save=False)
            profil.signature = ""
            profil.save(update_fields=["signature"])
        return Response(_me(request.user, request))
    fichier = request.FILES.get("fichier")
    if fichier is None:
        return Response({"detail": "Choisissez l'image de votre signature."}, status=400)
    if Path(fichier.name).suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        return Response({"detail": "La signature doit être une image PNG, JPG ou WEBP."}, status=400)
    if fichier.size > 2 * 1024 * 1024:
        return Response({"detail": "L'image de signature dépasse 2 Mo."}, status=400)
    profil = request.user.profil
    if profil.signature:
        profil.signature.delete(save=False)
    profil.signature = fichier
    profil.save(update_fields=["signature"])
    return Response(_me(request.user, request))
