"""Parcours de l'acte de congé, une fois les visas obtenus : il se suit sur le papier comme dans l'application.

Les visas en ligne (N+1, puis RH ou sous-directeur du personnel) préviennent la hiérarchie et recueillent son accord. L'acte
original, lui, n'a qu'une signature, apposée physiquement par le DRH, ou par le DAAF qui assume son intérim. Il passe de main
en main : chaque remise est confirmée par celui qui la reçoit (« reçu » ou pas).

    secrétaire RH : rédige et imprime, puis dépose chez la secrétaire du signataire
    secrétaire du DRH ou du DAAF : confirme la réception, puis la signature (le congé est alors décompté), puis remet au courrier
    service courrier : confirme la réception, date et scanne pour l'archivage, puis remet l'acte à l'agent

Chaque étape est une ligne de la chaîne de la demande (`VisaDemande`), hors visas : l'agent les voit comme les autres.
"""

import mimetypes
from pathlib import Path

from django.contrib.auth.models import User
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Demande, Notification, VisaDemande
from .roles import ROLE_COURRIER, ROLE_SECRETAIRE

STRUCTURE_RH = "sous-direction-du-personnel"
STRUCTURE_DRH = "drh"
STRUCTURE_DAAF = "cabinet-du-daaf"
EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
TAILLE_MAX = 10 * 1024 * 1024

RH, SIGNATAIRE, COURRIER = "rh", "signataire", "courrier"
LIBELLE_ACTEUR = {
    RH: "Secrétariat RH",
    SIGNATAIRE: "Secrétariat du DRH ou du DAAF",
    COURRIER: "Service courrier",
}
# (code, libellé de la ligne de la chaîne, qui agit)
ETAPES = [
    ("redige", "Acte rédigé et imprimé", RH),
    ("depose", "Acte déposé chez la secrétaire du signataire", RH),
    ("recu", "Acte reçu par la secrétaire du signataire", SIGNATAIRE),
    ("signe", "Acte signé", SIGNATAIRE),
    ("transmis", "Acte remis au service courrier", SIGNATAIRE),
    ("courrier", "Acte reçu par le service courrier", COURRIER),
    ("archive", "Acte daté et scanné", COURRIER),
    ("remis", "Acte remis à l'agent", COURRIER),
]
LIBELLES = {libelle: (code, acteur) for code, libelle, acteur in ETAPES}
INSTANCES = frozenset(LIBELLES)
# Texte d'action du bouton, pour celui qui doit confirmer l'étape.
ACTIONS = {
    "redige": "Marquer rédigé et imprimé",
    "depose": "Marquer déposé chez la secrétaire du signataire",
    "recu": "Confirmer la réception",
    "signe": "Confirmer la signature",
    "transmis": "Marquer remis au service courrier",
    "courrier": "Confirmer la réception",
    "archive": "Dater, scanner et verser l'acte",
    "remis": "Marquer remis à l'agent",
}
A_REDIGER = ("Validée : acte à rédiger", "Secrétariat RH : rédaction et impression")
# Le même parcours papier sert les congés et les actes RH sans période (attestations…), une fois le visa RH obtenu.
CATEGORIES_PARCOURS = ("conge", "acte")


def _mot(demande: Demande) -> str:
    return "congé" if demande.categorie == "conge" else "acte"


def _profil(user):
    return getattr(user, "profil", None)


def _administrateur(user) -> bool:
    profil = _profil(user)
    return bool(profil and profil.administrateur)


def _drh_nomme() -> bool:
    from .planification import _titulaires_drh

    return bool(_titulaires_drh())


def structure_signataire() -> str:
    """Le DRH nommé signe lui-même ; tant qu'il n'est pas nommé, le DAAF qui assume son intérim."""
    return STRUCTURE_DRH if _drh_nomme() else STRUCTURE_DAAF


def _signataires() -> list[User]:
    """Le DRH nommé, sinon l'intérimaire du DRH désigné sur son compte. Rien n'est déduit : sans l'un ni l'autre, personne ne signe."""
    from .planification import _interimaires_drh, _titulaires_drh

    return _titulaires_drh() or _interimaires_drh()


