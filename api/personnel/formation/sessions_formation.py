"""Sessions de formation et inscriptions des agents."""


from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from ..models import (
    Agent,
    BesoinFormation,
    Formation,
    InscriptionFormation,
    Notification,
    Prestataire,
    SessionFormation,
    TypeFormation,
    VisaDemande,
)
from .catalogue import _inscription_row, _session_row, _sessions
from .collecte_besoins import _notifier_agents, _type_par_defaut
from .socle import Invalide, _date, _entier, _erreur, _occupees, _slug, _texte, etat_inscription


def _lire_session(data, actuel: SessionFormation | None = None) -> dict:
    # Le cycle ne se choisit plus à la planification : un module garde le sien, sinon il prend le cycle par défaut.
    code_cycle = str(data.get("type") or "").strip()
    if code_cycle:
        type_formation = TypeFormation.objects.filter(code=code_cycle).first()
        if type_formation is None:
            raise Invalide("Ce cycle de formation est inconnu.")
    else:
        type_formation = actuel.type_formation if actuel else _type_par_defaut()
    if type_formation is None:
        raise Invalide("Aucun cycle de formation n'est défini : créez-en un avant de planifier un module.")
    prestataire = None
    if data.get("prestataire"):
        prestataire = Prestataire.objects.filter(pk=data.get("prestataire")).first()
        if prestataire is None:
            raise Invalide("Le prestataire choisi est inconnu.")
    debut = _date(data, "date_debut", "date de début")
    fin = _date(data, "date_fin", "date de fin")
    if debut and fin and fin < debut:
        raise Invalide("La date de fin précède la date de début.")
    if fin and not debut:
        raise Invalide("Indiquez la date de début.")
    return {
        "type_formation": type_formation,
        "libelle": _texte(data, "libelle", "intitulé du module", 160, obligatoire=True),
        "objectif": _texte(data, "objectif", "objectif", 240),
        "cadre_budgetaire": _texte(data, "cadre_budgetaire", "cadre budgétaire", 160),
        "cadre": _cadre(data, actuel),
        "prestataire": prestataire,
        "lieu": _texte(data, "lieu", "lieu", 160),
        "formateur": _texte(data, "formateur", "formateur", 160),
        "date_debut": debut,
        "date_fin": fin,
        "heures": _entier(data, "heures", "volume horaire", 0, 2000),
        "places": _entier(data, "places", "nombre de places", 1, 1000),
        # Le coût par participant ne se saisit plus : il reste celui du module, ou zéro.
        "cout_participant": _entier(data, "cout_participant", "coût par participant", 0, 10**10) if data.get("cout_participant") not in (None, "") else (actuel.cout_participant if actuel else 0),
    }


def _cadre(data, actuel: SessionFormation | None = None) -> str:
    """Comment le module est organisé : en interne par le ministère, avec des partenaires techniques, hors du pays…"""
    choisi = str(data.get("cadre") or "").strip()
    if not choisi:
        return actuel.cadre if actuel and actuel.cadre else "ci_ministere"
    if choisi not in {code for code, _libelle in SessionFormation.CADRES}:
        raise Invalide("Choisissez l'organisation de la formation dans la liste.")
    return choisi


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def creer_session(request):
    try:
        valeurs = _lire_session(request.data)
    except Invalide as exc:
        return _erreur(exc.message)
    base = _slug(valeurs["libelle"])
    code, n = base, 2
    while SessionFormation.objects.filter(code=code).exists():
        code, n = f"{base}-{n}", n + 1
    session = SessionFormation.objects.create(code=code, **valeurs)
    _couvrir_besoins(session, request.data.get("besoins"))
    return Response(_session_row(_sessions().get(pk=session.pk), timezone.localdate()), status=201)


