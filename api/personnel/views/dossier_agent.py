"""Dossier de l'agent : profil, enfants, diplômes, pièces, congés, formations et exports."""

import re

from django.db import transaction
from django.utils import timezone
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..taches import en_arriere_plan
from ..models import (
    Acte,
    Agent,
    Demande,
    Evaluation,
)
from .. import consultations
from ..limites import plafond_lourd
from ..hors_ligne import idempotente
from ..hors_ligne_catalogue import CONGE, DOSSIER, FICHIER
from ..hors_ligne_droits import exiger_hors_ligne
from ..utilisateurs import perimetre_matricules
from ..visibilite import dans_le_perimetre
from ..present import (
    agent_detail,
)



ROLES_GESTION_DOSSIER = {"Chef de service", "Sous directeur", "Directeur", "Directeur général"}


def _peut_gerer_dossier(user, agent) -> bool:
    """L'agent gère son propre dossier ; un responsable, ceux de son périmètre ; l'administrateur, tous."""
    if user.username == agent.matricule:
        return True
    profil = getattr(user, "profil", None)
    if profil is None:
        return False
    if profil.administrateur:
        return True
    if profil.role not in ROLES_GESTION_DOSSIER:
        return False
    perimetre = perimetre_matricules(user)
    return perimetre is None or agent.matricule in perimetre


def _refus_dossier():
    return Response({"detail": "Seul l'agent, ou un responsable de son périmètre, peut modifier ce dossier."}, status=403)