def _secretaire_de(profil, comptes: list[User]) -> bool:
    """Une secrétaire sert ceux dont elle relève : son supérieur est l'un d'eux, ou elle est dans leur structure."""
    structures = {compte.profil.structure_id for compte in comptes if compte.profil.structure_id}
    return profil.superieur_id in {compte.id for compte in comptes} or (profil.structure_id is not None and profil.structure_id in structures)


def acteurs_de(user) -> set[str]:
    """Les rôles que tient le compte dans le parcours de l'acte. Les secrétaires de celui qui tient le rôle de la DRH (le DRH,
    le sous-directeur délégué, ou le DAAF qui l'a gardé) tiennent le secrétariat RH ; celles du signataire (DRH, ou DAAF) tiennent le
    secrétariat du signataire : le DAAF qui garde le rôle a donc des secrétaires qui jouent les deux. Aucun nom de structure n'y entre."""
    from .demande_acte import comptes_visa_rh

    profil = _profil(user)
    if profil is None:
        return set()
    if profil.administrateur:
        return {RH, SIGNATAIRE, COURRIER}
    if profil.role == ROLE_COURRIER:
        return {COURRIER}
    if profil.role != ROLE_SECRETAIRE:
        return set()
    trouves = set()
    if _secretaire_de(profil, comptes_visa_rh()):
        trouves.add(RH)
    if _secretaire_de(profil, _signataires()):
        trouves.add(SIGNATAIRE)
    # Comptes créés avant la délégation : la structure de rattachement suffisait.
    if profil.structure_id:
        code = profil.structure.code
        if code == STRUCTURE_RH:
            trouves.add(RH)
        if code == structure_signataire():
            trouves.add(SIGNATAIRE)
    return trouves


def comptes_de(acteur: str) -> list[User]:
    """Les comptes qui tiennent ce rôle (hors administrateur, qui peut tout faire sans être prévenu)."""
    if acteur == COURRIER:
        return list(User.objects.filter(is_active=True, profil__role=ROLE_COURRIER).select_related("profil"))
    secretaires = User.objects.filter(is_active=True, profil__role=ROLE_SECRETAIRE).select_related("profil", "profil__structure")
    return [compte for compte in secretaires if acteur in acteurs_de(compte)]


def lignes(demande: Demande) -> list[VisaDemande]:
    return sorted((visa for visa in demande.visas.all() if visa.instance in INSTANCES), key=lambda visa: visa.ordre)


def a_un_parcours(demande: Demande) -> bool:
    """Les demandes de congé ouvertes avant ce parcours restent sur l'ancien : elles n'ont pas ces lignes."""
    return any(visa.instance in INSTANCES for visa in demande.visas.all())


def creer(demande: Demande, apres: int) -> None:
    """Ajoute les lignes de l'acte à la chaîne d'une demande de congé, après le dernier visa."""
    VisaDemande.objects.bulk_create(
        [
            VisaDemande(demande=demande, ordre=apres + rang, instance=libelle, fonction=LIBELLE_ACTEUR[acteur], avis="En attente")
            for rang, (_code, libelle, acteur) in enumerate(ETAPES, start=1)
        ]
    )


def prochaine(demande: Demande) -> VisaDemande | None:
    """La première étape de l'acte qui reste à confirmer ; rien tant que les visas ne sont pas tous obtenus."""
    from .demande_acte import etape_courante

    if etape_courante(demande) is not None:
        return None
    return next((visa for visa in lignes(demande) if visa.avis == "En attente"), None)


def _notifier(compte: User, titre: str, message: str) -> None:
    Notification.objects.create(
        destinataire=compte, categorie="demande", titre=titre, message=message[:280],
        lien="/app/courrier" if compte.profil.role == ROLE_COURRIER else "/app/secretariat", creee_le=timezone.now(),
    )


def _prevenir_acteur(demande: Demande, acteur: str, titre: str) -> None:
    for compte in comptes_de(acteur):
        _notifier(compte, titre, f"{demande.agent.nom_complet} · {demande.nature}.")


def _situer(demande: Demande, suivante: VisaDemande | None) -> None:
    """Dit où en est l'acte sur la fiche de la demande, sans toucher à « Clôturée : congé accordé » une fois la signature donnée."""
    if suivante is None:
        demande.responsable = "Acte remis à l'agent"
    else:
        demande.responsable = f"{suivante.fonction} : {suivante.instance.lower()}"[:140]
    champs = ["responsable"]
    if not demande.etape.startswith("Clôturée"):
        demande.etape = f"Validée : {suivante.instance.lower()}"[:140] if suivante else demande.etape
        champs.append("etape")
    demande.save(update_fields=champs)


