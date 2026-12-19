"""Cartographie des postes de travail par structure, avec l'emploi attendu et l'agent qui occupe chaque poste.

La DRH et l'administrateur tiennent toutes les structures ; un gestionnaire RH ne tient que la sienne. Les postes se saisissent
à l'écran ou se versent par classeur Excel : le versement est tout ou rien, les lignes à corriger sont listées.
"""

from django.db import transaction
from django.http import HttpResponse
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .besoins_fichier import _structures_de_saisie
from .classeur import habiller
from .import_agents import _lire_feuille, _norm
from .models import Agent, EmploiReferentiel, PosteTravail

TAILLE_MAX = 5 * 1024 * 1024
COLONNES = ("Structure", "Poste", "Emploi", "Matricule du titulaire")
LIGNES_A_RENSEIGNER = 60
MESSAGE_REFUS = "Seuls la DRH et les gestionnaires RH tiennent la cartographie des postes."


def _poste(poste: PosteTravail) -> dict:
    titulaire = poste.titulaire
    return {
        "id": poste.id,
        "intitule": poste.intitule,
        "emploi_id": poste.emploi_id,
        "emploi": poste.emploi.libelle if poste.emploi_id else "",
        "titulaire": {"matricule": titulaire.matricule, "nom_complet": titulaire.nom_complet} if titulaire else None,
    }


def _emploi(valeur) -> EmploiReferentiel | None:
    """L'emploi désigné par son identifiant ; None si le champ est vide."""
    if valeur in (None, "", 0):
        return None
    try:
        return EmploiReferentiel.objects.get(pk=int(valeur))
    except (ValueError, TypeError, EmploiReferentiel.DoesNotExist):
        raise ValueError("Cet emploi n'est pas dans la nomenclature.") from None


def _titulaire(matricule) -> Agent | None:
    texte = str(matricule or "").strip()
    if not texte:
        return None
    agent = Agent.objects.filter(matricule__iexact=texte).first()
    if agent is None:
        raise ValueError(f"Le matricule « {texte} » ne correspond à aucun agent.")
    return agent


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def cartographie(request):
    structures = _structures_de_saisie(request.user)
    if not structures:
        return Response({"detail": MESSAGE_REFUS}, status=403)
    postes = PosteTravail.objects.filter(structure__in=structures).select_related("emploi", "titulaire")
    par_structure: dict[int, list[dict]] = {}
    for poste in postes:
        par_structure.setdefault(poste.structure_id, []).append(_poste(poste))
    ids = {structure.id for structure in structures}
    return Response({
        "structures": [
            {
                "id": structure.id,
                "nom": structure.nom,
                "niveau": structure.niveau,
                "parent_id": structure.parent_id if structure.parent_id in ids else None,
                "postes": par_structure.get(structure.id, []),
            }
            for structure in structures
        ],
        "emplois": [{"id": emploi.id, "libelle": emploi.libelle} for emploi in EmploiReferentiel.objects.order_by("famille", "libelle")],
    })


