"""Tableau de la formation, plan, types de formation et prestataires."""

import re
from collections import defaultdict
from datetime import date

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..taches import en_arriere_plan
from ..classeur import habiller
from ..models import (
    BesoinFormation,
    InscriptionFormation,
    EntiteTutelle,
    PlanFormation,
    Prestataire,
    PublicFormation,
    SessionFormation,
    TypeFormation,
)
from .collecte_besoins import _besoin_row, _collecte_row
from .socle import ETAT_INSCRIPTION, ETAT_SESSION, EXERCICE, Invalide, _date, _entier, _erreur, _structure_agent, _texte, etat_inscription, etat_session


def _type_row(item: TypeFormation) -> dict:
    return {
        "code": item.code,
        "libelle": item.libelle,
        "ordre": item.ordre,
        "publics": [public.libelle for public in item.publics.all()],
        "piece_requise": item.piece_requise,
        "piece_libelle": item.piece_libelle,
        "sessions": item.sessions.count(),
    }


def _prestataire_row(item: Prestataire) -> dict:
    aujourd_hui = timezone.localdate()
    return {
        "id": item.id,
        "nom": item.nom,
        "categorie": item.categorie,
        "categorie_libelle": item.get_categorie_display(),
        "specialites": item.specialites,
        "ville": item.ville,
        "contact_nom": item.contact_nom,
        "contact_email": item.contact_email,
        "contact_telephone": item.contact_telephone,
        "convention_debut": item.convention_debut.isoformat() if item.convention_debut else None,
        "convention_fin": item.convention_fin.isoformat() if item.convention_fin else None,
        "convention_valide": bool(item.convention_fin and item.convention_fin >= aujourd_hui),
        "actif": item.actif,
        "sessions": item.sessions.count(),
        "heures": sum(s.heures for s in item.sessions.all() if s.cloturee_le),
    }


def _inscription_row(item: InscriptionFormation) -> dict:
    demande = item.demande
    agent = demande.agent
    etat = etat_inscription(item)
    return {
        "id": item.id,
        "reference": demande.reference,
        "etat": etat,
        "etat_libelle": ETAT_INSCRIPTION[etat],
        "etape": demande.etape,
        "deposee_le": demande.depose_le.isoformat(),
        "present": item.present,
        "note_satisfaction": item.note_satisfaction,
        "piece": bool(item.fichier),
        "session": {"code": item.session.code, "libelle": item.session.libelle},
        "agent": {
            "matricule": agent.matricule,
            "nom_complet": agent.nom_complet,
            "initiales": agent.initiales,
            "fonction": getattr(agent, "fonction", "") or agent.corps,
            "structure": _structure_agent(agent),
        },
    }


def _session_row(item: SessionFormation, aujourd_hui: date) -> dict:
    inscriptions = list(item.inscriptions.all())
    etats = [etat_inscription(i) for i in inscriptions]
    retenues = sum(1 for e in etats if e == "retenue")
    occupees = sum(1 for e in etats if e in {"visa_drh", "retenue"})
    notes = [i.note_satisfaction for i in inscriptions if i.note_satisfaction]
    presents = [i.present for i in inscriptions if etat_inscription(i) == "retenue"]
    etat = etat_session(item, aujourd_hui)
    return {
        "code": item.code,
        "libelle": item.libelle,
        "objectif": item.objectif,
        "cadre_budgetaire": item.cadre_budgetaire,
        "cadre": item.cadre,
        "cadre_libelle": item.get_cadre_display(),
        "zone": SessionFormation.zone_du_cadre(item.cadre),
        "zone_libelle": item.zone_libelle,
        "type": item.type_formation.code,
        "type_libelle": item.type_formation.libelle,
        "etat": etat,
        "etat_libelle": ETAT_SESSION[etat],
        "ouverte": item.ouverte,
        "inscriptions_fin": item.inscriptions_fin.isoformat() if item.inscriptions_fin else None,
        "prestataire": {"id": item.prestataire.id, "nom": item.prestataire.nom} if item.prestataire else None,
        "lieu": item.lieu,
        "formateur": item.formateur,
        "date_debut": item.date_debut.isoformat() if item.date_debut else None,
        "date_fin": item.date_fin.isoformat() if item.date_fin else None,
        "heures": item.heures,
        "places": item.places,
        "cout_participant": item.cout_participant,
        "motif_annulation": item.motif_annulation,
        "cloturee_le": item.cloturee_le.isoformat() if item.cloturee_le else None,
        "candidatures": len(inscriptions),
        "a_traiter": sum(1 for e in etats if e == "controle_sd"),
        "occupees": occupees,
        "retenues": retenues,
        "presents": sum(1 for p in presents if p),
        "emargement_complet": all(p is not None for p in presents) and bool(presents),
        "satisfaction": round(sum(notes) / len(notes), 2) if notes else None,
        "engage": item.cout_participant * occupees if not item.annulee else 0,
    }


