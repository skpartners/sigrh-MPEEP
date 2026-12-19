"""Modèles de documents rédigés dans l'application : texte riche assaini, champs automatiques, brouillon puis publication."""

from html.parser import HTMLParser

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import ActeDemandable, ModeleDocument

# Champs que le rédacteur insère dans le texte : {{code}} est remplacé par la valeur du dossier au moment du document.
CHAMPS = [
    ("civilite", "Civilité", "Monsieur"),
    ("nom", "Nom et prénoms de l'agent", "KOUASSI Jean-Baptiste"),
    ("matricule", "Matricule", "340188P"),
    ("emploi", "Emploi ou grade", "Administrateur des Services Financiers"),
    ("direction", "Direction de l'agent", "Direction des Affaires Administratives et Financières"),
    ("en_service_a", "« en service à la Direction… »", "en service à la Direction des Affaires Administratives et Financières"),
    ("a_la_direction", "« à la Direction… »", "à la Direction des Affaires Administratives et Financières"),
    ("depuis", "Date de prise de service", "12 mars 2019"),
    ("debut", "Date de début (demande)", "lundi 05 octobre 2026"),
    ("fin", "Date de fin (demande)", "vendredi 30 octobre 2026"),
    ("duree_mois", "Durée en mois (demande)", "quinze (15)"),
    ("present", "présent / présente", "présent"),
    ("interesse", "Intéressé / Intéressée", "Intéressé"),
    ("signataire", "Nom du signataire", "Hamidou DIARRA"),
    ("fonction_signataire", "Fonction du signataire", "Directeur des Affaires Administratives et Financières"),
    # Champs propres aux certificats de cessation de service (congé demandé).
    ("conge", "Nom du congé", "congé annuel"),
    ("jours", "Jours de congé (en chiffres)", "30"),
    ("jours_lettres", "Jours de congé (en lettres)", "trente (30)"),
    ("semaines", "Semaines de congé (en lettres)", "vingt-quatre (24)"),
    ("exercice", "Exercice (au titre de)", "2025"),
    ("tranche", "première / dernière (tranche)", "première"),
    ("du", "Premier jour du congé, sans l'année", "lundi 05 octobre"),
    ("dernier_jour", "Dernier jour du congé", "mardi 24 novembre 2026"),
    ("cessation", "Jour de cessation du service", "vendredi 02 octobre 2026"),
    ("heure_cessation", "Heure de cessation", "16 heures 30 minutes"),
    ("reprise", "Jour de reprise du service", "lundi 02 novembre 2026"),
    ("heure_reprise", "Heure de reprise", "07 heures 30 minutes"),
    ("a_cesse", "a cessé / cessera le service", "cessera"),
    ("l_interesse", "l'intéressé / l'intéressée", "l'intéressé"),
]
CODES_CHAMPS = {code for code, _libelle, _exemple in CHAMPS}

# Un modèle par variante du certificat de cessation de service, rédigé comme celui d'un acte demandable.
CERTIFICATS_CESSATION = {
    "certificat-cessation-annuel": "Certificat de cessation · congé annuel",
    "certificat-cessation-tranche": "Certificat de cessation · congé annuel par tranche",
    "certificat-cessation-maternite": "Certificat de cessation · congé de maternité",
    "certificat-cessation-paternite": "Certificat de cessation · congé de paternité",
    "certificat-cessation-autre": "Certificat de cessation · autres congés",
}

BALISES = {"p", "br", "strong", "em", "u", "ul", "ol", "li"}
ALIAS = {"b": "strong", "i": "em", "div": "p"}
ALIGNEMENTS = {"left", "center", "right", "justify"}
IGNOREES = {"script", "style"}
TAILLE_MAX_CORPS = 20000