def demarrer(demande: Demande) -> None:
    """Dernier visa obtenu : l'acte passe au secrétariat RH, et l'agent en est informé."""
    demande.etape, demande.responsable = A_REDIGER
    demande.echeance = "Acte en préparation"
    demande.save(update_fields=["etape", "responsable", "echeance"])
    _prevenir_acteur(demande, RH, "Acte de congé à rédiger et à imprimer" if demande.categorie == "conge" else "Acte à rédiger et à imprimer")
    compte = User.objects.filter(username=demande.agent.matricule, is_active=True).select_related("profil").first()
    if compte is not None:
        Notification.objects.create(
            destinataire=compte, categorie="demande",
            titre="Votre demande de congé est validée par la hiérarchie" if demande.categorie == "conge" else "Votre demande est validée par les RH",
            message=f"{demande.nature} : l'acte est en préparation, vous suivez chaque étape dans votre profil."[:280],
            lien="/app/agents", creee_le=timezone.now(),
        )


def peut_agir(user, visa: VisaDemande) -> bool:
    if LIBELLES[visa.instance][1] not in acteurs_de(user):
        return False
    # La réception revient à la secrétaire chez qui l'acte a été déposé, quand celle qui l'a déposé l'a désignée.
    if LIBELLES[visa.instance][0] == "recu" and visa.destinataire_id and not _administrateur(user):
        return visa.destinataire_id == user.id
    return True


def destinataires() -> list[dict]:
    """Les secrétaires du signataire, parmi lesquelles celle qui dépose l'acte choisit."""
    return [{"matricule": compte.username, "nom": compte.get_full_name() or compte.username} for compte in comptes_de(SIGNATAIRE)]


def avancer(demande: Demande, user, fichier=None, destinataire: str = "") -> str | None:
    """Confirme l'étape en cours. Retourne un message d'erreur, ou None."""
    from .demande_acte import _accorder_conge, _clore_acte

    visa = prochaine(demande)
    if visa is None:
        return "Cette demande n'attend plus d'étape de l'acte."
    code, acteur = LIBELLES[visa.instance]
    if acteur not in acteurs_de(user):
        return f"Cette étape revient au {LIBELLE_ACTEUR[acteur].lower()}."
    choisie = None
    if code == "depose":
        choisie = next((compte for compte in comptes_de(SIGNATAIRE) if compte.username == destinataire), None)
        if choisie is None:
            return "Choisissez la secrétaire chez qui vous avez déposé l'acte."
    if code == "recu" and visa.destinataire_id and not _administrateur(user) and visa.destinataire_id != user.id:
        return f"Cette étape revient à {visa.destinataire.get_full_name() or visa.destinataire.username}, chez qui l'acte a été déposé."
    if code == "archive":
        if fichier is None:
            return "Joignez l'acte signé, daté et scanné."
        if Path(fichier.name).suffix.lower() not in EXTENSIONS:
            return "L'acte scanné doit être un PDF ou une image (PNG, JPG, WEBP)."
        if fichier.size > TAILLE_MAX:
            return "L'acte scanné dépasse 10 Mo."
    aujourd_hui = timezone.localdate()
    nom = user.get_full_name() or user.username
    fonction = getattr(_profil(user), "fonction", "") or LIBELLE_ACTEUR[acteur]
    with transaction.atomic():
        visa.avis, visa.titulaire, visa.fonction, visa.date, visa.fait_le = "Fait", nom, fonction, aujourd_hui, timezone.now()
        visa.save(update_fields=["avis", "titulaire", "fonction", "date", "fait_le"])
        if code == "depose":
            VisaDemande.objects.filter(demande=demande, instance=ETAPES_PAR_CODE["recu"]).update(destinataire=choisie)
        if code == "signe":
            # Le congé est décompté quand la secrétaire du signataire confirme la signature, pas avant.
            if demande.categorie == "conge":
                _accorder_conge(demande, aujourd_hui)
            else:
                _clore_acte(demande, aujourd_hui)
            demande.save(update_fields=["etape", "responsable", "echeance"])
        if code == "archive":
            if demande.document_signe:
                demande.document_signe.delete(save=False)
            demande.document_signe = fichier
            demande.signe_le, demande.signe_par = aujourd_hui, nom
            demande.save(update_fields=["document_signe", "signe_le", "signe_par"])
        suivante = prochaine(Demande.objects.prefetch_related("visas").get(pk=demande.pk))
        demande.refresh_from_db()
        _situer(demande, suivante)
        if code == "remis":
            demande.echeance = "Terminée"
            demande.save(update_fields=["echeance"])
    _suites(demande, code, suivante, choisie)
    return None