def _sessions():
    return SessionFormation.objects.select_related("type_formation", "prestataire").prefetch_related("inscriptions__demande__agent")


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def tableau(request):
    """Tout l'écran de la sous-direction, calculé depuis la base."""
    aujourd_hui = timezone.localdate()
    plan = PlanFormation.objects.filter(annee=EXERCICE).first()
    sessions = [_session_row(s, aujourd_hui) for s in _sessions()]
    inscriptions = [
        _inscription_row(i)
        for i in InscriptionFormation.objects.select_related("demande__agent", "session").order_by("-demande__depose_le", "-id")
    ]
    besoins = BesoinFormation.objects.filter(annee=EXERCICE).select_related("structure", "type_formation", "session", "agent")
    types = TypeFormation.objects.prefetch_related("publics", "sessions")

    engage = sum(s["engage"] for s in sessions)
    formes = sum(s["presents"] for s in sessions if s["etat"] == "terminee")
    notes = [i["note_satisfaction"] for i in inscriptions if i["note_satisfaction"]]
    par_type: dict[str, int] = defaultdict(int)
    for s in sessions:
        par_type[s["type"]] += s["engage"]

    recensement = []
    for t in types:
        lignes = [b for b in besoins if b.type_formation_id == t.id]
        if not lignes:
            continue
        recensement.append(
            {
                "type": t.code,
                "libelle": t.libelle,
                "besoins": len(lignes),
                "structures": len({b.structure_id for b in lignes}),
                "effectif": sum(b.effectif for b in lignes),
                "couverts": sum(1 for b in lignes if b.statut == BesoinFormation.Statut.COUVERT),
            }
        )

    return Response(
        {
            "exercice": EXERCICE,
            "plan": {"annee": EXERCICE, "dotation": plan.dotation if plan else 0, "objectif_agents": plan.objectif_agents if plan else 0},
            "indicateurs": {
                "engage": engage,
                "formes": formes,
                "sessions": len([s for s in sessions if s["etat"] != "annulee"]),
                "sessions_ouvertes": len([s for s in sessions if s["etat"] == "inscriptions_ouvertes"]),
                "sessions_en_cours": len([s for s in sessions if s["etat"] == "en_cours"]),
                "candidatures_a_traiter": len([i for i in inscriptions if i["etat"] == "controle_sd"]),
                "satisfaction": round(sum(notes) / len(notes), 2) if notes else None,
                "evaluations": len(notes),
                "prestataires_actifs": Prestataire.objects.filter(actif=True).count(),
            },
            "budget_par_type": [
                {"type": t.code, "libelle": t.libelle, "montant": par_type.get(t.code, 0)} for t in types if par_type.get(t.code)
            ],
            "recensement": recensement,
            "types": [_type_row(t) for t in types],
            "sessions": sessions,
            "inscriptions": inscriptions,
            "prestataires": [_prestataire_row(p) for p in Prestataire.objects.prefetch_related("sessions")],
            "besoins": [_besoin_row(b) for b in besoins],
            "collecte": _collecte_row(),
            "cadres": [
                {"code": code, "libelle": libelle, "zone": SessionFormation.zone_du_cadre(code), "zone_libelle": SessionFormation.ZONES[SessionFormation.zone_du_cadre(code)]}
                for code, libelle in SessionFormation.CADRES
            ],
            "structures": [{"id": e.id, "nom": e.nom} for e in EntiteTutelle.objects.exclude(niveau="ministere").order_by("ordre", "nom")],
        }
    )