def _detail(agent, user) -> dict:
    """Dossier de l'agent, avec le droit de modification de l'utilisateur qui le consulte."""
    from ..demande_acte import nom_superieur
    from ..maj_profil import etat, soumission_agent
    from ..parcours import peut_gerer_carriere

    return {
        **agent_detail(agent),
        "modifiable": _peut_gerer_dossier(user, agent),
        "gere_carriere": peut_gerer_carriere(user, agent),
        "validation_profil": soumission_agent(user, agent),
        "maj_profil": etat(agent, user),
        "superieur_nom": nom_superieur(agent),
    }


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
@exiger_hors_ligne(FICHIER)
@idempotente
def deposer_photo(request, matricule: str):
    """L'agent verse sa photo de profil, choisie ou prise avec l'appareil photo."""
    from pathlib import Path

    agent = get_object_or_404(Agent, matricule=matricule)
    if not _peut_gerer_dossier(request.user, agent):
        return _refus_dossier()
    fichier = request.FILES.get("fichier")
    if fichier is None:
        return Response({"detail": "Choisissez une photo."}, status=400)
    if Path(fichier.name).suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        return Response({"detail": "La photo doit être une image PNG, JPG ou WEBP."}, status=400)
    if fichier.size > 5 * 1024 * 1024:
        return Response({"detail": "La photo dépasse 5 Mo."}, status=400)
    if agent.photo:
        agent.photo.delete(save=False)
    agent.photo = fichier
    agent.save(update_fields=["photo"])
    return Response(_detail(agent, request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
@exiger_hors_ligne(DOSSIER, FICHIER)
@idempotente
def deposer_piece_identite(request, matricule: str):
    """L'agent déclare le type de sa pièce d'identité, son numéro, puis charge le document."""
    from pathlib import Path

    agent = get_object_or_404(Agent, matricule=matricule)
    if not _peut_gerer_dossier(request.user, agent):
        return _refus_dossier()
    types = {code for code, _libelle in Agent._meta.get_field("type_piece_identite").choices}
    type_piece = (request.data.get("type_piece") or "").strip()
    if type_piece not in types:
        return Response({"detail": "Choisissez le type de pièce d'identité."}, status=400)
    numero = (request.data.get("numero") or "").strip()[:40]
    if not numero:
        return Response({"detail": "Renseignez le numéro de la pièce."}, status=400)
    fichier = request.FILES.get("fichier")
    if fichier is None and not agent.piece_identite:
        return Response({"detail": "Chargez le document de la pièce d'identité."}, status=400)
    if fichier is not None:
        if Path(fichier.name).suffix.lower() not in {".pdf", ".png", ".jpg", ".jpeg", ".webp"}:
            return Response({"detail": "Le document doit être un PDF ou une image (PNG, JPG, WEBP)."}, status=400)
        if fichier.size > 5 * 1024 * 1024:
            return Response({"detail": "Le document dépasse 5 Mo."}, status=400)
        if agent.piece_identite:
            agent.piece_identite.delete(save=False)
        agent.piece_identite = fichier
    agent.type_piece_identite = type_piece
    agent.numero_piece_identite = numero
    agent.save(update_fields=["type_piece_identite", "numero_piece_identite", "piece_identite"])
    return Response(_detail(agent, request.user))


CHAMPS_PROFIL_TEXTE = {
    "nom": 80, "prenoms": 120, "nom_jeune_fille": 120, "lieu_naissance": 160,
    "adresse_residence": 240, "ville": 120, "telephone": 40, "telephone_secondaire": 40,
    "contact_urgence_nom": 160, "contact_urgence_telephone": 40,
    "libelle_diplome": 240, "domaine_formation": 160,
    "conjoint_nom": 120, "conjoint_prenoms": 160, "conjoint_telephone": 40,
}


CHAMPS_PROFIL_COURRIEL = {"courriel", "conjoint_courriel"}


CHAMPS_PROFIL_TELEPHONE = {"telephone", "telephone_secondaire", "contact_urgence_telephone", "conjoint_telephone"}


CHAMPS_PROFIL_NOM = {"nom", "prenoms", "nom_jeune_fille", "contact_urgence_nom", "conjoint_nom", "conjoint_prenoms"}


# Numéro ivoirien à 10 chiffres (01, 05, 07 mobiles ; 20 à 27 fixes), indicatif +225 ou 00225 en option.
TELEPHONE_CI = re.compile(r"^(?:\+225|00225)?(?:0[157]|2[0-7])\d{8}$")


NOM_PROPRE = re.compile(r"^[^\W\d_][^\W\d_\s'’.-]*(?:[\s'’.-]+[^\W\d_]+)*[.]?$")


CHAMPS_PROFIL_DATE = {"date_naissance", "date_mariage"}


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
@exiger_hors_ligne(DOSSIER)
@idempotente
def modifier_profil(request, matricule: str):
    """Met à jour les informations personnelles : état civil, coordonnées, parcours académique, conjoint."""
    from datetime import date

    from django.core.exceptions import ValidationError
    from django.core.validators import validate_email

    agent = get_object_or_404(Agent, matricule=matricule)
    if not _peut_gerer_dossier(request.user, agent):
        return _refus_dossier()
    donnees = request.data
    modifies: dict = {}
    for champ, longueur in CHAMPS_PROFIL_TEXTE.items():
        if champ in donnees:
            valeur = str(donnees.get(champ) or "").strip()
            if len(valeur) > longueur:
                return Response({"detail": f"« {champ} » dépasse {longueur} caractères."}, status=400)
            if valeur and champ in CHAMPS_PROFIL_TELEPHONE and not TELEPHONE_CI.match(re.sub(r"[\s.()-]", "", valeur)):
                return Response({"detail": "Un numéro de téléphone n'est pas valide : 10 chiffres ivoiriens attendus, avec ou sans +225."}, status=400)
            if valeur and champ in CHAMPS_PROFIL_NOM and not NOM_PROPRE.match(valeur):
                return Response({"detail": "Un nom ou prénom ne doit contenir que des lettres, espaces, apostrophes et traits d'union."}, status=400)
            modifies[champ] = valeur
    for champ in CHAMPS_PROFIL_COURRIEL:
        if champ in donnees:
            valeur = str(donnees.get(champ) or "").strip()
            if valeur:
                try:
                    validate_email(valeur)
                except ValidationError:
                    return Response({"detail": "Une adresse e-mail n'est pas valide."}, status=400)
            modifies[champ] = valeur
    for champ in CHAMPS_PROFIL_DATE:
        if champ in donnees:
            brut = donnees.get(champ)
            if not brut:
                modifies[champ] = None
                continue
            try:
                jour = date.fromisoformat(str(brut))
            except ValueError:
                return Response({"detail": "Une date n'est pas valide."}, status=400)
            if jour > timezone.localdate():
                return Response({"detail": "Une date ne peut pas être dans le futur."}, status=400)
            modifies[champ] = jour
    for champ, code_champ, vide_permis in (
        ("sexe", "sexe", False),
        ("statut_matrimonial", "statut_matrimonial", True),
        ("niveau_etude", "niveau_etude", True),
    ):
        if champ in donnees:
            valeur = donnees.get(champ) or ""
            codes = {code for code, _l in Agent._meta.get_field(code_champ).choices}
            if valeur == "" and vide_permis:
                modifies[champ] = ""
            elif valeur in codes:
                modifies[champ] = valeur
            else:
                return Response({"detail": f"La valeur de « {champ} » n'est pas valide."}, status=400)
    if ("nom" in modifies and not modifies["nom"]) or ("prenoms" in modifies and not modifies["prenoms"]):
        return Response({"detail": "Le nom et les prénoms sont obligatoires."}, status=400)
    from ..maj_profil import aiguiller

    applique, erreur = aiguiller(request.user, agent, modifies)
    if erreur:
        return Response({"detail": erreur}, status=400)
    corps = _detail(agent, request.user)
    if not applique:
        corps["detail"] = "Modifications soumises à un agent RH."
    return Response(corps)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser, MultiPartParser, FormParser])
