"""Identité et portrait officiel de la ministre, déposés dans les paramètres du ministère."""

from datetime import timedelta
from pathlib import Path

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .taches import en_arriere_plan
from .models import ParametresMinistere
from .utilisateurs import RANG, acces_menu

MODULE = "Statistiques & RBAC"
FONCTION = "Paramètres"
TAILLE_MAX = 5 * 1024 * 1024
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
CIVILITES = {"", "Madame", "Monsieur"}
NOM_MAX = 160
INACTIVITE_MIN = 1
INACTIVITE_MAX = 240
INACTIVITE_DEFAUT = 15
INACTIVITE_HORS_LIGNE_DEFAUT = 5
DELAI_MIN = 1
DELAI_MAX = 90
DELAI_VISA_ACTE_DEFAUT = 2
DELAI_HIERARCHIE_DEFAUT = 3
# Orange Pantone 151 C et vert Pantone 347 C, les bandes du drapeau.
COULEUR_PRINCIPALE_DEFAUT = "#FF8200"
COULEUR_ACCENT_DEFAUT = "#009A44"


def _parametres() -> ParametresMinistere | None:
    return ParametresMinistere.objects.filter(pk=1).first()


def portrait_url() -> str:
    objet = _parametres()
    if objet is None or not objet.photo:
        return ""
    return objet.photo.url


def logotype_url() -> str:
    objet = _parametres()
    if objet is None or not objet.logotype:
        return ""
    return objet.logotype.url


def logo_url() -> str:
    objet = _parametres()
    if objet is None or not objet.logo:
        return ""
    return objet.logo.url


def referentiel_emplois() -> dict:
    from .models import EmploiReferentiel, GradeReferentiel

    return {
        "emplois_fonction_publique": EmploiReferentiel.objects.filter(source="fonction_publique").count(),
        "emplois_ministere": EmploiReferentiel.objects.filter(source="ministere").count(),
        "grades": GradeReferentiel.objects.count(),
    }


def effectif_charge() -> dict:
    from .import_effectif import donnees_factices_presentes
    from .models import Agent

    return {"agents": Agent.objects.count(), "donnees_factices": donnees_factices_presentes()}


def identite_ministre() -> dict:
    objet = _parametres()
    if objet is None:
        return {"civilite": "", "nom": ""}
    return {"civilite": objet.civilite, "nom": objet.nom}


MATRICULE_MINISTRE_DEFAUT = "MINISTRE"


def _decouper_nom(nom: str) -> tuple[str, str]:
    parties = nom.split(None, 1)
    if len(parties) == 1:
        return parties[0], ""
    return parties[0], parties[1]


def assurer_compte_ministre(objet) -> str | None:
    """Ouvre ou met à jour le compte Ministre à partir de l'identité enregistrée dans les paramètres."""
    from .models import EntiteTutelle, Profil

    nom = (objet.nom or "").strip()
    if not nom:
        return None
    matricule = (objet.ministre_matricule or "").strip() or MATRICULE_MINISTRE_DEFAUT
    if " " in matricule or len(matricule) > 150:
        return "Indiquez un matricule, sans espace."
    structure = EntiteTutelle.objects.filter(niveau="ministere").order_by("ordre", "nom").first()
    if structure is None:
        return "Aucune structure de niveau ministère n'est enregistrée."
    ministre = User.objects.filter(profil__role="Ministre").select_related("profil").first()
    occupant = User.objects.filter(username=matricule).first()
    if occupant is not None and (ministre is None or occupant.pk != ministre.pk):
        return "Ce matricule est déjà utilisé par un autre compte."
    famille, prenoms = _decouper_nom(nom)
    if ministre is None:
        ministre = User(username=matricule)
        ministre.set_unusable_password()
    elif ministre.username != matricule:
        ministre.username = matricule
    ministre.last_name = famille[:150]
    ministre.first_name = prenoms[:150]
    ministre.save()
    profil = Profil.objects.filter(user=ministre).first()
    if profil is None:
        Profil.objects.create(
            user=ministre,
            fonction="Ministre",
            role="Ministre",
            structure=structure,
            habilitations=None,
            precisions=None,
        )
    else:
        profil.fonction = "Ministre"
        profil.role = "Ministre"
        profil.structure = structure
        profil.superieur = None
        profil.save(update_fields=["fonction", "role", "structure", "superieur"])
    if objet.ministre_matricule != matricule:
        objet.ministre_matricule = matricule
        objet.save(update_fields=["ministre_matricule"])
    return None


