"""Circuits, habilitations et configuration des éléments."""


from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..models import (
    Demande,
    FonctionHabilitation,
    Profil,
    EtapeCircuit,
    ModuleHabilitation,
    ParcoursEtape,
    RoleMatrice,
    CircuitValidation,
)
from ..circuits_config import enregistrer, lister
from ..present import (
    demande_row,
)
from .socle import EXERCICE


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def circuits(_request):
    demandes = Demande.objects.select_related("agent")
    return Response(
        {
            "exercice": EXERCICE,
            "etapes": [
                {
                    "ordre": etape.ordre,
                    "titre": etape.titre,
                    "compteur": etape.compteur,
                    "detail": etape.detail,
                }
                for etape in EtapeCircuit.objects.all()
            ],
            "parcours": [
                {
                    "ordre": etape.ordre,
                    "acteur": etape.acteur,
                    "titre": etape.titre,
                    "texte": etape.texte,
                    "metas": etape.metas,
                }
                for etape in ParcoursEtape.objects.all()
            ],
            "demandes": [demande_row(item) for item in demandes],
            "matrice": _matrice(),
        }
    )


NIVEAUX_HABILITATION = {"lecture", "saisie", "validation", "refus"}


# Fonctions connues de chaque module. Celles déjà posées n'apparaissent plus dans la liste.
CATALOGUE_FONCTIONS = {
    "Dossier Agent": (
        "Consultation du dossier",
        "Identité et coordonnées",
        "Pièces et actes",
        "Notations et évaluations",
        "Visite médicale",
        "Affiliation CGRAE",
    ),
    "Carrières & Actes": (
        "Accueil",
        "Situation administrative",
        "Absences",
        "Congés",
        "Procédures disciplinaires",
        "Fin de carrière",
        "Actes de carrière",
        "Avancements",
        "Mutations",
    ),
    "Social & Santé": (
        "Action sociale",
        "Demandes d'aide",
        "Prêts et fonds de solidarité",
        "Quotité cessible",
        "Secours médical",
        "Prestations",
    ),
    "Formations": (
        "Formation continue",
        "Plan et sessions",
        "Inscriptions",
        "Besoins de formation",
        "Candidatures",
        "Prestataires",
        "Passeport de formation",
        "Évaluations",
    ),
    "Statistiques & RBAC": (
        "Statistiques",
        "Circuits et habilitations",
        "Habilitations",
        "Comptes utilisateurs",
        "Structures du ministère",
        "Communication",
        "Exports",
        "Compositions",
        "Tableau de bord",
    ),
    "GPEC": (
        "GPEC",
        "Expression des besoins",
        "Recrutement",
    ),
}


COLONNES_INITIALES = (
    "Dossier Agent",
    "Carrières & Actes",
    "Social & Santé",
    "Formations",
    "Statistiques & RBAC",
)


def _colonnes() -> list[ModuleHabilitation]:
    colonnes = list(ModuleHabilitation.objects.prefetch_related("fonctions"))
    if colonnes:
        return colonnes
    return [
        ModuleHabilitation(ordre=ordre, libelle=libelle)
        for ordre, libelle in enumerate(COLONNES_INITIALES, start=1)
    ]


def _droits_alignes(droits, taille: int) -> list[str]:
    valeurs = [item if item in NIVEAUX_HABILITATION else "refus" for item in (droits or [])]
    if len(valeurs) < taille:
        valeurs += ["refus"] * (taille - len(valeurs))
    return valeurs[:taille]


def _precisions(role: RoleMatrice) -> dict[str, str]:
    return {
        str(cle): valeur
        for cle, valeur in (role.precisions or {}).items()
        if valeur in NIVEAUX_HABILITATION
    }


def _disponibles(module: ModuleHabilitation) -> list[str]:
    presentes = {item.libelle.casefold() for item in module.fonctions.all()} if module.pk else set()
    return [nom for nom in CATALOGUE_FONCTIONS.get(module.libelle, ()) if nom.casefold() not in presentes]


def _matrice() -> dict:
    colonnes = _colonnes()
    fonctions = {
        module.pk: [{"id": item.pk, "libelle": item.libelle} for item in module.fonctions.all()]
        for module in colonnes
        if module.pk
    }
    return {
        "colonnes": [item.libelle for item in colonnes],
        "fonctions": [fonctions.get(item.pk, []) for item in colonnes],
        "disponibles": [_disponibles(item) for item in colonnes],
        "roles": [
            {
                "id": role.pk,
                "role": role.role,
                "description": role.description,
                "icone": role.icone,
                "droits": _droits_alignes(role.droits, len(colonnes)),
                "precisions": _precisions(role),
            }
            for role in RoleMatrice.objects.all()
        ],
    }