@exiger_hors_ligne(DOSSIER, FICHIER)
@idempotente
def ajouter_enfant(request, matricule: str):
    """Déclare un enfant à charge sur le dossier de l'agent."""
    from datetime import date

    from ..models import Enfant
    from ..pieces import verser_acte_naissance_enfant

    agent = get_object_or_404(Agent, matricule=matricule)
    if not _peut_gerer_dossier(request.user, agent):
        return _refus_dossier()
    donnees = request.data
    nom = (donnees.get("nom") or "").strip()[:120]
    prenoms = (donnees.get("prenoms") or "").strip()[:160]
    if not nom or not prenoms:
        return Response({"detail": "Renseignez le nom et les prénoms de l'enfant."}, status=400)
    if not NOM_PROPRE.match(nom) or not NOM_PROPRE.match(prenoms):
        return Response({"detail": "Un nom ou prénom ne doit contenir que des lettres, espaces, apostrophes et traits d'union."}, status=400)
    sexe = donnees.get("sexe")
    if sexe not in {"H", "F"}:
        return Response({"detail": "Précisez le sexe de l'enfant."}, status=400)
    naissance = None
    if donnees.get("date_naissance"):
        try:
            naissance = date.fromisoformat(str(donnees["date_naissance"]))
        except ValueError:
            return Response({"detail": "La date de naissance n'est pas valide."}, status=400)
        if naissance > timezone.localdate():
            return Response({"detail": "La date de naissance ne peut pas être dans le futur."}, status=400)
    fichier = request.FILES.get("fichier")
    if fichier is None:
        return Response({"detail": "Joignez l'acte de naissance de l'enfant."}, status=400)
    with transaction.atomic():
        piece, erreur = verser_acte_naissance_enfant(agent, fichier, f"{prenoms} {nom}"[:80])
        if erreur:
            return Response({"detail": erreur}, status=400)
        Enfant.objects.create(
            agent=agent,
            nom=nom,
            prenoms=prenoms,
            sexe=sexe,
            date_naissance=naissance,
            lieu_naissance=(donnees.get("lieu_naissance") or "").strip()[:160],
            acte_naissance=piece,
        )
    return Response(_detail(agent, request.user), status=201)