def _signataire_de(matricule: str) -> dict:
    from .models import Agent
    from .normalisation import nom_complet_structure

    agent = Agent.objects.filter(matricule=matricule).first() if matricule else None
    if agent is None:
        return {"matricule": matricule, "trouve": False, "nom": "", "prenoms": "", "titre": "", "fonction": "", "direction": ""}
    return {
        "matricule": agent.matricule,
        "trouve": True,
        "nom": agent.nom,
        "prenoms": agent.prenoms,
        "titre": agent.emploi or agent.fonction or agent.corps,
        "fonction": agent.fonction,
        "direction": nom_complet_structure(agent.direction or agent.structure),
    }


def signataire_documents() -> dict:
    """Agent désigné dans les paramètres pour signer les documents finaux (certificats, attestations)."""
    objet = _parametres()
    return _signataire_de(objet.signataire_matricule if objet else "")


def _droit(user) -> str:
    acces = acces_menu(user.profil)
    return acces["fonctions"].get(f"{MODULE}|{FONCTION}") or acces["modules"].get(MODULE, "refus")


def _peut_modifier(user) -> bool:
    return RANG.get(_droit(user), 0) >= RANG["saisie"]


def _compte_admin():
    objet = _parametres()
    matricule = objet.admin_matricule if objet else ""
    if not matricule:
        return objet, None
    return objet, User.objects.filter(username=matricule).select_related("profil").first()


def _connexion() -> dict:
    objet, compte = _compte_admin()
    profil = getattr(compte, "profil", None) if compte else None
    return {
        "active": bool(objet and objet.connexion_active and objet.admin_matricule),
        "matricule": objet.admin_matricule if objet else "",
        "nom": compte.last_name if compte else "",
        "prenoms": compte.first_name if compte else "",
        "fonction": profil.fonction if profil else "",
    }


def inactivite_minutes() -> int:
    objet = _parametres()
    if objet is None:
        return INACTIVITE_DEFAUT
    return objet.inactivite_minutes or INACTIVITE_DEFAUT


def inactivite_hors_ligne_minutes() -> int:
    """Délai de session sans connexion : jamais plus long que le délai en ligne."""
    objet = _parametres()
    hors_ligne = (objet.inactivite_hors_ligne_minutes if objet else 0) or INACTIVITE_HORS_LIGNE_DEFAUT
    return min(hors_ligne, inactivite_minutes())


def delai_visa_acte_jours() -> int:
    objet = _parametres()
    if objet is None or not objet.delai_visa_acte_jours:
        return DELAI_VISA_ACTE_DEFAUT
    return objet.delai_visa_acte_jours


def delai_validation_hierarchie_jours() -> int:
    objet = _parametres()
    if objet is None or not objet.delai_validation_hierarchie_jours:
        return DELAI_HIERARCHIE_DEFAUT
    return objet.delai_validation_hierarchie_jours


QUORUM_PRESENCE_DEFAUT = 65


def moyenne_quorums_structures() -> tuple[int | None, int]:
    """Moyenne des quorums que les responsables ont définis dans leurs structures, et nombre de structures qui en ont défini un."""
    from django.db.models import Avg, Count

    from .models import EntiteTutelle

    agregat = EntiteTutelle.objects.filter(quorum_presence_pourcent__isnull=False).aggregate(moyenne=Avg("quorum_presence_pourcent"), n=Count("id"))
    moyenne = agregat["moyenne"]
    return (int(round(moyenne)) if moyenne is not None else None), agregat["n"]


def quorum_presence() -> int:
    """Taux minimal de présence d'une structure, en pourcentage.

    Par défaut, la moyenne des quorums définis par les responsables dans leurs structures ; sans quorum de structure, ou si l'équipe RH
    a fixé le sien, la valeur du ministère."""
    objet = _parametres()
    enregistre = objet.quorum_presence_pourcent if objet is not None and objet.quorum_presence_pourcent else QUORUM_PRESENCE_DEFAUT
    if objet is None or objet.quorum_automatique:
        moyenne, _n = moyenne_quorums_structures()
        if moyenne:
            return moyenne
    return enregistre