def _enregistrer(poste: PosteTravail, donnees, structures) -> Response | None:
    """Applique les champs reçus ; renvoie une réponse d'erreur, ou None si tout est valide."""
    try:
        if "structure" in donnees:
            structure = next((s for s in structures if s.id == int(donnees["structure"] or 0)), None)
            if structure is None:
                raise ValueError("Cette structure n'est pas la vôtre.")
            poste.structure = structure
        if "intitule" in donnees:
            poste.intitule = " ".join(str(donnees["intitule"] or "").split())[:200]
        if not poste.intitule:
            raise ValueError("L'intitulé du poste est obligatoire.")
        if "emploi" in donnees:
            poste.emploi = _emploi(donnees["emploi"])
        if "matricule" in donnees:
            poste.titulaire = _titulaire(donnees["matricule"])
    except (ValueError, TypeError) as exc:
        return Response({"detail": str(exc)}, status=400)
    poste.save()
    return None


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def creer_poste(request):
    structures = _structures_de_saisie(request.user)
    if not structures:
        return Response({"detail": MESSAGE_REFUS}, status=403)
    poste = PosteTravail()
    if len(structures) == 1 and "structure" not in request.data:
        poste.structure = structures[0]
    erreur = _enregistrer(poste, request.data, structures) if poste.structure_id or "structure" in request.data else Response({"detail": "Indiquez la structure."}, status=400)
    return erreur or Response(_poste(poste), status=201)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def poste(request, pk: int):
    structures = _structures_de_saisie(request.user)
    if not structures:
        return Response({"detail": MESSAGE_REFUS}, status=403)
    cible = PosteTravail.objects.filter(pk=pk, structure__in=structures).select_related("emploi", "titulaire").first()
    if cible is None:
        return Response({"detail": "Poste introuvable."}, status=404)
    if request.method == "DELETE":
        cible.delete()
        return Response(status=204)
    erreur = _enregistrer(cible, request.data, structures)
    return erreur or Response(_poste(cible))


def modele(structures) -> bytes:
    nom_structure = structures[0].nom if len(structures) == 1 else ""
    saisies = [[nom_structure, "", "", ""] for _ in range(LIGNES_A_RENSEIGNER)]
    emplois = [["Emploi", "Grade"]] + [[e.libelle, e.grade.code] for e in EmploiReferentiel.objects.select_related("grade").order_by("famille", "libelle")]
    consignes = [
        ["Colonne", "Obligatoire", "Description"],
        ["Structure", "Oui" if len(structures) != 1 else "Non", "Nom exact de la structure." if len(structures) != 1 else "Déjà renseignée : c'est votre structure."],
        ["Poste", "Oui", "Intitulé du poste de travail. Un poste par ligne : répétez la ligne pour plusieurs postes identiques."],
        ["Emploi", "Non", "Emploi attendu, tel qu'il figure dans la feuille Emplois."],
        ["Matricule du titulaire", "Non", "Matricule de l'agent qui occupe le poste. Laissez vide si le poste est vacant."],
    ]
    return habiller([
        {
            "nom": "Postes", "titre": "SIGRH  ·  Cartographie des postes de travail",
            "sous_titre": "Une ligne par poste. Ne modifiez ni l'ordre ni les titres des colonnes.",
            "notice": "Versé de nouveau, ce fichier met à jour les postes déjà connus au lieu de les dupliquer.",
            "lignes": [list(COLONNES)] + saisies, "saisies": 20,
        },
        {"nom": "Consignes", "titre": "Mode d'emploi", "sous_titre": "Cartographie des postes", "notice": "Si une ligne est incorrecte, rien n'est enregistré et les lignes à corriger sont indiquées.", "lignes": consignes, "onglet": "FF0B1C30"},
        {"nom": "Emplois", "titre": "Emplois de la nomenclature", "sous_titre": "Recopiez le nom exact dans la colonne Emploi.", "notice": "Cette feuille n'est pas importée.", "lignes": emplois, "onglet": "FFFF8200"},
    ])