def _texte_habilitation(valeur, libelle: str, taille: int) -> tuple[str | None, str | None]:
    texte = " ".join(str(valeur or "").split())
    if not texte:
        return None, f"Indiquez {libelle}."
    if len(texte) > taille:
        return None, f"{libelle.capitalize()} dépasse {taille} caractères."
    return texte, None


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def habilitation_cellule(request):
    try:
        index = int(request.data.get("colonne"))
    except (TypeError, ValueError):
        return Response({"detail": "Choisissez un module."}, status=400)
    droit = str(request.data.get("droit") or "")
    if droit not in NIVEAUX_HABILITATION:
        return Response({"detail": "Le niveau est lecture, saisie, validation ou accès refusé."}, status=400)
    colonnes = list(ModuleHabilitation.objects.all())
    if index < 0 or index >= len(colonnes):
        return Response({"detail": "Ce module n'est pas dans la matrice."}, status=400)
    role = RoleMatrice.objects.filter(pk=request.data.get("role")).first()
    if role is None:
        return Response({"detail": "Ce rôle n'est pas dans la matrice."}, status=404)
    droits = _droits_alignes(role.droits, len(colonnes))
    droits[index] = droit
    role.droits = droits
    role.save(update_fields=["droits"])
    return Response(_matrice())


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def habilitation_role(request):
    nom, erreur = _texte_habilitation(request.data.get("role"), "le nom du rôle", 80)
    if erreur:
        return Response({"detail": erreur}, status=400)
    description, erreur = _texte_habilitation(request.data.get("description") or "Rôle du ministère", "la description", 180)
    if erreur:
        return Response({"detail": erreur}, status=400)
    if RoleMatrice.objects.filter(role__iexact=nom).exists():
        return Response({"detail": "Ce rôle existe déjà."}, status=400)
    ordre = (RoleMatrice.objects.order_by("-ordre").values_list("ordre", flat=True).first() or 0) + 1
    RoleMatrice.objects.create(
        ordre=ordre,
        role=nom,
        description=description,
        icone="badge",
        droits=["refus"] * ModuleHabilitation.objects.count(),
        superieurs=[],
    )
    return Response(_matrice(), status=201)


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def habilitation_role_detail(request, pk: int):
    role = get_object_or_404(RoleMatrice, pk=pk)
    nom, erreur = _texte_habilitation(request.data.get("role"), "le nom du rôle", 80)
    if erreur:
        return Response({"detail": erreur}, status=400)
    description, erreur = _texte_habilitation(request.data.get("description"), "la description", 180)
    if erreur:
        return Response({"detail": erreur}, status=400)
    if RoleMatrice.objects.filter(role__iexact=nom).exclude(pk=role.pk).exists():
        return Response({"detail": "Ce rôle existe déjà."}, status=400)
    if nom != role.role:
        Profil.objects.filter(role=role.role).update(role=nom)
    role.role = nom
    role.description = description
    role.save(update_fields=["role", "description"])
    return Response(_matrice())


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def habilitation_module(request):
    libelle, erreur = _texte_habilitation(request.data.get("libelle"), "le nom du module", 80)
    if erreur:
        return Response({"detail": erreur}, status=400)
    if ModuleHabilitation.objects.filter(libelle__iexact=libelle).exists():
        return Response({"detail": "Ce module existe déjà."}, status=400)
    ordre = (ModuleHabilitation.objects.order_by("-ordre").values_list("ordre", flat=True).first() or 0) + 1
    ModuleHabilitation.objects.create(ordre=ordre, libelle=libelle)
    taille = ModuleHabilitation.objects.count()
    for role in RoleMatrice.objects.all():
        role.droits = _droits_alignes(role.droits, taille)
        role.save(update_fields=["droits"])
    return Response(_matrice(), status=201)


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def habilitation_precision(request):
    role = RoleMatrice.objects.filter(pk=request.data.get("role")).first()
    if role is None:
        return Response({"detail": "Ce rôle n'est pas dans la matrice."}, status=404)
    fonction = FonctionHabilitation.objects.filter(pk=request.data.get("fonction")).first()
    if fonction is None:
        return Response({"detail": "Cette fonction n'est pas dans le module."}, status=404)
    droit = request.data.get("droit")
    precisions = _precisions(role)
    if droit in (None, "", "herite"):
        precisions.pop(str(fonction.pk), None)
    elif droit not in NIVEAUX_HABILITATION:
        return Response({"detail": "Le niveau est lecture, saisie, validation ou accès refusé."}, status=400)
    else:
        precisions[str(fonction.pk)] = droit
    role.precisions = precisions
    role.save(update_fields=["precisions"])
    return Response(_matrice())


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def habilitation_fonction(request):
    module = ModuleHabilitation.objects.filter(libelle=str(request.data.get("module") or "")).first()
    if module is None:
        return Response({"detail": "Choisissez un module."}, status=400)
    demande = " ".join(str(request.data.get("libelle") or "").split())
    libelle = next((nom for nom in CATALOGUE_FONCTIONS.get(module.libelle, ()) if nom.casefold() == demande.casefold()), None)
    if libelle is None:
        return Response({"detail": "Choisissez une fonction proposée pour cette section."}, status=400)
    if module.fonctions.filter(libelle__iexact=libelle).exists():
        return Response({"detail": "Cette fonction est déjà dans la section."}, status=400)
    ordre = (module.fonctions.order_by("-ordre").values_list("ordre", flat=True).first() or 0) + 1
    FonctionHabilitation.objects.create(module=module, ordre=ordre, libelle=libelle)
    return Response(_matrice(), status=201)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def habilitation_fonction_detail(_request, pk: int):
    fonction = get_object_or_404(FonctionHabilitation, pk=pk)
    cle = str(fonction.pk)
    fonction.delete()
    for role in RoleMatrice.objects.all():
        precisions = _precisions(role)
        if cle in precisions:
            precisions.pop(cle)
            role.precisions = precisions
            role.save(update_fields=["precisions"])
    return Response(_matrice())


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def configuration_circuits(request):
    if request.method == "GET":
        return Response(lister())
    circuit, erreur = enregistrer(request.data)
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(circuit, status=201)