def etat_quorum() -> dict:
    """Le quorum du ministère, d'où il vient, et la moyenne des structures."""
    objet = _parametres()
    moyenne, definies = moyenne_quorums_structures()
    automatique = objet is None or objet.quorum_automatique
    return {
        "valeur": quorum_presence(),
        "automatique": automatique and moyenne is not None,
        "moyenne_structures": moyenne,
        "structures_definies": definies,
        "valeur_fixee": objet.quorum_presence_pourcent if objet is not None else QUORUM_PRESENCE_DEFAUT,
    }


def delais() -> dict:
    return {
        "visa_acte_jours": delai_visa_acte_jours(),
        "validation_hierarchie_jours": delai_validation_hierarchie_jours(),
        "quorum_presence_pourcent": quorum_presence(),
    }


def libelle_echeance_hierarchie() -> str:
    return f"J-{delai_validation_hierarchie_jours()} avant relance"


def libelle_echeance_visa_acte(aujourdhui=None) -> str:
    jours = delai_visa_acte_jours()
    limite = (aujourdhui or timezone.localdate()) + timedelta(days=jours)
    return f"Délai de rigueur : J-{jours} ({limite.strftime('%d/%m/%Y')})"


def couleurs() -> dict:
    """Palette figée : orange, blanc et vert du drapeau. Les valeurs en base ne sont plus lues."""
    return {"principale": COULEUR_PRINCIPALE_DEFAUT, "accent": COULEUR_ACCENT_DEFAUT}