@api_view(["PUT"])
@permission_classes([IsAuthenticated])
def plan(request):
    try:
        dotation = _entier(request.data, "dotation", "dotation", 0, 10**13)
        objectif = _entier(request.data, "objectif_agents", "objectif d'agents à former", 0, 100_000)
    except Invalide as exc:
        return _erreur(exc.message)
    PlanFormation.objects.update_or_create(annee=EXERCICE, defaults={"dotation": dotation, "objectif_agents": objectif})
    return Response({"annee": EXERCICE, "dotation": dotation, "objectif_agents": objectif})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@en_arriere_plan("Plan de formation")
def export_plan(request):
    """Plan de formation en classeur Excel coloré."""
    aujourd_hui = timezone.localdate()
    lignes = []
    for session in _sessions():
        ligne = _session_row(session, aujourd_hui)
        lignes.append([
            session.code,
            session.libelle,
            session.type_formation.libelle,
            ligne["etat_libelle"],
            session.date_debut.strftime("%d/%m/%Y") if session.date_debut else "",
            session.date_fin.strftime("%d/%m/%Y") if session.date_fin else "",
            session.heures,
            session.lieu,
            session.prestataire.nom if session.prestataire else "",
            session.places,
            ligne["retenues"],
            session.cout_participant,
            ligne["engage"],
        ])
    contenu = habiller([{
        "nom": "Plan",
        "titre": f"SIGRH  ·  Plan de formation {EXERCICE}",
        "sous_titre": "Modules, places, retenus et montants engagés.",
        "notice": "Les montants sont en francs CFA. Une ligne correspond à un module du plan.",
        "lignes": [[
            "Code", "Module", "Type", "État", "Début", "Fin", "Heures", "Lieu", "Prestataire",
            "Places", "Retenus", "Coût par participant (FCFA)", "Montant engagé (FCFA)",
        ], *lignes],
        "paysage": True,
    }])
    reponse = HttpResponse(contenu, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    reponse["Content-Disposition"] = f'attachment; filename="plan-formation-{EXERCICE}.xlsx"'
    return reponse


def _lire_type(data) -> dict:
    libelle = _texte(data, "libelle", "intitulé du cycle", 160, obligatoire=True)
    publics = data.get("publics") or []
    if not isinstance(publics, list):
        raise Invalide("Les publics concernés doivent être une liste.")
    publics = [str(p).strip() for p in publics if str(p).strip()]
    if any(len(p) > 160 for p in publics):
        raise Invalide("Un public concerné dépasse 160 caractères.")
    piece = bool(data.get("piece_requise"))
    piece_libelle = _texte(data, "piece_libelle", "pièce exigée", 160, obligatoire=piece)
    return {"libelle": libelle, "publics": publics, "piece_requise": piece, "piece_libelle": piece_libelle if piece else ""}


def _enregistrer_publics(item: TypeFormation, publics: list[str]) -> None:
    item.publics.all().delete()
    PublicFormation.objects.bulk_create([PublicFormation(type_formation=item, libelle=p, ordre=i) for i, p in enumerate(publics, 1)])


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def creer_type(request):
    try:
        valeurs = _lire_type(request.data)
        code = _texte(request.data, "code", "code", 40, obligatoire=True).upper()
    except Invalide as exc:
        return _erreur(exc.message)
    if not re.fullmatch(r"[A-Z0-9-]{2,40}", code):
        return _erreur("Le code doit contenir de 2 à 40 lettres majuscules, chiffres ou tirets.")
    if TypeFormation.objects.filter(code=code).exists():
        return _erreur(f"Le code « {code} » existe déjà.", 409)
    with transaction.atomic():
        ordre = (TypeFormation.objects.order_by("-ordre").values_list("ordre", flat=True).first() or 0) + 1
        item = TypeFormation.objects.create(code=code, libelle=valeurs["libelle"], ordre=ordre, piece_requise=valeurs["piece_requise"], piece_libelle=valeurs["piece_libelle"])
        _enregistrer_publics(item, valeurs["publics"])
    return Response(_type_row(item), status=201)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def type_formation(request, code: str):
    item = get_object_or_404(TypeFormation, code=code)
    if request.method == "DELETE":
        if item.sessions.exists() or item.besoins.exists():
            return _erreur("Ce cycle est utilisé par des modules ou des besoins : retirez-les d'abord.", 409)
        item.delete()
        return Response(status=204)
    try:
        valeurs = _lire_type(request.data)
    except Invalide as exc:
        return _erreur(exc.message)
    with transaction.atomic():
        item.libelle, item.piece_requise, item.piece_libelle = valeurs["libelle"], valeurs["piece_requise"], valeurs["piece_libelle"]
        item.save()
        _enregistrer_publics(item, valeurs["publics"])
    return Response(_type_row(item))


def _lire_prestataire(data) -> dict:
    categorie = str(data.get("categorie") or "")
    if categorie not in Prestataire.Categorie.values:
        raise Invalide("Choisissez la catégorie du prestataire.")
    email = _texte(data, "contact_email", "courriel", 254)
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise Invalide("Le courriel du contact n'est pas valide.")
    debut = _date(data, "convention_debut", "début de convention")
    fin = _date(data, "convention_fin", "fin de convention")
    if debut and fin and fin < debut:
        raise Invalide("La fin de convention précède son début.")
    return {
        "nom": _texte(data, "nom", "nom", 160, obligatoire=True),
        "categorie": categorie,
        "specialites": _texte(data, "specialites", "spécialités", 240),
        "ville": _texte(data, "ville", "ville", 80),
        "contact_nom": _texte(data, "contact_nom", "contact", 120),
        "contact_email": email,
        "contact_telephone": _texte(data, "contact_telephone", "téléphone", 40),
        "convention_debut": debut,
        "convention_fin": fin,
        "actif": bool(data.get("actif", True)),
    }


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def creer_prestataire(request):
    try:
        valeurs = _lire_prestataire(request.data)
    except Invalide as exc:
        return _erreur(exc.message)
    if Prestataire.objects.filter(nom__iexact=valeurs["nom"]).exists():
        return _erreur("Un prestataire porte déjà ce nom.", 409)
    item = Prestataire.objects.create(**valeurs)
    return Response(_prestataire_row(item), status=201)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def prestataire(request, pk: int):
    item = get_object_or_404(Prestataire, pk=pk)
    if request.method == "DELETE":
        if item.sessions.exists():
            return _erreur("Ce prestataire a dispensé des modules : désactivez-le plutôt que de le supprimer.", 409)
        item.delete()
        return Response(status=204)
    try:
        valeurs = _lire_prestataire(request.data)
    except Invalide as exc:
        return _erreur(exc.message)
    if Prestataire.objects.filter(nom__iexact=valeurs["nom"]).exclude(pk=pk).exists():
        return _erreur("Un prestataire porte déjà ce nom.", 409)
    for champ, valeur in valeurs.items():
        setattr(item, champ, valeur)
    item.save()
    return Response(_prestataire_row(item))