@api_view(["PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def configuration_circuit(request, pk: int):
    """Modifie un circuit (PUT), l'active / le désactive (PATCH), ou le supprime (DELETE, seulement une fois désactivé)."""
    from ..circuits_config import _circuit, basculer

    circuit = get_object_or_404(CircuitValidation, pk=pk)
    if request.method == "DELETE":
        if circuit.actif:
            return Response({"detail": "Désactivez d'abord ce circuit : son retrait se fait ensuite."}, status=409)
        circuit.delete()
        return Response(status=204)
    if request.method == "PATCH":
        if not isinstance(request.data.get("actif"), bool):
            return Response({"detail": "Indiquez si le circuit est actif."}, status=400)
        return Response(_circuit(basculer(circuit, request.data["actif"])))
    circuit, erreur = enregistrer(request.data, circuit)
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(circuit)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def configuration_elements(request, famille: str):
    """Ajoute un congé (ou une sous-rubrique) ou une absence à la liste proposée aux agents."""
    from ..circuits_config import enregistrer_element

    element, erreur = enregistrer_element(famille, request.data)
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(element, status=201)


@api_view(["PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def configuration_element(request, famille: str, pk: int):
    """Modifie, désactive (PATCH `{actif}`, congés) ou retire un congé ou une absence."""
    from ..circuits_config import _modele, basculer_element, enregistrer_element, supprimer_element

    modele = _modele(famille)
    if modele is None:
        return Response({"detail": "Famille inconnue."}, status=404)
    objet = get_object_or_404(modele, pk=pk)
    if request.method == "PATCH":
        if "defaut" in request.data:
            from ..circuits_config import choisir_defaut

            erreur = choisir_defaut(objet, str(request.data["defaut"]))
            return Response({"detail": erreur}, status=400) if erreur else Response({"ok": True, "defaut_n1": objet.defaut_n1})
        if not isinstance(request.data.get("actif"), bool):
            return Response({"detail": "Indiquez si l'élément est actif."}, status=400)
        erreur = basculer_element(famille, objet, request.data["actif"])
        if erreur:
            return Response({"detail": erreur}, status=409)
        return Response({"ok": True, "actif": objet.actif})
    if request.method == "DELETE":
        erreur = supprimer_element(famille, objet)
        if erreur:
            return Response({"detail": erreur}, status=409)
        return Response({"ok": True})
    element, erreur = enregistrer_element(famille, request.data, objet)
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(element)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def configuration_actes(request):
    """Ajoute un acte que l'agent pourra demander."""
    from ..circuits_config import enregistrer_acte

    acte, erreur = enregistrer_acte(request.data)
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(acte, status=201)


@api_view(["PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser])
def configuration_acte(request, pk: int):
    """Modifie, désactive (PATCH `{actif}`) ou retire un acte demandable."""
    from ..circuits_config import basculer_acte, enregistrer_acte, supprimer_acte
    from ..models import ActeDemandable

    acte = get_object_or_404(ActeDemandable, pk=pk)
    if request.method == "PATCH":
        if "defaut" in request.data:
            from ..circuits_config import choisir_defaut

            erreur = choisir_defaut(acte, str(request.data["defaut"]))
            return Response({"detail": erreur}, status=400) if erreur else Response({"ok": True, "defaut_n1": acte.defaut_n1})
        if not isinstance(request.data.get("actif"), bool):
            return Response({"detail": "Indiquez si l'acte est actif."}, status=400)
        basculer_acte(acte, request.data["actif"])
        return Response({"ok": True, "actif": acte.actif})
    if request.method == "DELETE":
        erreur = supprimer_acte(acte)
        if erreur:
            return Response({"detail": erreur}, status=409)
        return Response({"ok": True})
    donnees, erreur = enregistrer_acte(request.data, acte)
    if erreur:
        return Response({"detail": erreur}, status=400)
    return Response(donnees)