def _ligne(user) -> dict:
    return {
        "photo_url": portrait_url(),
        "logo_url": logo_url(),
        "logotype_url": logotype_url(),
        "referentiel": referentiel_emplois(),
        "effectif": effectif_charge(),
        "peut_modifier": _peut_modifier(user),
        "inactivite_minutes": inactivite_minutes(),
        "inactivite_hors_ligne_minutes": inactivite_hors_ligne_minutes(),
        "delais": delais(),
        "couleurs": couleurs(),
        "connexion": _connexion(),
        "signataire": signataire_documents(),
        "matricule": (_parametres().ministre_matricule if _parametres() else ""),
        **identite_ministre(),
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def parametres(request):
    return Response(_ligne(request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def deposer_photo_ministre(request):
    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    fichier = request.FILES.get("fichier")
    if fichier is None:
        return Response({"detail": "Choisissez une photo."}, status=400)
    if Path(fichier.name).suffix.lower() not in EXTENSIONS:
        return Response({"detail": "La photo doit être une image PNG, JPG ou WEBP."}, status=400)
    if fichier.size > TAILLE_MAX:
        return Response({"detail": "La photo dépasse 5 Mo."}, status=400)
    objet, _cree = ParametresMinistere.objects.get_or_create(pk=1)
    if objet.photo:
        objet.photo.delete(save=False)
    objet.photo = fichier
    objet.save(update_fields=["photo"])
    return Response(_ligne(request.user))


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def retirer_photo_ministre(request):
    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    objet = _parametres()
    if objet is not None and objet.photo:
        objet.photo.delete(save=False)
        objet.photo = ""
        objet.save(update_fields=["photo"])
    return Response(_ligne(request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def enregistrer_identite_ministre(request):
    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    civilite = str(request.data.get("civilite") or "").strip()
    nom = str(request.data.get("nom") or "").strip()
    matricule = str(request.data.get("matricule") or "").strip()
    if civilite not in CIVILITES:
        return Response({"detail": "La civilité doit être Madame ou Monsieur."}, status=400)
    if len(nom) > NOM_MAX:
        return Response({"detail": "Le nom dépasse 160 caractères."}, status=400)
    if nom and matricule and (" " in matricule or len(matricule) > 150):
        return Response({"detail": "Indiquez un matricule, sans espace."}, status=400)
    objet, _cree = ParametresMinistere.objects.get_or_create(pk=1)
    objet.civilite = civilite
    objet.nom = nom
    if nom and matricule:
        objet.ministre_matricule = matricule
    elif nom and not objet.ministre_matricule:
        objet.ministre_matricule = MATRICULE_MINISTRE_DEFAUT
    objet.save(update_fields=["civilite", "nom", "ministre_matricule"])
    erreur = assurer_compte_ministre(objet)
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(_ligne(request.user))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def chercher_signataire(request):
    """Agent rattaché à un matricule, pour afficher son nom avant d'enregistrer."""
    return Response(_signataire_de(str(request.query_params.get("matricule") or "").strip()))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def enregistrer_signataire(request):
    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    matricule = str(request.data.get("matricule") or "").strip()
    if matricule and not _signataire_de(matricule)["trouve"]:
        return Response({"detail": "Aucun agent ne porte ce matricule."}, status=400)
    objet, _cree = ParametresMinistere.objects.get_or_create(pk=1)
    objet.signataire_matricule = matricule
    objet.save(update_fields=["signataire_matricule"])
    return Response(_ligne(request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def enregistrer_connexion(request):
    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    objet, compte = _compte_admin()
    if objet is None or not objet.connexion_active or compte is None or not hasattr(compte, "profil"):
        return Response({"detail": "La connexion n'est pas encore activée."}, status=409)
    matricule = str(request.data.get("matricule") or "").strip()
    nom = str(request.data.get("nom") or "").strip()
    prenoms = str(request.data.get("prenoms") or "").strip()
    fonction = str(request.data.get("fonction") or "").strip() or "Administrateur"
    mot_de_passe = str(request.data.get("mot_de_passe") or "")
    confirmation = str(request.data.get("confirmation") or "")
    if not matricule or len(matricule) > 150:
        return Response({"detail": "Indiquez le matricule de l'administrateur."}, status=400)
    if len(nom) > 150 or len(prenoms) > 150 or len(fonction) > 160:
        return Response({"detail": "Un des champs dépasse la longueur autorisée."}, status=400)
    if User.objects.exclude(pk=compte.pk).filter(username=matricule).exists():
        return Response({"detail": "Ce matricule est déjà utilisé."}, status=400)
    if mot_de_passe or confirmation:
        if mot_de_passe != confirmation:
            return Response({"detail": "La confirmation du mot de passe ne correspond pas."}, status=400)
        compte.username = matricule
        compte.last_name = nom
        compte.first_name = prenoms
        try:
            validate_password(mot_de_passe, compte)
        except ValidationError as exc:
            return Response({"detail": " ".join(exc.messages)}, status=400)
        compte.set_password(mot_de_passe)
    compte.username = matricule
    compte.last_name = nom
    compte.first_name = prenoms
    compte.save()
    profil = compte.profil
    profil.fonction = fonction
    profil.administrateur = True
    profil.role = "Administrateur"
    profil.structure = None
    profil.superieur = None
    profil.interim = None
    profil.habilitations = None
    profil.precisions = None
    profil.save()
    objet.admin_matricule = matricule
    objet.save(update_fields=["admin_matricule"])
    return Response(_ligne(request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def enregistrer_inactivite(request):
    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    texte = str(request.data.get("minutes") if request.data.get("minutes") is not None else "").strip()
    if not texte.isdigit():
        return Response({"detail": "Indiquez une durée en minutes."}, status=400)
    minutes = int(texte)
    if minutes < INACTIVITE_MIN or minutes > INACTIVITE_MAX:
        return Response(
            {"detail": f"Indiquez une durée entre {INACTIVITE_MIN} et {INACTIVITE_MAX} minutes."},
            status=400,
        )
    objet, _cree = ParametresMinistere.objects.get_or_create(pk=1)
    objet.inactivite_minutes = minutes
    champs = ["inactivite_minutes"]
    if request.data.get("minutes_hors_ligne") is not None:
        texte = str(request.data.get("minutes_hors_ligne")).strip()
        if not texte.isdigit() or not INACTIVITE_MIN <= int(texte) <= minutes:
            return Response({"detail": f"Hors connexion, indiquez entre {INACTIVITE_MIN} et {minutes} minutes (pas plus qu'en ligne)."}, status=400)
        objet.inactivite_hors_ligne_minutes = int(texte)
        champs.append("inactivite_hors_ligne_minutes")
    objet.save(update_fields=champs)
    return Response(_ligne(request.user))


def _jours(valeur, libelle: str):
    texte = str(valeur if valeur is not None else "").strip()
    if not texte.isdigit():
        return Response({"detail": f"Indiquez {libelle} en jours."}, status=400)
    jours = int(texte)
    if jours < DELAI_MIN or jours > DELAI_MAX:
        return Response(
            {"detail": f"Indiquez une durée entre {DELAI_MIN} et {DELAI_MAX} jours."},
            status=400,
        )
    return jours


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def enregistrer_delais(request):
    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    visa = _jours(request.data.get("visa_acte_jours"), "le délai de visa d'un acte")
    if isinstance(visa, Response):
        return visa
    hierarchie = _jours(request.data.get("validation_hierarchie_jours"), "le délai de validation par la hiérarchie")
    if isinstance(hierarchie, Response):
        return hierarchie
    objet, _cree = ParametresMinistere.objects.get_or_create(pk=1)
    objet.delai_visa_acte_jours = visa
    objet.delai_validation_hierarchie_jours = hierarchie
    champs = ["delai_visa_acte_jours", "delai_validation_hierarchie_jours"]
    if request.data.get("quorum_presence_pourcent") not in (None, ""):
        try:
            quorum = int(request.data["quorum_presence_pourcent"])
        except (TypeError, ValueError):
            quorum = 0
        if not 1 <= quorum <= 100:
            return Response({"detail": "Le quorum de présence est un pourcentage entre 1 et 100."}, status=400)
        objet.quorum_presence_pourcent = quorum
        objet.quorum_automatique = False
        champs.extend(["quorum_presence_pourcent", "quorum_automatique"])
    objet.save(update_fields=champs)
    return Response(_ligne(request.user))


@api_view(["GET"])
@permission_classes([AllowAny])
def couleurs_publiques(_request):
    """Couleurs figées de l'application, lues avant la connexion pour habiller aussi le portail."""
    return Response(couleurs())


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def enregistrer_couleurs(_request):
    return Response(
        {"detail": "Les couleurs sont figées sur celles d'e-DIEM et ne peuvent pas être modifiées."},
        status=403,
    )


TAILLE_MAX_LOGO = 2 * 1024 * 1024


@api_view(["GET"])
@permission_classes([AllowAny])
def identite_publique(_request):
    """Le logo et le logotype du ministère, lus avant la connexion pour habiller aussi le portail."""
    return Response({"logo_url": logo_url(), "logotype_url": logotype_url()})


def _deposer_image(request, champ: str, libelle: str):
    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    fichier = request.FILES.get("fichier")
    if fichier is None:
        return Response({"detail": f"Choisissez un {libelle}."}, status=400)
    if Path(fichier.name).suffix.lower() not in EXTENSIONS:
        return Response({"detail": f"Le {libelle} doit être une image PNG, JPG ou WEBP."}, status=400)
    if fichier.size > TAILLE_MAX_LOGO:
        return Response({"detail": f"Le {libelle} dépasse 2 Mo."}, status=400)
    from PIL import Image, UnidentifiedImageError

    try:
        Image.open(fichier).verify()
        fichier.seek(0)
    except (UnidentifiedImageError, OSError):
        return Response({"detail": "Ce fichier n'est pas une image lisible."}, status=400)
    objet, _cree = ParametresMinistere.objects.get_or_create(pk=1)
    ancien = getattr(objet, champ)
    if ancien:
        ancien.delete(save=False)
    setattr(objet, champ, fichier)
    objet.save(update_fields=[champ])
    return Response(_ligne(request.user))


def _retirer_image(request, champ: str):
    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    objet = _parametres()
    if objet is not None and getattr(objet, champ):
        getattr(objet, champ).delete(save=False)
        setattr(objet, champ, "")
        objet.save(update_fields=[champ])
    return Response(_ligne(request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def deposer_logo(request):
    return _deposer_image(request, "logo", "logo")


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def retirer_logo(request):
    return _retirer_image(request, "logo")


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def deposer_logotype(request):
    return _deposer_image(request, "logotype", "logotype")


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def retirer_logotype(request):
    return _retirer_image(request, "logotype")


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def modele_emplois(request):
    from django.http import HttpResponse

    from .import_structures import modele_emplois as construire

    reponse = HttpResponse(construire(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    reponse["Content-Disposition"] = 'attachment; filename="modele-emplois-fonction-publique.xlsx"'
    return reponse


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
@en_arriere_plan("Import des emplois")
def importer_emplois(request):
    """Charge les emplois et les grades reconnus par la Fonction publique."""
    from .import_structures import ImportInvalide, importer_emplois as charger

    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    fichier = request.FILES.get("fichier")
    if fichier is None:
        return Response({"detail": "Choisissez un classeur Excel (.xlsx)."}, status=400)
    try:
        return Response(charger(fichier.read()))
    except ImportInvalide as exc:
        corps = {"detail": exc.message}
        if exc.erreurs:
            corps["erreurs"] = exc.erreurs
        return Response(corps, status=400)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def modele_effectif(request):
    """Classeur modèle de l'effectif du ministère, documenté, à renseigner puis à charger."""
    from django.http import HttpResponse

    from .import_effectif import modele

    reponse = HttpResponse(modele(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    reponse["Content-Disposition"] = 'attachment; filename="modele-agents-du-ministere.xlsx"'
    return reponse


def _choix_colonnes(request) -> dict[str, str | None]:
    """Correspondance choisie à l'écran : en-tête du classeur → champ de SIGRH (vide : colonne ignorée)."""
    import json

    brut = request.data.get("correspondance")
    if not brut:
        return {}
    try:
        choix = json.loads(brut) if isinstance(brut, str) else brut
    except ValueError:
        return {}
    return {str(entete): (str(champ) if champ else None) for entete, champ in choix.items()} if isinstance(choix, dict) else {}


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def analyser_base_personnel(request):
    """Lit la base du personnel de l'administration et en dresse le constat, sans rien écrire."""
    from .import_agents import ImportInvalide
    from .import_base import analyser, resume_public

    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    fichier = request.FILES.get("fichier")
    if fichier is None:
        return Response({"detail": "Choisissez le classeur Excel (.xlsx)."}, status=400)
    try:
        return Response(resume_public(analyser(fichier.read(), request.data.get("feuille") or None, _choix_colonnes(request))))
    except ImportInvalide as exc:
        return Response({"detail": exc.message}, status=400)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
@en_arriere_plan("Chargement de la base du personnel")
def charger_base_personnel(request):
    """Charge la base du personnel : agents normalisés, comptes de connexion, et mémoire des colonnes pour le chargement suivant."""
    from .import_agents import ImportInvalide
    from .import_base import charger

    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    fichier = request.FILES.get("fichier")
    if fichier is None:
        return Response({"detail": "Choisissez le classeur Excel (.xlsx)."}, status=400)
    try:
        return Response(charger(fichier.read(), request.data.get("feuille") or None, _choix_colonnes(request), request.user, str(request.data.get("remplacer")).lower() == "true"))
    except ImportInvalide as exc:
        return Response({"detail": exc.message}, status=400)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
@en_arriere_plan("Import de l'effectif")
def importer_effectif(request):
    """Charge l'effectif en un bloc : agents, rattachements et comptes de connexion (matricule@2026)."""
    from .import_agents import ImportInvalide
    from .import_effectif import importer

    if not _peut_modifier(request.user):
        return Response({"detail": "Cette action est hors de votre habilitation."}, status=403)
    fichier = request.FILES.get("fichier")
    if fichier is None:
        return Response({"detail": "Choisissez un classeur Excel (.xlsx)."}, status=400)
    remplacer = str(request.data.get("remplacer") or "").lower() in {"1", "true", "oui", "on"}
    try:
        return Response(importer(fichier.read(), request.user, remplacer))
    except ImportInvalide as exc:
        corps = {"detail": exc.message}
        if exc.erreurs:
            corps["erreurs"] = exc.erreurs
        return Response(corps, status=400)