def _couvrir_besoins(session: SessionFormation, identifiants) -> None:
    if isinstance(identifiants, list) and identifiants:
        BesoinFormation.objects.filter(pk__in=identifiants).update(session=session, statut=BesoinFormation.Statut.COUVERT)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def session(request, code: str):
    item = get_object_or_404(SessionFormation, code=code)
    if request.method == "DELETE":
        if item.inscriptions.exists():
            return _erreur("Des agents ont candidaté à ce module : annulez-le plutôt que de le supprimer.", 409)
        BesoinFormation.objects.filter(session=item).update(session=None, statut=BesoinFormation.Statut.RETENU)
        try:
            item.delete()
        except ProtectedError:
            return _erreur("Ce module est référencé ailleurs et ne peut pas être supprimé.", 409)
        return Response(status=204)
    if item.cloturee_le or item.annulee:
        return _erreur("Un module terminé ou annulé ne se modifie plus.", 409)
    try:
        valeurs = _lire_session(request.data, item)
    except Invalide as exc:
        return _erreur(exc.message)
    if valeurs["places"] < _occupees(item):
        return _erreur(f"{_occupees(item)} places sont déjà attribuées : le nombre de places ne peut pas être inférieur.", 409)
    for champ, valeur in valeurs.items():
        setattr(item, champ, valeur)
    item.save()
    _couvrir_besoins(item, request.data.get("besoins"))
    return Response(_session_row(_sessions().get(pk=item.pk), timezone.localdate()))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def action_session(request, code: str, action: str):
    """ouvrir / fermer les inscriptions, annuler (motif obligatoire), cloturer (émargement complet)."""
    item = get_object_or_404(_sessions(), code=code)
    aujourd_hui = timezone.localdate()
    if item.annulee or item.cloturee_le:
        return _erreur("Ce module est déjà terminé ou annulé.", 409)

    if action == "ouvrir":
        if not item.date_debut:
            return _erreur("Planifiez les dates du module avant d'ouvrir les inscriptions.", 409)
        try:
            jusqu_au = _date(request.data, "inscriptions_fin", "fin des inscriptions")
        except Invalide as exc:
            return _erreur(exc.message)
        item.ouverte, item.ouverte_le, item.inscriptions_fin = True, item.ouverte_le or aujourd_hui, jusqu_au
        item.save(update_fields=["ouverte", "ouverte_le", "inscriptions_fin"])
        _notifier_agents(
            "Inscriptions ouvertes à un module",
            f"Vous pouvez vous inscrire à « {item.libelle} » depuis votre profil.",
            urgente=True,
        )
    elif action == "fermer":
        item.ouverte = False
        item.save(update_fields=["ouverte"])
    elif action == "annuler":
        motif = str(request.data.get("motif") or "").strip()
        if not motif:
            return _erreur("Indiquez le motif de l'annulation : il est communiqué aux candidats.")
        if len(motif) > 240:
            return _erreur("Le motif dépasse 240 caractères.")
        with transaction.atomic():
            item.annulee, item.ouverte, item.motif_annulation = True, False, motif
            item.save(update_fields=["annulee", "ouverte", "motif_annulation"])
            for inscription in item.inscriptions.all():
                if etat_inscription(inscription) != "refusee":
                    _refuser(inscription, f"Module annulé : {motif}", request.user)
            BesoinFormation.objects.filter(session=item).update(session=None, statut=BesoinFormation.Statut.RETENU)
    elif action == "cloturer":
        retenues = [i for i in item.inscriptions.all() if etat_inscription(i) == "retenue"]
        if not retenues:
            return _erreur("Aucun participant retenu : annulez le module plutôt que de le clôturer.", 409)
        manquants = [i for i in retenues if i.present is None]
        if manquants:
            return _erreur(f"Renseignez la présence de {len(manquants)} participant{'s' if len(manquants) > 1 else ''} avant de clôturer.", 409)
        organisme = item.prestataire.nom if item.prestataire else "Direction de la formation continue"
        with transaction.atomic():
            item.cloturee_le, item.ouverte = aujourd_hui, False
            item.save(update_fields=["cloturee_le", "ouverte"])
            # La formation suivie entre dans le dossier de chaque agent présent.
            for inscription in retenues:
                if inscription.present:
                    Formation.objects.create(
                        agent=inscription.demande.agent,
                        intitule=item.libelle,
                        organisme=organisme,
                        debut=item.date_debut or aujourd_hui,
                        fin=item.date_fin or aujourd_hui,
                        heures=item.heures,
                        statut="Terminée",
                        certification=f"Attestation de formation {item.code.upper()}",
                    )
    else:
        return _erreur("Action inconnue.", 404)
    return Response(_session_row(_sessions().get(pk=item.pk), aujourd_hui))