def _aligner_diplome_principal(agent: Agent) -> None:
    """Les trois champs du dossier (états, exports) reprennent le diplôme le plus élevé déclaré."""
    from ..models import Diplome

    ordre = [code for code, _libelle in Diplome.NIVEAUX]
    plus_haut = max(agent.diplomes.all(), key=lambda d: ordre.index(d.niveau_etude), default=None)
    agent.niveau_etude = plus_haut.niveau_etude if plus_haut else ""
    agent.libelle_diplome = plus_haut.libelle if plus_haut else ""
    agent.domaine_formation = plus_haut.domaine_formation if plus_haut else ""
    agent.save(update_fields=["niveau_etude", "libelle_diplome", "domaine_formation"])


def _justificatif_diplome(request, agent: Agent, libelle: str):
    """Pièce à rattacher à un diplôme : fichier téléversé ou pièce déjà au coffre. Retourne (pièce, erreur)."""
    from ..pieces import RUBRIQUE_DIPLOMES, verser_justificatif_diplome

    if request.FILES.get("fichier") is not None:
        return verser_justificatif_diplome(agent, request.FILES["fichier"], libelle[:80])
    identifiant = request.data.get("piece_id")
    if identifiant in (None, ""):
        return None, None
    piece = agent.pieces.filter(pk=identifiant if str(identifiant).isdigit() else 0, categorie=RUBRIQUE_DIPLOMES).first()
    if piece is None:
        return None, "Cette pièce n'est pas dans la rubrique des diplômes de l'agent."
    return piece, None


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser, MultiPartParser, FormParser])
@exiger_hors_ligne(DOSSIER, FICHIER)
@idempotente
def ajouter_diplome(request, matricule: str):
    """Ajoute une ligne au parcours académique de l'agent."""
    from ..models import Diplome

    agent = get_object_or_404(Agent, matricule=matricule)
    if not _peut_gerer_dossier(request.user, agent):
        return _refus_dossier()
    donnees = request.data
    niveau = donnees.get("niveau_etude")
    if niveau not in {code for code, _libelle in Diplome.NIVEAUX}:
        return Response({"detail": "Précisez le niveau d'étude."}, status=400)
    libelle = (donnees.get("libelle") or "").strip()[:240]
    with transaction.atomic():
        piece, erreur = _justificatif_diplome(request, agent, libelle or dict(Diplome.NIVEAUX)[niveau])
        if erreur:
            return Response({"detail": erreur}, status=400)
        if piece is None:
            return Response({"detail": "Joignez le diplôme (fichier ou document déjà versé)."}, status=400)
        Diplome.objects.create(
            agent=agent,
            niveau_etude=niveau,
            libelle=libelle,
            domaine_formation=(donnees.get("domaine_formation") or "").strip()[:160],
            piece=piece,
        )
        _aligner_diplome_principal(agent)
    return Response(_detail(agent, request.user), status=201)


