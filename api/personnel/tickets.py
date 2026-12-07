"""Tickets DSI : la demande d'assistance déposée depuis la page d'accueil, et son traitement par l'administrateur.

Le dépôt est public : celui qui n'arrive pas à se connecter ne peut pas être exigé connecté. Il est donc borné (un plafond par adresse
et par heure, un champ piège que seuls les robots remplissent) et il demande de quoi recontacter le demandeur. L'administrateur,
seul à voir la file, prend le ticket en charge, le résout et laisse une réponse ; l'auteur, s'il était connecté, en est notifié.
"""

from django.contrib.auth.models import User
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle

from .models import Notification, Profil, TicketDsi
from .utilisateurs import est_administrateur

S = TicketDsi.Statut
CATEGORIES = {item.value: item.label for item in TicketDsi.Categorie}
STATUTS = {item.value: item.label for item in S}
ORDRE_STATUT = {S.OUVERT: 0, S.EN_COURS: 1, S.RESOLU: 2}
PLAFOND = "20/hour"
LIEN_FILE = "/app/tickets-dsi"


class LimiteDepot(SimpleRateThrottle):
    """Un plafond par adresse, pour qu'un robot ne noie pas la file. Large : un service entier peut partager la même adresse."""

    scope = "tickets_dsi"

    def get_rate(self):
        return PLAFOND

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


def _texte(valeur, maximum: int) -> str:
    return str(valeur or "").strip()[:maximum]


def _reference() -> str:
    annee = timezone.localdate().year
    nombre = TicketDsi.objects.filter(reference__startswith=f"TKT-{annee}-").count() + 1
    reference = f"TKT-{annee}-{nombre:04d}"
    while TicketDsi.objects.filter(reference=reference).exists():
        nombre += 1
        reference = f"TKT-{annee}-{nombre:04d}"
    return reference


def _ligne(ticket: TicketDsi) -> dict:
    return {
        "id": ticket.pk,
        "reference": ticket.reference,
        "nom": ticket.nom,
        "matricule": ticket.matricule,
        "courriel": ticket.courriel,
        "telephone": ticket.telephone,
        "categorie": ticket.categorie,
        "categorie_libelle": ticket.get_categorie_display(),
        "objet": ticket.objet,
        "description": ticket.description,
        "statut": ticket.statut,
        "statut_libelle": ticket.get_statut_display(),
        "cree_le": timezone.localtime(ticket.cree_le).isoformat(),
        "resolu_le": timezone.localtime(ticket.resolu_le).isoformat() if ticket.resolu_le else None,
        "reponse": ticket.reponse,
        "traite_par": (ticket.traite_par.get_full_name() or ticket.traite_par.username) if ticket.traite_par else "",
        "connecte": ticket.auteur_id is not None,
    }


def _notifier(destinataire: User, titre: str, message: str, lien: str = "") -> None:
    Notification.objects.create(
        destinataire=destinataire,
        categorie=Notification.Categorie.SYSTEME,
        titre=titre,
        message=message[:280],
        lien=lien,
        creee_le=timezone.now(),
    )


