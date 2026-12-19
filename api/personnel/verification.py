"""Vérification publique d'un état de dossier.

Trois garde-fous :
- le QR code porte un jeton signé qui désigne une ligne du registre `EtatEdite` ;
- chaque état est inscrit au registre avec l'empreinte de son contenu, et peut être révoqué ;
- la page publique est limitée en fréquence, et les essais ratés bloquent plus vite.
"""

import hashlib
import json

from django.conf import settings
from django.core import signing
from django.core.cache import cache
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle

from .models import Agent, EtatEdite

SEL = "sigrh.verification.dossier"
CADENCE = "30/minute"
ECHECS_MAX = 10
ECHECS_FENETRE_S = 600


def reference_dossier(agent: Agent) -> str:
    return f"DOS-{agent.matricule}"


def empreinte_dossier(agent: Agent) -> str:
    """SHA-256 du contenu du dossier tel qu'il figure sur l'état : identité, situation, parcours, actes, congés, formations, pièces."""
    from .present import situation_administrative

    contenu = {
        "identite": [agent.matricule, agent.nom, agent.prenoms, str(agent.date_naissance or ""), agent.grade, agent.echelon, agent.situation],
        "situation": [[ligne["libelle"], str(ligne["valeur"])] for ligne in situation_administrative(agent)],
        "parcours": [[str(e.date_effet), e.intitule, e.type] for e in agent.parcours.all()],
        "actes": [[a.reference, a.nature, str(a.date_effet), a.statut] for a in agent.actes.all()],
        "absences": [[str(a.debut), str(a.fin), a.jours, a.nature, a.statut] for a in agent.absences.all()],
        "formations": [[f.intitule, f.organisme, str(f.debut), f.statut] for f in agent.formations.all()],
        "pieces": [[p.intitule, p.categorie, bool(p.verifiee)] for p in agent.pieces.all()],
    }
    canonique = json.dumps(contenu, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonique.encode("utf-8")).hexdigest()


def enregistrer_etat(agent: Agent, user) -> EtatEdite:
    """Inscrit l'état qui va être remis au registre ; le jeton du QR code désigne cette ligne."""
    etat = EtatEdite.objects.create(
        reference=reference_dossier(agent),
        matricule=agent.matricule,
        edite_par=user if getattr(user, "is_authenticated", False) else None,
        empreinte=empreinte_dossier(agent),
    )
    etat.jeton = signing.dumps({"id": str(etat.pk)}, salt=SEL, compress=True)
    return etat


def url_verification(request, jeton: str) -> str:
    """Adresse publique du site, jamais lue dans la requête : le worker Celery la rejoue avec un hôte factice."""
    base = getattr(settings, "SIGRH_URL_PUBLIQUE", "")
    if not base:
        origines = [origine for origine in settings.SPA_ORIGINS if origine.startswith("https://")] or list(settings.SPA_ORIGINS)
        base = origines[0] if origines else ""
    return f"{base.rstrip('/')}/sigrh/verification/{jeton}"


def _initiales(agent: Agent | None) -> str:
    if agent is None:
        return ""
    parties = [agent.nom[:1], *(mot[:1] for mot in (agent.prenoms or "").split())]
    return ". ".join(part.upper() for part in parties if part) + "."


def _adresse(request) -> str:
    """Derrière Cloudflare, l'adresse du visiteur est dans CF-Connecting-IP."""
    return request.META.get("HTTP_CF_CONNECTING_IP") or request.META.get("REMOTE_ADDR", "") or "?"


class LimiteVerification(SimpleRateThrottle):
    """Un plafond par visiteur, pour que la page ne serve pas à tester des jetons en rafale."""

    scope = "verification"

    def get_rate(self):
        return CADENCE

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": _adresse(request)}


def _cle_echecs(request) -> str:
    return f"verification-echecs:{_adresse(request)}"


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([LimiteVerification])
def verifier_dossier(request, jeton: str):
    """Sans authentification : authentique, révoqué ou non reconnu. Le contenu du dossier n'est jamais exposé."""
    cle = _cle_echecs(request)
    if (cache.get(cle) or 0) >= ECHECS_MAX:
        return Response({"detail": "Trop de codes invalides. Réessayez dans quelques minutes."}, status=429)

    def inconnu():
        cache.add(cle, 0, ECHECS_FENETRE_S)
        try:
            cache.incr(cle)
        except ValueError:
            cache.set(cle, 1, ECHECS_FENETRE_S)
        return Response({"authentique": False, "detail": "Ce code ne correspond à aucun état délivré par le SIGRH."})

    try:
        contenu = signing.loads(jeton, salt=SEL)
        etat = EtatEdite.objects.filter(pk=contenu["id"]).first()
    except (signing.BadSignature, KeyError, ValueError, TypeError):
        return inconnu()
    if etat is None:
        return inconnu()

    agent = Agent.objects.filter(matricule=etat.matricule).first()
    reponse = {
        "authentique": etat.revoque_le is None,
        "revoque": etat.revoque_le is not None,
        "reference": etat.reference,
        "edition": timezone.localtime(etat.edite_le).date().isoformat(),
        "agent": _initiales(agent),
        "empreinte": etat.empreinte[:12].upper(),
    }
    if etat.revoque_le:
        reponse["revoque_le"] = timezone.localtime(etat.revoque_le).date().isoformat()
        reponse["detail"] = "Cet état a été révoqué : il ne doit plus être utilisé."
    else:
        # Information, pas invalidation : le dossier a pu évoluer légitimement depuis l'édition.
        reponse["contenu_inchange"] = agent is not None and empreinte_dossier(agent) == etat.empreinte
    return Response(reponse)


def _gestionnaire(request, agent: Agent) -> bool:
    from .parcours import peut_gerer_carriere

    return peut_gerer_carriere(request.user, agent)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def etats_edites(request, matricule: str):
    """États remis pour cet agent, du plus récent au plus ancien (gestionnaire du dossier)."""
    agent = get_object_or_404(Agent, matricule=matricule)
    if not _gestionnaire(request, agent):
        return Response({"detail": "Réservé au gestionnaire du dossier."}, status=403)
    return Response([
        {
            "id": str(etat.pk),
            "reference": etat.reference,
            "edite_le": etat.edite_le.isoformat(),
            "edite_par": (etat.edite_par.get_full_name() or etat.edite_par.username) if etat.edite_par else "",
            "empreinte": etat.empreinte[:12].upper(),
            "revoque_le": etat.revoque_le.isoformat() if etat.revoque_le else None,
            "motif": etat.motif,
        }
        for etat in EtatEdite.objects.filter(matricule=agent.matricule).select_related("edite_par")[:50]
    ])


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def revoquer_etat(request, matricule: str, identifiant):
    """Révoque un état remis : la vérification publique affichera « révoqué »."""
    agent = get_object_or_404(Agent, matricule=matricule)
    if not _gestionnaire(request, agent):
        return Response({"detail": "Réservé au gestionnaire du dossier."}, status=403)
    etat = get_object_or_404(EtatEdite, pk=identifiant, matricule=agent.matricule)
    if etat.revoque_le is None:
        etat.revoque_le = timezone.now()
        etat.revoque_par = request.user
        etat.motif = str(request.data.get("motif") or "").strip()[:240]
        etat.save(update_fields=["revoque_le", "revoque_par", "motif"])
    return Response({"id": str(etat.pk), "revoque_le": etat.revoque_le.isoformat()})