@api_view(["POST", "DELETE"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser, MultiPartParser, FormParser])
@exiger_hors_ligne(FICHIER)
@idempotente
def justificatif_diplome(request, matricule: str, pk: int):
    """Rattache (POST) ou détache (DELETE) le justificatif d'une ligne du parcours académique."""
    from ..models import Diplome

    agent = get_object_or_404(Agent, matricule=matricule)
    if not _peut_gerer_dossier(request.user, agent):
        return _refus_dossier()
    diplome = get_object_or_404(Diplome, pk=pk, agent=agent)
    if request.method == "DELETE":
        return Response({"detail": "Le diplôme est obligatoire : joignez un autre fichier pour le remplacer."}, status=400)
    else:
        with transaction.atomic():
            piece, erreur = _justificatif_diplome(request, agent, diplome.libelle or diplome.get_niveau_etude_display())
            if erreur or piece is None:
                return Response({"detail": erreur or "Joignez un fichier ou choisissez une pièce déjà versée."}, status=400)
            diplome.piece = piece
    diplome.save(update_fields=["piece"])
    return Response(_detail(agent, request.user))


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
@exiger_hors_ligne(DOSSIER)
@idempotente
def retirer_diplome(request, matricule: str, pk: int):
    """Retire une ligne du parcours académique."""
    from ..models import Diplome

    agent = get_object_or_404(Agent, matricule=matricule)
    if not _peut_gerer_dossier(request.user, agent):
        return _refus_dossier()
    get_object_or_404(Diplome, pk=pk, agent=agent).delete()
    _aligner_diplome_principal(agent)
    return Response(_detail(agent, request.user))


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
@exiger_hors_ligne(DOSSIER)
@idempotente
def retirer_enfant(request, matricule: str, pk: int):
    """Retire un enfant du dossier de l'agent."""
    from ..models import Enfant

    agent = get_object_or_404(Agent, matricule=matricule)
    if not _peut_gerer_dossier(request.user, agent):
        return _refus_dossier()
    get_object_or_404(Enfant, pk=pk, agent=agent).delete()
    return Response(_detail(agent, request.user))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@en_arriere_plan("Dossier de l'agent (PDF)")