# Une étape confirmée par erreur se reprend tant que la suivante n'est pas faite, et avant la signature (qui décompte le congé).
REPRISES = ("redige", "depose", "recu")


def _derniere_faite(demande: Demande) -> VisaDemande | None:
    return next((visa for visa in reversed(lignes(demande)) if visa.avis == "Fait"), None)


def peut_reprendre(demande: Demande, user) -> bool:
    visa = _derniere_faite(demande)
    if visa is None or demande.etape.startswith("Clôturée"):
        return False
    code, acteur = LIBELLES[visa.instance]
    return code in REPRISES and acteur in acteurs_de(user)


def reprendre(demande: Demande, user) -> str | None:
    """Rouvre la dernière étape confirmée, par celui à qui elle revient. Retourne un message d'erreur, ou None."""
    visa = _derniere_faite(demande)
    if visa is None or not peut_reprendre(demande, user):
        return "Aucune étape ne peut être reprise : la suivante est déjà faite, ou elle ne vous revient pas."
    code, acteur = LIBELLES[visa.instance]
    with transaction.atomic():
        visa.avis, visa.titulaire, visa.fonction, visa.date, visa.fait_le = "En attente", "", LIBELLE_ACTEUR[acteur], None, None
        visa.save(update_fields=["avis", "titulaire", "fonction", "date", "fait_le"])
        if code == "depose":
            VisaDemande.objects.filter(demande=demande, instance=ETAPES_PAR_CODE["recu"]).update(destinataire=None)
        demande.refresh_from_db()
        _situer(demande, visa)
    return None


def _suites(demande: Demande, code: str, suivante: VisaDemande | None, choisie: User | None = None) -> None:
    """Prévient celui qui reçoit l'acte, et l'agent aux moments qui le concernent."""
    if suivante is not None:
        acteur = LIBELLES[suivante.instance][1]
        if code == "depose" and choisie is not None:
            _notifier(choisie, f"Acte de {_mot(demande)} déposé chez vous", f"{demande.agent.nom_complet} · {demande.nature}.")
        elif acteur != LIBELLES[ETAPES_PAR_CODE[code]][1]:
            _prevenir_acteur(demande, acteur, f"Acte de {_mot(demande)} à recevoir" if code in {"depose", "transmis"} else f"Acte de {_mot(demande)} à traiter")
    compte = User.objects.filter(username=demande.agent.matricule, is_active=True).first()
    if compte is None:
        return
    messages = {
        "signe": (
            ("Votre congé est accordé" if demande.categorie == "conge" else "Votre acte est signé"),
            f"{demande.nature} : l'acte est signé. Il vous sera remis par le service courrier.",
        ),
        "remis": (f"Votre acte de {_mot(demande)} vous est remis" if demande.categorie == "conge" else "Votre acte vous est remis", f"{demande.nature} : le service courrier vous a remis l'acte."),
    }
    if code in messages:
        titre, texte = messages[code]
        Notification.objects.create(destinataire=compte, categorie="demande", titre=titre, message=texte[:280], lien="/app/agents", creee_le=timezone.now())


ETAPES_PAR_CODE = {code: libelle for code, libelle, _acteur in ETAPES}


def _acteur_affiche(visa: VisaDemande) -> str:
    if LIBELLES[visa.instance][0] == "recu" and visa.destinataire_id:
        return visa.destinataire.get_full_name() or visa.destinataire.username
    return LIBELLE_ACTEUR[LIBELLES[visa.instance][1]]