def _refuser(inscription: InscriptionFormation, motif: str, acteur) -> None:
    demande = inscription.demande
    aujourd_hui = timezone.localdate()
    nom = acteur.get_full_name() or acteur.username
    VisaDemande.objects.filter(demande=demande, ordre=3).update(
        avis="Défavorable", commentaire=motif, date=aujourd_hui, titulaire=nom, fonction="Sous-direction de la formation continue"
    )
    VisaDemande.objects.filter(demande=demande, avis="En attente").exclude(ordre=3).update(avis="Sans objet")
    demande.etape, demande.responsable, demande.echeance = "Rejetée : SD Formation Continue", motif[:140], "Clôturée"
    demande.save(update_fields=["etape", "responsable", "echeance"])
    compte = User.objects.filter(username=demande.agent.matricule).first()
    if compte is not None:
        Notification.objects.create(
            destinataire=compte, categorie=Notification.Categorie.DEMANDE, titre="Candidature non retenue",
            message=f"{inscription.session.libelle} : {motif}", lien=f"/app/dossiers/{demande.agent.matricule}?onglet=formation",
            creee_le=timezone.now(),
        )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def refuser_inscription(request, pk: int):
    inscription = get_object_or_404(InscriptionFormation.objects.select_related("demande__agent", "session"), pk=pk)
    if etat_inscription(inscription) in {"retenue", "refusee"}:
        return _erreur("Cette candidature est déjà tranchée.", 409)
    motif = str(request.data.get("motif") or "").strip()
    if not motif:
        return _erreur("Indiquez le motif du refus : il est communiqué à l'agent.")
    if len(motif) > 240:
        return _erreur("Le motif dépasse 240 caractères.")
    with transaction.atomic():
        _refuser(inscription, motif, request.user)
    return Response(_inscription_row(inscription))


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def emarger(request, pk: int):
    """Présence et satisfaction d'un participant retenu, pendant ou après la session."""
    inscription = get_object_or_404(InscriptionFormation.objects.select_related("demande__agent", "session"), pk=pk)
    if etat_inscription(inscription) != "retenue":
        return _erreur("Seuls les participants retenus s'émargent.", 409)
    if inscription.session.cloturee_le:
        return _erreur("Le module est clôturé : l'émargement est figé.", 409)
    champs = []
    if "present" in request.data:
        valeur = request.data.get("present")
        if valeur not in (True, False, None):
            return _erreur("La présence vaut vrai, faux ou vide.")
        inscription.present = valeur
        champs.append("present")
    if "note_satisfaction" in request.data:
        note = request.data.get("note_satisfaction")
        if note is not None and (not isinstance(note, int) or not 1 <= note <= 5):
            return _erreur("La note de satisfaction va de 1 à 5.")
        inscription.note_satisfaction = note
        champs.append("note_satisfaction")
    if champs:
        inscription.save(update_fields=champs)
    return Response(_inscription_row(inscription))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def inscrire_agents(request, code: str):
    """La SD inscrit des agents à un module ouvert : chaque candidature entre dans le circuit."""
    from ..inscriptions import inscrire

    matricules = request.data.get("matricules")
    if not isinstance(matricules, list) or not matricules:
        return _erreur("Choisissez au moins un agent.")
    resultats = []
    for matricule in matricules[:50]:
        agent = Agent.objects.filter(matricule=str(matricule)).first()
        if agent is None:
            resultats.append({"matricule": matricule, "ok": False, "message": "Agent introuvable."})
            continue
        erreur = inscrire(agent, code)
        resultats.append({"matricule": agent.matricule, "nom": agent.nom_complet, "ok": erreur is None, "message": erreur or "Candidature transmise au chef de service."})
    return Response({"resultats": resultats, "inscrits": sum(1 for r in resultats if r["ok"])})