@dans_le_perimetre
def exporter_dossier(request, matricule: str):
    from ..rapports.documents import rendre_dossier

    agent = get_object_or_404(
        Agent.objects.all().prefetch_related(
            "actes",
            "evaluations",
            "absences",
            "formations",
            "prestations",
            "pieces",
            "demandes",
            "visas_dossier",
            "ayants_droit",
            "enfants",
            "diplomes",
            "parcours",
        ),
        matricule=matricule,
    )
    from ..verification import enregistrer_etat, url_verification

    etat = enregistrer_etat(agent, request.user)
    contenu = rendre_dossier(agent, url_verification(request, etat.jeton), etat.empreinte)
    reponse = HttpResponse(contenu, content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="dossier-{agent.matricule}.pdf"'
    return reponse


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@dans_le_perimetre
def bulletin_notations(_request, matricule: str):
    from ..rapports.documents import rendre_notations

    agent = get_object_or_404(Agent.objects.prefetch_related("evaluations"), matricule=matricule)
    if not agent.evaluations.exists():
        return Response({"detail": "Aucune notation n'est versée à ce dossier."}, status=400)
    contenu = rendre_notations(agent)
    reponse = HttpResponse(contenu, content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="notations-{agent.matricule}.pdf"'
    return reponse


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@dans_le_perimetre
def releve_conges(_request, matricule: str):
    from ..rapports.documents import rendre_conges

    agent = get_object_or_404(Agent.objects.prefetch_related("absences"), matricule=matricule)
    contenu = rendre_conges(agent)
    reponse = HttpResponse(contenu, content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="conges-{agent.matricule}.pdf"'
    return reponse


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@dans_le_perimetre
@plafond_lourd
def rapport_social(_request, matricule: str):
    from ..rapports.documents import rendre_social

    agent = get_object_or_404(Agent.objects.prefetch_related("prestations"), matricule=matricule)
    contenu = rendre_social(agent)
    reponse = HttpResponse(contenu, content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="social-{agent.matricule}.pdf"'
    return reponse


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@dans_le_perimetre
def accuser_notation(_request, matricule: str, pk: int):
    """L'agent accuse réception de sa notation : elle passe à « Signée par l'agent »."""
    evaluation = get_object_or_404(Evaluation.objects.select_related("agent"), pk=pk, agent__matricule=matricule)
    if "sign" in evaluation.statut.lower():
        return Response({"detail": "Cette notation est déjà signée par l'agent."}, status=409)
    evaluation.statut = "Signée par l'agent"
    evaluation.save(update_fields=["statut"])
    return Response(agent_detail(evaluation.agent))


def _dossier_personnel(user, matricule: str) -> Agent | None:
    """Le profil du compte connecté, créé à la première ouverture s'il n'a pas encore de dossier."""
    if user.username != matricule or not hasattr(user, "profil"):
        return None
    existant = Agent.objects.filter(matricule=matricule).first()
    if existant is not None:
        return existant
    nom = (user.last_name or matricule)[:80]
    prenoms = (user.first_name or "")[:120]
    initiales = "".join(morceau[:1] for morceau in f"{prenoms} {nom}".split())[:4].upper() or matricule[:4].upper()
    structure = getattr(user.profil.structure, "nom", "") or user.profil.fonction
    return Agent.objects.create(
        matricule=matricule,
        nom=nom,
        prenoms=prenoms,
        initiales=initiales,
        corps="—",
        grade="—",
        echelon="—",
        structure=structure[:240],
        fonction=user.profil.fonction,
    )


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def agent_detail_view(request, matricule: str):
    if not Agent.objects.filter(matricule=matricule).exists():
        _dossier_personnel(request.user, matricule)
    agent = get_object_or_404(
        Agent.objects.all().prefetch_related(
            "actes",
            "evaluations",
            "absences",
            "prestations",
            "formations",
            "pieces",
            "visas_dossier",
            "demandes__visas",
            "demandes__pieces_jointes",
            "maj_profil",
            "situation_sociale",
            "ayants_droit",
        ),
        matricule=matricule,
    )
    matricules = perimetre_matricules(request.user)
    if matricules is not None and agent.matricule not in matricules:
        return Response({"detail": "Ce dossier est hors de votre supervision."}, status=404)
    from ..positions import synchroniser_situation

    synchroniser_situation(agent)
    if request.method == "PATCH":
        from ..informer import informer_situation, instantane_situation
        from ..saisie import enregistrer_situation

        avant = instantane_situation(agent)
        erreur = enregistrer_situation(agent, request.data)
        if erreur:
            return Response({"detail": erreur}, status=400)
        informer_situation(agent, request.user, avant)
    consultations.noter(request, agent.matricule, "fiche")
    return Response(_detail(agent, request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser, MultiPartParser, FormParser])
def inscrire_formation(request, matricule: str):
    from ..inscriptions import inscrire

    agent = get_object_or_404(Agent.objects.all(), matricule=matricule)
    if not _peut_gerer_dossier(request.user, agent):
        return Response({"detail": "Seul l'agent, ou un responsable de son périmètre, peut déposer cette candidature."}, status=403)
    erreur = inscrire(agent, str(request.data.get("code") or ""), request.FILES.get("fichier"))
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(agent_detail(agent), status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
@exiger_hors_ligne(CONGE)
@idempotente
def deposer_conge(request, matricule: str):
    from ..depot_conge import deposer

    agent = get_object_or_404(Agent.objects.all(), matricule=matricule)
    if not _peut_gerer_dossier(request.user, agent):
        return Response({"detail": "Seul l'agent, ou un responsable de son périmètre, peut déposer cette demande."}, status=403)
    erreur = deposer(agent, request.data)
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(_detail(agent, request.user), status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def remettre_droit_conge_a_zero(request, matricule: str, annee: int):
    """Le DRH annule ce qui reste d'un reliquat de congé annuel (exercice antérieur à N-1)."""
    from .. import droits_conges
    from ..planification import _est_drh

    if not _est_drh(request.user):
        return Response({"detail": "Seul le DRH peut annuler un reliquat de congé."}, status=403)
    agent = get_object_or_404(Agent.objects.all(), matricule=matricule)
    if not _peut_gerer_dossier(request.user, agent):
        return _refus_dossier()
    _retires, erreur = droits_conges.remettre_a_zero(agent, annee, request.user.get_full_name() or request.user.username)
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(_detail(agent, request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def valider_inscription(request, reference: str):
    from ..inscriptions import valider_etape

    demande = get_object_or_404(Demande.objects.select_related("agent"), reference=reference)
    # La SD ne transmet pas au DRH une candidature à un module déjà complet.
    from ..formation import verifier_places

    complet = verifier_places(demande)
    if complet:
        return Response({"detail": complet}, status=409)
    motif = str(request.data.get("motif") or "").strip()
    erreur, notifiee = valider_etape(demande, request.user, motif)
    if erreur:
        return Response({"detail": erreur}, status=400)
    demande.refresh_from_db()
    return Response({"reference": demande.reference, "etape": demande.etape, "notifiee": notifiee})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
@exiger_hors_ligne(FICHIER)
@idempotente
def deposer_piece(request, matricule: str):
    from ..pieces import deposer

    agent = get_object_or_404(Agent.objects.all(), matricule=matricule)
    erreur = deposer(
        agent,
        request.FILES.get("fichier"),
        str(request.data.get("intitule") or ""),
        str(request.data.get("categorie") or ""),
    )
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(agent_detail(agent), status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
@exiger_hors_ligne(FICHIER)
@idempotente
def deposer_document(request, matricule: str):
    """Verse une pièce du dossier personnel numérique (état civil, diplômes, actes administratifs)."""
    from ..pieces import deposer_document as verser

    agent = get_object_or_404(Agent.objects.all(), matricule=matricule)
    if not _peut_gerer_dossier(request.user, agent):
        return _refus_dossier()
    erreur = verser(
        agent,
        request.FILES.get("fichier"),
        str(request.data.get("rubrique") or ""),
        str(request.data.get("type_document") or ""),
        str(request.data.get("precision") or ""),
        str(request.data.get("date_expiration") or ""),
    )
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(_detail(agent, request.user), status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
@exiger_hors_ligne(DOSSIER)
@idempotente
def decider_maj_profil(request, matricule: str):
    """Un agent RH valide ou refuse les informations qu'un agent a soumises depuis son espace."""
    from ..maj_profil import decider

    agent = get_object_or_404(Agent, matricule=matricule)
    erreur = decider(request.user, agent, str(request.data.get("sens") or ""), str(request.data.get("motif") or ""))
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(_detail(agent, request.user))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@en_arriere_plan("Archive des pièces du dossier")
@dans_le_perimetre
def archive_pieces(_request, matricule: str):
    from ..pieces import archive

    agent = get_object_or_404(Agent, matricule=matricule)
    if not agent.pieces.exists():
        return Response({"detail": "Ce dossier ne contient aucune pièce à exporter."}, status=400)
    contenu, nom = archive(agent)
    reponse = HttpResponse(contenu, content_type="application/zip")
    reponse["Content-Disposition"] = f'attachment; filename="{nom}"'
    return reponse


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@dans_le_perimetre
def telecharger_acte(_request, matricule: str, pk: int):
    import mimetypes
    from pathlib import Path

    from ..rapports.documents import rendre_acte as rendre

    acte = get_object_or_404(
        Acte.objects.select_related("agent"),
        pk=pk,
        agent__matricule=matricule,
    )
    if acte.scan:
        contenu = acte.scan.read()
        type_mime = mimetypes.guess_type(acte.scan.name)[0] or "application/octet-stream"
        extension = Path(acte.scan.name).suffix or ""
    elif acte.statut == Acte.Statut.VALIDE:
        contenu = rendre(acte)
        type_mime = "application/pdf"
        extension = ".pdf"
    else:
        return Response({"detail": "Cet acte n'a pas encore été mis à disposition par la hiérarchie."}, status=403)
    nom = f"{acte.reference.replace('/', '-')}{extension}"
    reponse = HttpResponse(contenu, content_type=type_mime)
    reponse["Content-Disposition"] = f'attachment; filename="{nom}"'
    return reponse