def _ligne(demande: Demande, user) -> dict:
    from .present import _chaine_demande

    suivante = prochaine(demande)
    visas = lignes(demande)
    return {
        "reference": demande.reference,
        "agent": {"matricule": demande.agent.matricule, "nom_complet": demande.agent.nom_complet, "structure": demande.agent.structure},
        "nature": demande.nature,
        "debut": demande.debut.isoformat() if demande.debut else "",
        "fin": demande.fin.isoformat() if demande.fin else "",
        "etape": demande.etape,
        "etapes": [
            {
                "code": LIBELLES[visa.instance][0],
                "libelle": visa.instance,
                "acteur": _acteur_affiche(visa),
                "fait": visa.avis == "Fait",
                "par": visa.titulaire,
                "le": visa.date.isoformat() if visa.date else "",
            }
            for visa in visas
        ],
        "prochaine": (
            {"code": LIBELLES[suivante.instance][0], "libelle": suivante.instance, "action": ACTIONS[LIBELLES[suivante.instance][0]], "acteur": _acteur_affiche(suivante)}
            if suivante else None
        ),
        "a_moi": bool(suivante and peut_agir(user, suivante)),
        "peut_reprendre": peut_reprendre(demande, user),
        "destinataires": destinataires() if suivante and LIBELLES[suivante.instance][0] == "depose" else [],
        "avec_scan": bool(suivante and LIBELLES[suivante.instance][0] == "archive"),
        "document": bool(demande.document_signe),
        "termine": suivante is None and bool(visas) and all(visa.avis == "Fait" for visa in visas),
        "circuit": _chaine_demande(demande),
    }


def demandes_pour(user) -> list[Demande]:
    """Les congés dont l'acte est en circulation, pour celui qui tient un rôle dans le parcours."""
    roles = acteurs_de(user)
    if not roles:
        return []
    demandes = (
        Demande.objects.filter(categorie__in=CATEGORIES_PARCOURS, visas__instance__in=INSTANCES)
        .select_related("agent").prefetch_related("visas").distinct().order_by("-depose_le", "-id")[:300]
    )
    resultat = []
    for demande in demandes:
        if prochaine(demande) is None and not all(visa.avis == "Fait" for visa in lignes(demande)):
            continue  # encore dans les visas en ligne
        resultat.append(demande)
    return resultat


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def liste(request):
    if not acteurs_de(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    return Response({"actes": [_ligne(demande, request.user) for demande in demandes_pour(request.user)], "roles": sorted(acteurs_de(request.user))})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def etape(request, reference: str):
    demande = get_object_or_404(Demande.objects.select_related("agent").prefetch_related("visas"), reference=reference, categorie__in=CATEGORIES_PARCOURS)
    if not acteurs_de(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    erreur = avancer(demande, request.user, request.FILES.get("fichier"), str(request.data.get("destinataire", "")).strip())
    if erreur:
        return Response({"detail": erreur}, status=403 if erreur.startswith("Cette étape revient") else 409 if "n'attend plus" in erreur else 400)
    demande = Demande.objects.select_related("agent").prefetch_related("visas").get(pk=demande.pk)
    return Response(_ligne(demande, request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def reprise(request, reference: str):
    demande = get_object_or_404(Demande.objects.select_related("agent").prefetch_related("visas"), reference=reference, categorie__in=CATEGORIES_PARCOURS)
    if not acteurs_de(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    erreur = reprendre(demande, request.user)
    if erreur:
        return Response({"detail": erreur}, status=409)
    demande = Demande.objects.select_related("agent").prefetch_related("visas").get(pk=demande.pk)
    return Response(_ligne(demande, request.user))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def fichier(request, reference: str):
    """L'acte signé scanné : pour l'agent, et pour ceux qui tiennent un rôle dans le parcours."""
    demande = get_object_or_404(Demande.objects.select_related("agent"), reference=reference, categorie__in=CATEGORIES_PARCOURS)
    from django.http import FileResponse

    if request.user.username != demande.agent.matricule and not acteurs_de(request.user):
        return Response({"detail": "Ce document ne vous est pas destiné."}, status=403)
    if not demande.document_signe:
        return Response({"detail": "L'acte scanné n'est pas encore versé."}, status=409)
    nom = f"{demande.reference}-signe{Path(demande.document_signe.name).suffix.lower()}"
    reponse = FileResponse(demande.document_signe.open("rb"), content_type=mimetypes.guess_type(nom)[0] or "application/octet-stream")
    reponse["Content-Disposition"] = f'attachment; filename="{nom}"'
    return reponse