class _Assainisseur(HTMLParser):
    """Ne garde que la mise en forme prévue (gras, italique, souligné, listes, alignement) : tout le reste est retiré."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sortie: list[str] = []
        self.ouvertes: list[str] = []
        self.ignore = 0

    def handle_starttag(self, tag, attrs):
        if tag in IGNOREES:
            self.ignore += 1
            return
        nom = ALIAS.get(tag, tag)
        if self.ignore or nom not in BALISES:
            return
        if nom == "br":
            self.sortie.append("<br>")
            return
        style = ""
        if nom in {"p", "li"}:
            alignement = _alignement(dict(attrs).get("style") or "")
            if alignement:
                style = f' style="text-align:{alignement}"'
        self.sortie.append(f"<{nom}{style}>")
        self.ouvertes.append(nom)

    def handle_endtag(self, tag):
        if tag in IGNOREES:
            self.ignore = max(0, self.ignore - 1)
            return
        nom = ALIAS.get(tag, tag)
        if self.ignore or nom not in BALISES or nom == "br" or nom not in self.ouvertes:
            return
        while self.ouvertes:
            dernier = self.ouvertes.pop()
            self.sortie.append(f"</{dernier}>")
            if dernier == nom:
                break

    def handle_data(self, data):
        if not self.ignore:
            self.sortie.append(data.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    def resultat(self) -> str:
        while self.ouvertes:
            self.sortie.append(f"</{self.ouvertes.pop()}>")
        return "".join(self.sortie)


def _alignement(style: str) -> str:
    for declaration in style.split(";"):
        cle, _, valeur = declaration.partition(":")
        if cle.strip().lower() == "text-align" and valeur.strip().lower() in ALIGNEMENTS:
            return valeur.strip().lower()
    return ""


def assainir_corps(html: str) -> str:
    analyseur = _Assainisseur()
    analyseur.feed(str(html or "")[:TAILLE_MAX_CORPS * 2])
    analyseur.close()
    return analyseur.resultat()[:TAILLE_MAX_CORPS]


def normaliser(brut) -> tuple[dict | None, str | None]:
    """Contenu d'un modèle tel qu'il est enregistré, ou le motif du refus."""
    if not isinstance(brut, dict):
        return None, "Le modèle est illisible."
    titre = " ".join(str(brut.get("titre") or "").split())
    if not titre:
        return None, "Indiquez le titre du document."
    if len(titre) > 160:
        return None, "Le titre est trop long."
    try:
        taille = float(brut.get("taille_titre", 1.333))
    except (TypeError, ValueError):
        return None, "La taille du titre est illisible."
    ampliations = [" ".join(str(item).split())[:80] for item in (brut.get("ampliations") or []) if str(item).strip()][:12]
    corps = assainir_corps(brut.get("corps"))
    if not corps.strip():
        return None, "Rédigez le texte du document."
    inconnus = sorted(set(_champs_utilises(corps)) - CODES_CHAMPS)
    if inconnus:
        return None, f"Champ inconnu : {{{{{inconnus[0]}}}}}. Insérez les champs depuis la liste."
    return {
        "titre": titre,
        "taille_titre": min(max(taille, 1.0), 3.0),
        "avec_numero": bool(brut.get("avec_numero")),
        "titre_ampliations": " ".join(str(brut.get("titre_ampliations") or "AMPLIATIONS").split())[:60],
        "ampliations": ampliations,
        "corps": corps,
    }, None


def _champs_utilises(corps: str) -> list[str]:
    import re

    return re.findall(r"\{\{\s*([a-z_]+)\s*\}\}", corps)


def _etat(modele: ModeleDocument | None, code: str) -> dict:
    return {
        "code": code,
        "champs": [{"code": c, "libelle": libelle, "exemple": exemple} for c, libelle, exemple in CHAMPS],
        "brouillon": (modele.brouillon or None) if modele else None,
        "publie": modele.publie if modele else None,
        "version": modele.version if modele else 0,
        "publie_le": modele.publie_le.isoformat() if modele and modele.publie_le else "",
        "brouillon_non_publie": bool(modele and modele.brouillon and modele.brouillon != modele.publie),
    }


def _acte_ou_404(code: str) -> None:
    if code in CERTIFICATS_CESSATION:
        return
    get_object_or_404(ActeDemandable, code=code)


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def modele_acte(request, code: str):
    """Lit (GET) ou enregistre le brouillon (PUT) du modèle d'un acte demandable."""
    _acte_ou_404(code)
    modele = ModeleDocument.objects.filter(famille="acte", code=code).first()
    if request.method == "GET":
        return Response(_etat(modele, code))
    contenu, erreur = normaliser(request.data)
    if erreur:
        return Response({"detail": erreur}, status=400)
    modele, _cree = ModeleDocument.objects.get_or_create(famille="acte", code=code)
    modele.brouillon = contenu
    modele.save(update_fields=["brouillon", "modifie_le"])
    return Response(_etat(modele, code))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def publier_modele_acte(request, code: str):
    """La version rédigée devient celle des documents délivrés pour cet acte."""
    _acte_ou_404(code)
    modele = ModeleDocument.objects.filter(famille="acte", code=code).first()
    if modele is None or not modele.brouillon:
        return Response({"detail": "Enregistrez d'abord le modèle."}, status=400)
    contenu, erreur = normaliser(modele.brouillon)
    if erreur:
        return Response({"detail": erreur}, status=400)
    modele.publie = contenu
    modele.version += 1
    modele.publie_le = timezone.now()
    modele.publie_par = request.user
    modele.save()
    return Response(_etat(modele, code))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def revenir_modele_acte(request, code: str):
    """Abandonne le brouillon : retour à la version publiée (ou au modèle d'origine si rien n'est publié)."""
    _acte_ou_404(code)
    modele = ModeleDocument.objects.filter(famille="acte", code=code).first()
    if modele is not None:
        modele.brouillon = modele.publie or {}
        modele.save(update_fields=["brouillon", "modifie_le"])
    return Response(_etat(modele, code))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def modeles_publies(request):
    """Les modèles publiés, pour rédiger les documents des demandes : ouverts à tout compte connecté."""
    return Response({
        modele.code: {**modele.publie, "version": modele.version}
        for modele in ModeleDocument.objects.filter(famille="acte").exclude(publie__isnull=True)
    })