def _lire(corps, connecte: bool) -> tuple[dict | None, Response | None]:
    saisie = {
        "nom": _texte(corps.get("nom"), 160),
        "matricule": _texte(corps.get("matricule"), 150),
        "courriel": _texte(corps.get("courriel"), 160),
        "telephone": _texte(corps.get("telephone"), 40),
        "categorie": _texte(corps.get("categorie"), 20),
        "objet": _texte(corps.get("objet"), 160),
        "description": _texte(corps.get("description"), 3000),
    }
    if not saisie["nom"]:
        return None, Response({"detail": "Indiquez votre nom."}, status=400)
    if saisie["categorie"] not in CATEGORIES:
        return None, Response({"detail": "Choisissez la nature de la difficulté."}, status=400)
    if not saisie["objet"]:
        return None, Response({"detail": "Indiquez l'objet de votre demande."}, status=400)
    if not saisie["description"]:
        return None, Response({"detail": "Décrivez la difficulté rencontrée."}, status=400)
    if saisie["courriel"] and ("@" not in saisie["courriel"] or " " in saisie["courriel"]):
        return None, Response({"detail": "Ce courriel n'est pas valide."}, status=400)
    if not connecte and not saisie["courriel"] and not saisie["telephone"]:
        return None, Response({"detail": "Indiquez un courriel ou un téléphone, pour que la DSI puisse vous répondre."}, status=400)
    return saisie, None


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([LimiteDepot])
def deposer(request):
    """Ouvre un ticket. Sans connexion, le contact est obligatoire ; connecté, le compte suffit pour répondre."""
    utilisateur = request.user if getattr(request.user, "pk", None) else None
    # Le champ piège est invisible pour une personne : rempli, c'est un robot, et on fait comme si de rien n'était.
    if _texte(request.data.get("site_web"), 40):
        return Response({"reference": "", "statut_libelle": STATUTS[S.OUVERT]}, status=201)
    saisie, erreur = _lire(request.data, utilisateur is not None)
    if erreur:
        return erreur
    with transaction.atomic():
        ticket = TicketDsi.objects.create(reference=_reference(), auteur=utilisateur, **saisie)
        for profil in Profil.objects.filter(administrateur=True).select_related("user"):
            _notifier(profil.user, "Nouveau ticket DSI", f"{ticket.reference} — {ticket.nom} : {ticket.objet}", LIEN_FILE)
    return Response({"reference": ticket.reference, "statut_libelle": ticket.get_statut_display()}, status=201)


def _refus(user) -> Response | None:
    if not est_administrateur(user):
        return Response({"detail": "Les tickets DSI sont réservés à l'administrateur."}, status=403)
    return None


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def file_tickets(request):
    """La file de l'administrateur : les tickets à traiter d'abord (les plus anciens en tête), puis les résolus."""
    refus = _refus(request.user)
    if refus:
        return refus
    tickets = list(TicketDsi.objects.select_related("traite_par"))
    a_traiter = sorted((t for t in tickets if t.statut != S.RESOLU), key=lambda t: (ORDRE_STATUT[t.statut], t.cree_le))
    resolus = sorted((t for t in tickets if t.statut == S.RESOLU), key=lambda t: t.cree_le, reverse=True)
    tickets = a_traiter + resolus
    return Response(
        {
            "statuts": [{"code": code, "libelle": libelle} for code, libelle in STATUTS.items()],
            "ouverts": sum(1 for t in tickets if t.statut == S.OUVERT),
            "en_cours": sum(1 for t in tickets if t.statut == S.EN_COURS),
            "resolus": sum(1 for t in tickets if t.statut == S.RESOLU),
            "tickets": [_ligne(t) for t in tickets],
        }
    )


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def traiter(request, pk: int):
    """Change le statut d'un ticket et/ou laisse une réponse. Résolu, il prévient son auteur quand celui-ci était connecté."""
    refus = _refus(request.user)
    if refus:
        return refus
    ticket = get_object_or_404(TicketDsi, pk=pk)
    statut = _texte(request.data.get("statut"), 20) or ticket.statut
    if statut not in STATUTS:
        return Response({"detail": "Statut inconnu."}, status=400)
    reponse = ticket.reponse if "reponse" not in request.data else _texte(request.data.get("reponse"), 2000)
    if statut == ticket.statut and reponse == ticket.reponse:
        return Response({"detail": "Rien à modifier."}, status=400)
    vient_d_etre_resolu = statut == S.RESOLU and ticket.statut != S.RESOLU
    ticket.statut = statut
    ticket.reponse = reponse
    ticket.traite_par = request.user
    ticket.resolu_le = (ticket.resolu_le or timezone.now()) if statut == S.RESOLU else None
    ticket.save()
    if vient_d_etre_resolu and ticket.auteur_id:
        suite = f" {reponse}" if reponse else ""
        _notifier(ticket.auteur, "Votre demande à la DSI est résolue", f"{ticket.reference} — {ticket.objet}.{suite}")
    return Response(_ligne(ticket))