def lire(contenu: bytes, structures) -> tuple[list[dict], list[dict]]:
    try:
        lignes = _lire_feuille(contenu, "Postes")
    except Exception:  # noqa: BLE001 - un fichier illisible n'est pas un classeur Excel
        return [], [{"ligne": 0, "message": "Ce fichier n'est pas un classeur Excel (.xlsx) lisible."}]
    entete = next((i for i, (_n, cellules) in enumerate(lignes) if "poste" in {_norm(str(c)) for c in cellules if c not in (None, "")}), None)
    if entete is None:
        return [], [{"ligne": 0, "message": "Les titres de colonnes du modèle sont introuvables : utilisez le modèle téléchargé."}]
    position = {_norm(str(c)): i for i, c in enumerate(lignes[entete][1]) if c not in (None, "")}
    par_nom = {_norm(s.nom): s for s in structures}
    emplois = {_norm(e.libelle): e for e in EmploiReferentiel.objects.all()}
    valides, erreurs = [], []
    for numero, cellules in lignes[entete + 1:]:
        def cellule(titre: str, cellules=cellules):
            indice = position.get(_norm(titre))
            return cellules[indice] if indice is not None and indice < len(cellules) else None

        # Une ligne où seule la structure est préremplie n'est pas une ligne saisie.
        if all(cellule(t) in (None, "") for t in ("Poste", "Emploi", "Matricule du titulaire")):
            continue
        try:
            nom = str(cellule("Structure") or "").strip()
            if nom:
                structure = par_nom.get(_norm(nom))
                if structure is None:
                    raise ValueError(f"La structure « {nom} » est inconnue ou n'est pas la vôtre.")
            elif len(structures) == 1:
                structure = structures[0]
            else:
                raise ValueError("Indiquez la structure.")
            intitule = " ".join(str(cellule("Poste") or "").split())[:200]
            if not intitule:
                raise ValueError("L'intitulé du poste est obligatoire.")
            libelle = str(cellule("Emploi") or "").strip()
            emploi = None
            if libelle:
                emploi = emplois.get(_norm(libelle))
                if emploi is None:
                    raise ValueError(f"L'emploi « {libelle} » n'est pas dans la nomenclature (feuille Emplois).")
            titulaire = _titulaire(cellule("Matricule du titulaire"))
        except ValueError as exc:
            erreurs.append({"ligne": numero, "message": str(exc)})
            continue
        valides.append({"structure": structure, "intitule": intitule, "emploi": emploi, "titulaire": titulaire})
    if not valides and not erreurs:
        erreurs.append({"ligne": 0, "message": "Le classeur ne contient aucune ligne renseignée."})
    return valides, erreurs


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def modele_cartographie(request):
    structures = _structures_de_saisie(request.user)
    if not structures:
        return Response({"detail": MESSAGE_REFUS}, status=403)
    reponse = HttpResponse(modele(structures), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    reponse["Content-Disposition"] = 'attachment; filename="modele-cartographie-postes.xlsx"'
    return reponse


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def verser_cartographie(request):
    """Enregistre les postes du classeur, tout ou rien. Un poste déjà connu (même structure, même intitulé, même titulaire ou
    encore vacant) est mis à jour au lieu d'être dupliqué."""
    structures = _structures_de_saisie(request.user)
    if not structures:
        return Response({"detail": MESSAGE_REFUS}, status=403)
    fichier = request.FILES.get("fichier")
    if fichier is None:
        return Response({"detail": "Choisissez le classeur Excel renseigné (.xlsx)."}, status=400)
    if fichier.size > TAILLE_MAX:
        return Response({"detail": "Le classeur dépasse 5 Mo."}, status=400)
    valides, erreurs = lire(fichier.read(), structures)
    if erreurs:
        return Response({"detail": "Aucun poste n'a été enregistré : corrigez les lignes indiquées.", "erreurs": erreurs}, status=400)
    creees = corrigees = 0
    utilises: set[int] = set()
    with transaction.atomic():
        for valeurs in valides:
            candidats = PosteTravail.objects.filter(structure=valeurs["structure"], intitule__iexact=valeurs["intitule"]).exclude(pk__in=utilises)
            existant = candidats.filter(titulaire=valeurs["titulaire"]).first() if valeurs["titulaire"] else candidats.filter(titulaire__isnull=True).first()
            if existant is not None:
                existant.emploi, existant.titulaire = valeurs["emploi"], valeurs["titulaire"]
                existant.save()
                corrigees += 1
            else:
                existant = PosteTravail.objects.create(**valeurs)
                creees += 1
            utilises.add(existant.pk)
    return Response({"creees": creees, "corrigees": corrigees}, status=201)
