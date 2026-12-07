"""Dossiers en cours et imputation : le courrier reçu est enregistré, imputé à des agents, suivi jusqu'à son traitement.

Un dossier est un courrier reçu ou une tâche confiée sans courrier (champ `nature`) : même moteur, point de départ différent. Le
courrier s'enregistre (secrétaire, gestionnaire, responsable) avec son expéditeur, sa référence et sa pièce ; la tâche se confie, et
tout compte qui encadre au moins une personne ou un service peut la confier, agent compris. Dans les deux cas on n'impute qu'à ses
collaborateurs et à ses services.

Chaque dossier garde sa chaîne d'imputations (qui l'a imputé à qui, avec quelles instructions, depuis combien de jours) et son journal.
Un dossier est visible de ceux qui y participent : celui qui l'a enregistré, les responsables du suivi et de l'exécution, ceux qui l'ont
imputé et ceux à qui il a été imputé. Le DRH et l'administrateur voient tout. Traité provisoirement, un dossier attend sa suite ;
traité définitivement, il sort du suivi, et s'il est rouvert, c'est un nouveau départ.

Trois automatismes : le dossier se clôt de lui-même quand chacun a rendu sa part (sauf s'il attend une suite ou si la clôture automatique
est désactivée) ; à la date de prochaine relance, ceux qui ont une part ouverte reçoivent un rappel (`rappeler`, lancé par la surveillance
des échéances) ; ceux qui décident du dossier peuvent en corriger les informations après sa création, chaque changement étant journalisé.
"""

from datetime import date
from pathlib import Path

from django.contrib.auth.models import User
from django.db.models import Q
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .communication import EXTENSIONS, TAILLE_MAX, _est_drh
from .dossiers_perimetre import (
    INSTRUCTIONS,
    INSTRUCTIONS_COLONNES,
    au_nom_de,
    cadre_des_responsables,
    cases_valides,
    collaborateurs,
    peut_agir_pour,
    resoudre,
    services,
)
from .dossiers_fiche import construire, contenu
from .models import Agent, DossierEnCours, EntiteTutelle, ImputationDossier, JournalDossier, Notification

S = DossierEnCours.Statut
STATUTS = {item.value: item.label for item in S}
NATURES_JOURNAL = {item.value: item.label for item in JournalDossier.Nature}


def _superviseur(user) -> bool:
    profil = getattr(user, "profil", None)
    return bool(user.is_superuser or _est_drh(user) or (profil is not None and profil.role == "Administrateur"))


def _peut_enregistrer(user) -> bool:
    """Enregistrer un courrier reçu : tout compte qui n'est pas un simple agent (secrétaire, gestionnaire, responsable)."""
    profil = getattr(user, "profil", None)
    return profil is not None and (profil.role != "Agent")


def _peut_confier(user) -> bool:
    """Confier une tâche : quiconque encadre au moins une personne ou un service, agent compris, ainsi que ceux qui enregistrent le courrier."""
    if _peut_enregistrer(user):
        return True
    return getattr(user, "profil", None) is not None and (collaborateurs(user).exists() or bool(services(user)))


def _est_tache(dossier: DossierEnCours) -> bool:
    return dossier.nature == DossierEnCours.Nature.TACHE


# Les agents de ces structures (et de celles qu'elles contiennent) suivent tous les dossiers non confidentiels.
STRUCTURES_SUIVI_GENERAL = ("drh", "sous-direction-du-personnel")


def _suivi_general(user) -> bool:
    """Rattaché à la DRH ou à la sous-direction du personnel (DAAF), par son compte ou par sa fiche d'agent."""
    from .rattachement import structure_de, structures_par_nom, structures_sous

    ids = structures_sous(EntiteTutelle.objects.filter(code__in=STRUCTURES_SUIVI_GENERAL))
    profil = getattr(user, "profil", None)
    if profil is not None and ({profil.structure_id, profil.interim_id} & ids):
        return True
    agent = Agent.objects.filter(matricule=user.username).first()
    entite = structure_de(agent, structures_par_nom()) if agent is not None else None
    return entite is not None and entite.id in ids


def _visibles(user):
    """Un dossier confidentiel ne se voit que par les personnes concernées (même le DRH). Les autres se voient par les
    concernés, par les superviseurs et par tout agent rattaché à la DRH ou à la sous-direction du personnel."""
    concerne = (
        Q(enregistre_par=user) | Q(responsable_suivi=user) | Q(responsable_execution=user) | Q(imputations__a_user=user) | Q(imputations__de_user=user)
    )
    if _superviseur(user) or _suivi_general(user):
        return DossierEnCours.objects.filter(Q(confidentiel=False) | concerne).distinct()
    return DossierEnCours.objects.filter(concerne).distinct()


def _texte(valeur, maximum: int) -> str:
    return str(valeur or "").strip()[:maximum]


def _date(valeur):
    texte = str(valeur or "").strip()
    if not texte:
        return None
    try:
        return date.fromisoformat(texte)
    except ValueError:
        raise ValueError("Une date n'est pas valide : indiquez-la au format AAAA-MM-JJ.") from None


def _booleen(valeur) -> bool:
    return str(valeur).strip().lower() in {"1", "true", "vrai", "oui", "on"}


def _jour(valeur) -> str:
    return valeur.strftime("%d/%m/%Y") if valeur else "aucun"


def _refus_piece(fichier) -> str | None:
    if fichier is None:
        return None
    if Path(fichier.name).suffix.lower() not in EXTENSIONS:
        return "Joignez un PDF, un document bureautique ou une image."
    if fichier.size > TAILLE_MAX:
        return "La pièce jointe dépasse 10 Mo."
    return None


def _quand(moment) -> str:
    return timezone.localtime(moment).strftime("%d/%m/%Y à %H:%M") if moment else ""


def _jours(debut, fin=None) -> int:
    fin = fin or timezone.now()
    return max(0, (timezone.localtime(fin).date() - timezone.localtime(debut).date()).days)


class _Fiches:
    """Identité des comptes, lue une fois par requête."""

    def __init__(self):
        self.memo: dict[int, dict] = {}

    def __call__(self, user) -> dict | None:
        if user is None:
            return None
        if user.pk not in self.memo:
            agent = Agent.objects.filter(matricule=user.username).first()
            profil = getattr(user, "profil", None)
            self.memo[user.pk] = {
                "matricule": user.username,
                "nom_complet": agent.nom_complet if agent else (user.get_full_name() or user.username),
                "fonction": (agent.fonction if agent else "") or (profil.fonction if profil is not None else ""),
                "structure": (agent.service or agent.structure) if agent else "",
            }
        return self.memo[user.pk]


def _roles(dossier: DossierEnCours, user) -> list[str]:
    roles = []
    if dossier.enregistre_par_id == user.pk:
        roles.append("enregistre")
    if dossier.responsable_suivi_id == user.pk:
        roles.append("suivi")
    if dossier.responsable_execution_id == user.pk:
        roles.append("execution")
    imputations = list(dossier.imputations.all())
    if any(item.de_user_id == user.pk for item in imputations):
        roles.append("impute_par_moi")
    if any(item.a_user_id == user.pk for item in imputations):
        roles.append("impute_a_moi")
    return roles


def _en_retard(dossier: DossierEnCours) -> bool:
    return dossier.statut != S.TRAITE and dossier.delai is not None and dossier.delai < timezone.localdate()


def _a_relancer(dossier: DossierEnCours) -> bool:
    return dossier.statut != S.TRAITE and dossier.prochaine_relance is not None and dossier.prochaine_relance <= timezone.localdate()


def _ligne(dossier: DossierEnCours, user, fiches: _Fiches) -> dict:
    imputations = list(dossier.imputations.all())
    mes = [item for item in imputations if item.a_user_id == user.pk]
    aujourdhui = timezone.localdate()
    return {
        "id": dossier.id,
        "reference": dossier.reference,
        "nature": dossier.nature,
        "nature_libelle": dossier.get_nature_display(),
        "objet": dossier.objet,
        "provenance": dossier.provenance,
        "reference_courrier": dossier.reference_courrier,
        "date_courrier": dossier.date_courrier.isoformat() if dossier.date_courrier else None,
        "recu_le": dossier.recu_le.isoformat(),
        "traitement": dossier.traitement,
        "delai": dossier.delai.isoformat() if dossier.delai else None,
        "jours_restants": (dossier.delai - aujourdhui).days if dossier.delai and dossier.statut != S.TRAITE else None,
        "en_retard": _en_retard(dossier),
        "prochaine_relance": dossier.prochaine_relance.isoformat() if dossier.prochaine_relance else None,
        "a_relancer": _a_relancer(dossier),
        "statut": dossier.statut,
        "statut_libelle": STATUTS[dossier.statut],
        "cycle": dossier.cycle,
        "cloture_auto": dossier.cloture_auto,
        "confidentiel": dossier.confidentiel,
        # La case « Urgence signalée » est cochée sur l'une des imputations : le dossier remonte en tête des listes.
        "urgent": any("urgence" in cases_valides(item.instructions_cochees) for item in imputations),
        # Le décompte : depuis combien de jours le dossier est ouvert (ou combien de temps il a fallu, une fois traité).
        "jours_ouvert": _jours(dossier.ouvert_le, dossier.traite_le if dossier.statut == S.TRAITE else None),
        "enregistre_par": fiches(dossier.enregistre_par),
        "responsable_suivi": fiches(dossier.responsable_suivi),
        "responsable_execution": fiches(dossier.responsable_execution),
        "imputes": [
            {"nom_complet": fiches(item.a_user)["nom_complet"], "terminee": item.terminee_le is not None}
            for item in imputations
        ],
        "piece_nom": Path(dossier.piece.name).name if dossier.piece else "",
        "roles": _roles(dossier, user),
        "a_traiter_par_moi": dossier.statut != S.TRAITE and any(item.terminee_le is None for item in mes),
    }


def _droits(dossier: DossierEnCours, user) -> dict:
    """Ce que l'utilisateur peut faire du dossier. Participer suffit pour imputer, suivre et noter ; décider du traitement définitif,
    relancer, rouvrir et modifier les informations du dossier reviennent à celui qui l'a enregistré, à ses responsables, à ceux qui
    l'ont imputé et au DRH."""
    roles = _roles(dossier, user)
    superviseur = _superviseur(user)
    participant = bool(roles) or superviseur
    decideur = superviseur or any(role in roles for role in ("enregistre", "suivi", "impute_par_moi"))
    ouvert = dossier.statut != S.TRAITE
    return {
        "imputer": participant and ouvert,
        "avancer": participant and ouvert,
        "changer_statut": participant and ouvert,
        "traiter_definitivement": decideur and ouvert,
        "relancer": decideur and ouvert,
        "rouvrir": decideur and not ouvert,
        "modifier": decideur,
    }


def _detail(dossier: DossierEnCours, user) -> dict:
    fiches = _Fiches()
    corps = _ligne(dossier, user, fiches)
    imputations = []
    for item in dossier.imputations.select_related("de_user", "a_user", "saisie_par", "a_structure"):
        imputations.append(
            {
                "id": item.id,
                "de": fiches(item.de_user),
                "a": fiches(item.a_user),
                "a_service": item.a_structure.nom if item.a_structure_id else "",
                "saisie_par": fiches(item.saisie_par) if item.saisie_par_id and item.saisie_par_id != item.de_user_id else None,
                "instruction": item.instruction,
                "instructions_cochees": cases_valides(item.instructions_cochees),
                "delai": item.delai.isoformat() if item.delai else None,
                "imputee_le": _quand(item.imputee_le),
                "vue_le": _quand(item.vue_le),
                "terminee_le": _quand(item.terminee_le),
                "compte_rendu": item.compte_rendu,
                "jours": _jours(item.imputee_le, item.terminee_le),
                "moi": item.a_user_id == user.pk,
            }
        )
    journal = [
        {
            "auteur": fiches(ligne.auteur)["nom_complet"] if ligne.auteur_id else "",
            "nature": ligne.nature,
            "nature_libelle": NATURES_JOURNAL[ligne.nature],
            "texte": ligne.texte,
            "cree_le": _quand(ligne.cree_le),
        }
        for ligne in dossier.journal.select_related("auteur")
    ]
    return {**corps, "imputations": imputations, "journal": journal, "droits": _droits(dossier, user), "fiche": contenu(dossier, fiches)}


def _prevenir(dossier: DossierEnCours, comptes, titre: str, message: str, exclure=None, urgente: bool = False) -> int:
    uniques = {compte.pk: compte for compte in comptes if compte is not None and compte.is_active}
    if exclure is not None:
        uniques.pop(exclure.pk, None)
    maintenant = timezone.now()
    notifications = [
        Notification(
            destinataire=compte,
            categorie=Notification.Categorie.SYSTEME,
            titre=titre,
            message=message[:280],
            lien=f"/app/mon-espace/dossiers?dossier={dossier.id}",
            urgente=urgente,
            creee_le=maintenant,
        )
        for compte in uniques.values()
    ]
    Notification.objects.bulk_create(notifications)
    return len(notifications)


def _journaliser(dossier: DossierEnCours, auteur, nature: str, texte: str = "") -> None:
    JournalDossier.objects.create(dossier=dossier, auteur=auteur, nature=nature, texte=texte)


def _reference() -> str:
    annee = timezone.localdate().year
    nombre = DossierEnCours.objects.filter(reference__startswith=f"DOS-{annee}-").count() + 1
    reference = f"DOS-{annee}-{nombre:04d}"
    while DossierEnCours.objects.filter(reference=reference).exists():
        nombre += 1
        reference = f"DOS-{annee}-{nombre:04d}"
    return reference


def _compte(identifiant) -> User | None:
    nom = _texte(identifiant, 150)
    return User.objects.filter(username=nom, is_active=True, profil__isnull=False).first() if nom else None


def _valeurs(donnees, cle: str) -> list:
    """Une liste de valeurs, qu'elle vienne d'un formulaire (champ répété) ou d'un corps JSON."""
    valeurs = donnees.getlist(cle) if hasattr(donnees, "getlist") else (donnees.get(cle) or [])
    return [valeurs] if isinstance(valeurs, str) else list(valeurs)


def _comptes(donnees, cle: str) -> list[User]:
    comptes = {}
    for valeur in _valeurs(donnees, cle):
        compte = _compte(valeur)
        if compte is not None:
            comptes[compte.pk] = compte
    return list(comptes.values())


def _imputer(
    dossier: DossierEnCours, auteur: User, de: User, cibles: list[tuple[User, EntiteTutelle | None]], instruction: str, delai, cochees: list[str] | None = None,
) -> list[ImputationDossier]:
    """Impute le dossier à chacun (sauf à qui l'a déjà en cours) : trace, notification, journal. Renvoie les imputations créées.

    Chaque cible est un compte, avec le service visé quand le dossier est imputé à un service (son responsable le reçoit)."""
    deja = set(dossier.imputations.filter(terminee_le__isnull=True).values_list("a_user_id", flat=True))
    creees = []
    for compte, structure in cibles:
        if compte.pk in deja:
            continue
        creees.append(
            ImputationDossier.objects.create(
                dossier=dossier, de_user=de, a_user=compte, a_structure=structure, saisie_par=auteur, instruction=instruction,
                instructions_cochees=cochees or [], delai=delai,
            )
        )
    if creees:
        fiches = _Fiches()
        noms = ", ".join(fiches(item.a_user)["nom_complet"] + (f" (service {item.a_structure.nom})" if item.a_structure_id else "") for item in creees)
        qui = fiches(de)["nom_complet"]
        tache = _est_tache(dossier)
        suite = f" Instruction : {instruction}" if instruction else ""
        if cochees:
            suite += f" Cases cochées : {', '.join(INSTRUCTIONS[cle] for cle in cochees)}."
        _journaliser(dossier, auteur, JournalDossier.Nature.IMPUTATION, f"{'Confié' if tache else 'Imputé'} à {noms} par {qui}.{suite}")
        _prevenir(
            dossier,
            [item.a_user for item in creees],
            "Une tâche vous est confiée" if tache else "Un dossier vous est imputé",
            f"{dossier.reference} · {dossier.objet}" + (f" — {instruction}" if instruction else ""),
            exclure=auteur,
            urgente=bool(delai and delai <= timezone.localdate()),
        )
    return creees


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def dossiers(request):
    if request.method == "GET":
        fiches = _Fiches()
        lignes = _visibles(request.user).select_related("enregistre_par", "responsable_suivi", "responsable_execution").prefetch_related("imputations__a_user")
        return Response(
            {
                "peut_enregistrer": _peut_enregistrer(request.user),
                "peut_confier_tache": _peut_confier(request.user),
                "statuts":[{"code": code, "libelle": libelle} for code, libelle in STATUTS.items()],
                "instructions": [[{"cle": cle, "libelle": libelle} for cle, libelle in colonne] for colonne in INSTRUCTIONS_COLONNES],
                "dossiers": [_ligne(dossier, request.user, fiches) for dossier in lignes],
            }
        )
    donnees = request.data
    nature = _texte(donnees.get("nature"), 10) or DossierEnCours.Nature.COURRIER
    if nature not in DossierEnCours.Nature.values:
        return Response({"detail": "La nature du dossier est inconnue : courrier ou tâche."}, status=400)
    tache = nature == DossierEnCours.Nature.TACHE
    if tache and not _peut_confier(request.user):
        return Response({"detail": "On ne confie une tâche qu'à ses collaborateurs ou à ses services : vous n'en avez pas."}, status=403)
    if not tache and not _peut_enregistrer(request.user):
        return Response({"detail": "L'enregistrement d'un courrier est réservé aux secrétaires, gestionnaires et responsables."}, status=403)
    objet = _texte(donnees.get("objet"), 240)
    if not objet:
        return Response({"detail": "Indiquez l'objet de la tâche." if tache else "Indiquez l'objet du dossier."}, status=400)
    try:
        # Une tâche n'a ni courrier ni date d'arrivée : elle part du jour où elle est confiée.
        recu = timezone.localdate() if tache else (_date(donnees.get("recu_le")) or timezone.localdate())
        delai, relance = _date(donnees.get("delai")), _date(donnees.get("prochaine_relance"))
        delai_imputation = _date(donnees.get("delai_imputation")) or delai
    except ValueError as erreur:
        return Response({"detail": str(erreur)}, status=400)
    fichier = request.FILES.get("fichier")
    if (refus := _refus_piece(fichier)) is not None:
        return Response({"detail": refus}, status=400)
    suivi, execution = _compte(donnees.get("responsable_suivi")), _compte(donnees.get("responsable_execution"))
    impute_par = _compte(donnees.get("impute_par")) or request.user
    if not peut_agir_pour(request.user, impute_par):
        return Response({"detail": "Vous ne pouvez imputer qu'en votre nom, ou au nom de votre responsable ou de celui de votre structure."}, status=403)
    try:
        date_courrier = None if tache else _date(donnees.get("date_courrier"))
    except ValueError as erreur:
        return Response({"detail": str(erreur)}, status=400)
    cadre = cadre_des_responsables(request.user, impute_par)
    for compte, libelle in ((suivi, "Responsable du suivi"), (execution, "Responsable de l'exécution")):
        if compte is not None and compte.pk not in cadre:
            return Response({"detail": f"{libelle} : ce compte ne fait pas partie de vos collaborateurs ni de vos services."}, status=400)
    instruction = _texte(donnees.get("instruction"), 2000)
    traitement = _texte(donnees.get("traitement"), 2000)
    cochees = cases_valides(_valeurs(donnees, "instructions_cochees"))
    cibles, erreur = resoudre(impute_par, _comptes(donnees, "impute_a"), _valeurs(donnees, "impute_services"))
    if erreur:
        return Response({"detail": erreur}, status=400)
    if not cibles and execution is not None:
        # Sans imputation explicite, le responsable de l'exécution reçoit le dossier.
        cibles = [(execution, None)]
        instruction = instruction or traitement
    if tache and not cibles:
        return Response({"detail": "Choisissez à qui confier la tâche : un collaborateur ou un service."}, status=400)
    dossier = DossierEnCours.objects.create(
        reference=_reference(), nature=nature, objet=objet, provenance="" if tache else _texte(donnees.get("provenance"), 200), recu_le=recu,
        traitement=traitement, delai=delai,
        reference_courrier="" if tache else _texte(donnees.get("reference_courrier"), 80), date_courrier=date_courrier,
        responsable_suivi=suivi, responsable_execution=execution, enregistre_par=request.user, piece=fichier or "", prochaine_relance=relance,
        cloture_auto=_booleen(donnees.get("cloture_auto")) if "cloture_auto" in donnees else True,
        confidentiel=_booleen(donnees.get("confidentiel")),
        # Une date de relance déjà échue à l'enregistrement n'appelle pas de rappel : l'imputation vient de partir.
        rappel_pour=relance if relance is not None and relance <= timezone.localdate() else None,
    )
    _journaliser(
        dossier, request.user, JournalDossier.Nature.ENREGISTREMENT,
        "Tâche confiée." if tache else f"Dossier enregistré. Provenance : {dossier.provenance or 'non précisée'}.",
    )
    for compte, role in ((suivi, "du suivi"), (execution, "de l'exécution")):
        if compte is not None:
            _prevenir(dossier, [compte], "Dossier : vous êtes désigné", f"Responsable {role} de « {dossier.objet} » ({dossier.reference}).", exclure=request.user)
    _imputer(dossier, request.user, impute_par, cibles, instruction, delai_imputation, cochees)
    return Response(_detail(dossier, request.user), status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def compteur(request):
    return Response(compter(request.user))


def compter(user) -> dict:
    """Les chiffres de la boussole, pour les tableaux de bord et la page d'accueil de Mon espace."""
    ouverts = list(_visibles(user).exclude(statut=S.TRAITE).prefetch_related("imputations"))
    mes = [dossier for dossier in ouverts if any(item.a_user_id == user.pk and item.terminee_le is None for item in dossier.imputations.all())]
    return {
        "ouverts": len(ouverts),
        "a_traiter": len(mes),
        "en_retard": sum(1 for dossier in ouverts if _en_retard(dossier)),
        "a_relancer": sum(1 for dossier in ouverts if _a_relancer(dossier)),
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def destinataires(request):
    """Ce que l'on peut choisir, rien de plus que son périmètre.

    `usage=a` (par défaut) : les collaborateurs et les services à qui `de` peut imputer. `usage=responsable` : les comptes qui peuvent
    suivre ou exécuter le dossier. `usage=de` : les comptes au nom de qui l'on impute. `de` (matricule) : le décideur, soi-même par
    défaut ; la secrétaire donne le directeur dont elle saisit l'imputation."""
    usage = str(request.query_params.get("usage") or "a")
    de = _compte(request.query_params.get("de")) or request.user
    if not peut_agir_pour(request.user, de):
        if usage != "responsable":
            return Response({"detail": "Vous ne pouvez pas imputer au nom de ce compte."}, status=403)
        # Désigner un responsable ne se fait pas au nom d'un autre : à défaut, c'est parmi ses propres collaborateurs.
        de = request.user
    fiches = _Fiches()
    if usage == "de":
        return Response({"de": fiches(request.user), "collaborateurs": [fiches(compte) for compte in au_nom_de(request.user) if compte.pk != request.user.pk], "services": []})
    if usage == "responsable":
        cadre = cadre_des_responsables(request.user, de)
        comptes = User.objects.filter(pk__in=cadre, is_active=True, profil__isnull=False).order_by("last_name", "first_name", "username")
        return Response({"de": fiches(de), "collaborateurs": [fiches(compte) for compte in comptes], "services": []})
    return Response(
        {
            "de": fiches(de),
            "collaborateurs": [fiches(compte) for compte in collaborateurs(de)],
            "services": [
                {"id": structure.id, "nom": structure.nom, "niveau": structure.get_niveau_display(), "responsables": [fiches(compte) for compte in responsables]}
                for structure, responsables in services(de)
            ],
        }
    )


def _accessible(request, pk: int) -> DossierEnCours:
    return get_object_or_404(_visibles(request.user), pk=pk)


CHAMPS_TEXTE = (
    ("objet", 240, "Objet", True), ("provenance", 200, "Provenance", True), ("reference_courrier", 80, "Référence du courrier", True),
    ("traitement", 2000, "Traitement à faire", False),
)
CHAMPS_DATE = (("recu_le", "Reçu le"), ("date_courrier", "Date du courrier"), ("delai", "Délai"), ("prochaine_relance", "Prochaine relance"))
COURRIER_SEULEMENT = ("provenance", "reference_courrier", "date_courrier", "recu_le")
CHAMPS_RESPONSABLE = (("responsable_suivi", "Responsable du suivi", "du suivi"), ("responsable_execution", "Responsable de l'exécution", "de l'exécution"))


def _titulaires(dossier: DossierEnCours) -> list[User]:
    """Ceux qui ont le dossier entre les mains : les parts ouvertes et le responsable de l'exécution."""
    ouvertes = dossier.imputations.filter(terminee_le__isnull=True).select_related("a_user")
    return [item.a_user for item in ouvertes] + ([dossier.responsable_execution] if dossier.responsable_execution_id else [])


def _modifier(request, existant: DossierEnCours):
    """Corrige les informations du dossier après sa création. Une clé absente ne change rien ; une clé vide efface (délai, relance,
    responsables). Chaque changement est consigné au journal, et ceux qui sont nouvellement désignés ou dont le délai bouge sont prévenus."""
    donnees = request.data
    fiches = _Fiches()
    changements: list[str] = []
    valeurs: dict = {}

    # Une tâche n'a ni expéditeur, ni référence, ni date de courrier, ni date d'arrivée : ces clés sont sans objet.
    sans_objet = COURRIER_SEULEMENT if _est_tache(existant) else ()

    for cle, maximum, libelle, avec_valeurs in CHAMPS_TEXTE:
        if cle not in donnees or cle in sans_objet:
            continue
        nouveau = _texte(donnees.get(cle), maximum)
        if cle == "objet" and not nouveau:
            return None, Response({"detail": "L'objet du dossier ne peut pas être vide."}, status=400)
        ancien = getattr(existant, cle)
        if nouveau != ancien:
            valeurs[cle] = nouveau
            changements.append(f"{libelle} : « {ancien or 'vide'} » → « {nouveau or 'vide'} »" if avec_valeurs else f"{libelle} modifié")

    for cle, libelle in CHAMPS_DATE:
        if cle not in donnees or cle in sans_objet:
            continue
        try:
            nouveau = _date(donnees.get(cle))
        except ValueError as erreur:
            return None, Response({"detail": str(erreur)}, status=400)
        if nouveau is None and cle == "recu_le":
            return None, Response({"detail": "La date de réception est obligatoire."}, status=400)
        ancien = getattr(existant, cle)
        if nouveau != ancien:
            valeurs[cle] = nouveau
            changements.append(f"{libelle} : {_jour(ancien)} → {_jour(nouveau)}")

    designes: list[tuple[User, str]] = []
    cadre = None
    for cle, libelle, role in CHAMPS_RESPONSABLE:
        if cle not in donnees:
            continue
        brut = _texte(donnees.get(cle), 150)
        nouveau = _compte(brut) if brut else None
        if brut and nouveau is None:
            return None, Response({"detail": f"{libelle} : ce compte n'existe pas ou n'est plus actif."}, status=400)
        if (nouveau.pk if nouveau else None) != getattr(existant, f"{cle}_id"):
            if nouveau is not None:
                if cadre is None:
                    premiere = existant.imputations.select_related("de_user").first()
                    cadre = cadre_des_responsables(request.user, premiere.de_user if premiere is not None and premiere.de_user_id else request.user)
                if nouveau.pk not in cadre:
                    return None, Response({"detail": f"{libelle} : ce compte ne fait pas partie de vos collaborateurs ni de vos services."}, status=400)
            ancien = getattr(existant, cle)
            valeurs[cle] = nouveau
            changements.append(f"{libelle} : {fiches(ancien)['nom_complet'] if ancien else 'personne'} → {fiches(nouveau)['nom_complet'] if nouveau else 'personne'}")
            if nouveau is not None:
                designes.append((nouveau, role))

    if "cloture_auto" in donnees:
        nouveau = _booleen(donnees.get("cloture_auto"))
        if nouveau != existant.cloture_auto:
            valeurs["cloture_auto"] = nouveau
            changements.append("Clôture automatique : " + ("activée" if nouveau else "désactivée"))

    if "confidentiel" in donnees:
        nouveau = _booleen(donnees.get("confidentiel"))
        if nouveau != existant.confidentiel:
            valeurs["confidentiel"] = nouveau
            changements.append("Confidentialité : " + ("dossier déclaré confidentiel" if nouveau else "mention retirée"))

    fichier = request.FILES.get("fichier")
    if (refus := _refus_piece(fichier)) is not None:
        return None, Response({"detail": refus}, status=400)
    retire = _booleen(donnees.get("retirer_piece")) and fichier is None and bool(existant.piece)
    if fichier is not None:
        changements.append("Pièce jointe remplacée" if existant.piece else "Pièce jointe ajoutée")
    elif retire:
        changements.append("Pièce jointe retirée")

    if not changements:
        return existant, None

    delai_change = "delai" in valeurs
    for cle, valeur in valeurs.items():
        setattr(existant, cle, valeur)
    if fichier is not None or retire:
        if existant.piece:
            existant.piece.delete(save=False)
        existant.piece = fichier if fichier is not None else ""
    existant.save()

    qui = fiches(request.user)["nom_complet"]
    _journaliser(existant, request.user, JournalDossier.Nature.MODIFICATION, f"Modifié par {qui}. " + " ; ".join(changements) + ".")
    for compte, role in designes:
        _prevenir(existant, [compte], "Dossier : vous êtes désigné", f"Responsable {role} de « {existant.objet} » ({existant.reference}).", exclure=request.user)
    if delai_change and existant.statut != S.TRAITE:
        _prevenir(existant, _titulaires(existant), "Dossier : délai modifié", f"{existant.reference} · {existant.objet} — nouveau délai : {_jour(existant.delai)}", exclure=request.user)
    return existant, None


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def dossier(request, pk: int):
    existant = _accessible(request, pk)
    if request.method == "PATCH":
        if not _droits(existant, request.user)["modifier"]:
            return Response({"detail": "Seuls celui qui a enregistré le dossier, ses responsables, ceux qui l'ont imputé et le DRH le modifient."}, status=403)
        existant, erreur = _modifier(request, existant)
        if erreur is not None:
            return erreur
        return Response(_detail(existant, request.user))
    # Ouvrir le dossier, c'est en prendre connaissance : la date de vue de l'imputation se pose une fois.
    existant.imputations.filter(a_user=request.user, vue_le__isnull=True).update(vue_le=timezone.now())
    Notification.objects.filter(destinataire=request.user, lien=f"/app/mon-espace/dossiers?dossier={existant.id}", lue=False).update(lue=True)
    return Response(_detail(existant, request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def imputer(request, pk: int):
    existant = _accessible(request, pk)
    if not _droits(existant, request.user)["imputer"]:
        return Response({"detail": "Ce dossier est traité définitivement : rouvrez-le avant de l'imputer."}, status=409)
    # Celui qui a enregistré le dossier peut saisir l'imputation pour le compte de celui qui l'a décidée (le DRH, par exemple).
    de = request.user
    if existant.enregistre_par_id == request.user.pk:
        de = _compte(request.data.get("impute_par")) or request.user
        if not peut_agir_pour(request.user, de):
            return Response({"detail": "Vous ne pouvez imputer qu'en votre nom, ou au nom de votre responsable ou de celui de votre structure."}, status=403)
    cibles, erreur = resoudre(de, _comptes(request.data, "a"), _valeurs(request.data, "services"))
    if erreur:
        return Response({"detail": erreur}, status=400)
    if not cibles:
        return Response({"detail": "Choisissez au moins un collaborateur ou un service à qui imputer le dossier."}, status=400)
    try:
        delai = _date(request.data.get("delai"))
    except ValueError as erreur:
        return Response({"detail": str(erreur)}, status=400)
    creees = _imputer(existant, request.user, de, cibles, _texte(request.data.get("instruction"), 2000), delai, cases_valides(_valeurs(request.data, "instructions_cochees")))
    if not creees:
        return Response({"detail": "Ces personnes ont déjà ce dossier en cours."}, status=409)
    return Response(_detail(existant, request.user), status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def avancement(request, pk: int):
    existant = _accessible(request, pk)
    if not _droits(existant, request.user)["avancer"]:
        return Response({"detail": "Ce dossier est traité définitivement."}, status=409)
    texte = _texte(request.data.get("texte"), 2000)
    if not texte:
        return Response({"detail": "Indiquez où en est le dossier."}, status=400)
    _journaliser(existant, request.user, JournalDossier.Nature.AVANCEMENT, texte)
    if existant.statut == S.EN_ATTENTE and existant.imputations.filter(a_user=request.user).exists():
        existant.statut = S.EN_COURS
        existant.save(update_fields=["statut"])
        _journaliser(existant, request.user, JournalDossier.Nature.STATUT, "Prise en charge : le dossier est en cours de traitement.")
    return Response(_detail(existant, request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def statut(request, pk: int):
    existant = _accessible(request, pk)
    nouveau = str(request.data.get("statut") or "")
    texte = _texte(request.data.get("texte"), 2000)
    droits = _droits(existant, request.user)
    fiches = _Fiches()
    qui = fiches(request.user)["nom_complet"]
    acteurs = [existant.enregistre_par, existant.responsable_suivi, *[item.de_user for item in existant.imputations.select_related("de_user")]]

    if existant.statut == S.TRAITE:
        # Seule la réouverture est possible : c'est un nouveau départ, le décompte repart de zéro.
        if nouveau != S.EN_COURS:
            return Response({"detail": "Ce dossier est traité définitivement : rouvrez-le pour le faire avancer."}, status=409)
        if not droits["rouvrir"]:
            return Response({"detail": "Seuls ceux qui suivent le dossier, l'ont imputé ou l'ont enregistré peuvent le rouvrir."}, status=403)
        existant.statut, existant.cycle, existant.ouvert_le, existant.traite_le = S.EN_COURS, existant.cycle + 1, timezone.now(), None
        existant.save(update_fields=["statut", "cycle", "ouvert_le", "traite_le"])
        _journaliser(existant, request.user, JournalDossier.Nature.STATUT, f"Dossier rouvert par {qui} : nouveau départ (cycle {existant.cycle}). {texte}".strip())
        _prevenir(existant, acteurs, "Dossier rouvert", f"{existant.reference} · {existant.objet}", exclure=request.user)
        return Response(_detail(existant, request.user))

    if nouveau not in {S.EN_COURS, S.TRAITE_PROVISOIRE, S.TRAITE}:
        return Response({"detail": "Choisissez : en cours, traité avec suite attendue, ou traité définitivement."}, status=400)
    if not droits["changer_statut"]:
        return Response({"detail": "Vous ne participez pas à ce dossier."}, status=403)
    if nouveau == S.TRAITE and not droits["traiter_definitivement"]:
        return Response({"detail": "Seuls ceux qui suivent le dossier, l'ont imputé ou l'ont enregistré le déclarent traité définitivement."}, status=403)
    if nouveau == S.TRAITE_PROVISOIRE and not texte:
        return Response({"detail": "Indiquez la suite attendue : un dossier traité provisoirement n'est pas bouclé."}, status=400)

    existant.statut = nouveau
    existant.traite_le = timezone.now() if nouveau == S.TRAITE else None
    existant.save(update_fields=["statut", "traite_le"])
    if nouveau == S.TRAITE:
        # Le dossier est bouclé : les parts encore ouvertes se closent avec lui.
        existant.imputations.filter(terminee_le__isnull=True).update(terminee_le=timezone.now())
    _journaliser(existant, request.user, JournalDossier.Nature.STATUT, f"{STATUTS[nouveau]} (par {qui}). {texte}".strip())
    if nouveau != S.EN_COURS:
        _prevenir(existant, [*acteurs, existant.responsable_execution], f"Dossier : {STATUTS[nouveau].lower()}", f"{existant.reference} · {existant.objet}", exclure=request.user)
    return Response(_detail(existant, request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def relancer(request, pk: int):
    existant = _accessible(request, pk)
    if not _droits(existant, request.user)["relancer"]:
        return Response({"detail": "Seuls ceux qui suivent le dossier, l'ont imputé ou l'ont enregistré peuvent le relancer."}, status=403)
    texte = _texte(request.data.get("texte"), 2000)
    try:
        prochaine = _date(request.data.get("prochaine_relance"))
    except ValueError as erreur:
        return Response({"detail": str(erreur)}, status=400)
    en_cours = list(existant.imputations.filter(terminee_le__isnull=True).select_related("a_user"))
    cibles = [item.a_user for item in en_cours] + ([existant.responsable_execution] if existant.responsable_execution_id else [])
    if not cibles:
        return Response({"detail": "Le dossier n'est imputé à personne : imputez-le avant de relancer."}, status=400)
    prevenus = _prevenir(
        existant, cibles, "Relance : dossier à traiter", f"{existant.reference} · {existant.objet}" + (f" — {texte}" if texte else ""), exclure=request.user, urgente=True,
    )
    existant.prochaine_relance = prochaine
    # La relance vient de partir : une date déjà échue n'appelle pas un second rappel, automatique cette fois.
    existant.rappel_pour = prochaine if prochaine is not None and prochaine <= timezone.localdate() else None
    existant.save(update_fields=["prochaine_relance", "rappel_pour"])
    _journaliser(existant, request.user, JournalDossier.Nature.RELANCE, f"Relance de {_Fiches()(request.user)['nom_complet']}. {texte}".strip())
    corps = _detail(existant, request.user)
    corps["prevenus"] = prevenus
    return Response(corps)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def terminer(request, pk: int):
    """L'agent à qui le dossier est imputé déclare avoir terminé sa part, avec son compte rendu : son temps de traitement se fige."""
    imputation = get_object_or_404(ImputationDossier.objects.select_related("dossier", "de_user"), pk=pk, a_user=request.user)
    if imputation.terminee_le is not None:
        return Response({"detail": "Vous avez déjà rendu votre part."}, status=409)
    if imputation.dossier.statut == S.TRAITE:
        return Response({"detail": "Ce dossier est traité définitivement."}, status=409)
    texte = _texte(request.data.get("texte"), 2000)
    imputation.terminee_le, imputation.compte_rendu = timezone.now(), texte
    imputation.save(update_fields=["terminee_le", "compte_rendu"])
    dossier_vise = imputation.dossier
    qui = _Fiches()(request.user)["nom_complet"]
    _journaliser(dossier_vise, request.user, JournalDossier.Nature.AVANCEMENT, f"{qui} a terminé sa part. {texte}".strip())
    if _cloturer_si_toutes_les_parts_rendues(dossier_vise, request.user):
        acteurs = [dossier_vise.enregistre_par, dossier_vise.responsable_suivi, dossier_vise.responsable_execution, *[item.de_user for item in dossier_vise.imputations.select_related("de_user")]]
        _prevenir(dossier_vise, acteurs, "Dossier : traité, clôture automatique", f"{qui} a rendu la dernière part · {dossier_vise.reference} · {dossier_vise.objet}", exclure=request.user)
    else:
        _prevenir(dossier_vise, [imputation.de_user, dossier_vise.responsable_suivi], "Dossier : une part est terminée", f"{qui} · {dossier_vise.reference} · {dossier_vise.objet}", exclure=request.user)
    return Response(_detail(dossier_vise, request.user))


def _cloturer_si_toutes_les_parts_rendues(dossier: DossierEnCours, auteur) -> bool:
    """Clôture automatique : quand chacun a rendu sa part, le dossier est traité définitivement. Elle ne joue pas si elle a été
    désactivée, si le dossier attend une suite (traité provisoirement) ou s'il est déjà traité. Rouvrir reste possible."""
    if not dossier.cloture_auto or dossier.statut not in (S.EN_ATTENTE, S.EN_COURS):
        return False
    parts = dossier.imputations.all()
    if not parts.exists() or parts.filter(terminee_le__isnull=True).exists():
        return False
    dossier.statut, dossier.traite_le = S.TRAITE, timezone.now()
    dossier.save(update_fields=["statut", "traite_le"])
    _journaliser(dossier, auteur, JournalDossier.Nature.STATUT, "Traité définitivement : clôture automatique, chacun a rendu sa part.")
    return True


def rappeler() -> int:
    """Rappel automatique, lancé par la surveillance des échéances : à la date de prochaine relance, ceux qui ont une part ouverte (et le
    responsable de l'exécution) reçoivent un rappel urgent ; celui qui a enregistré le dossier et son responsable du suivi en sont informés.
    Un rappel ne part qu'une fois par date de relance. Les dossiers traités définitivement sont ignorés. Retourne le nombre de notifications."""
    aujourdhui = timezone.localdate()
    envois = 0
    for dossier_vise in DossierEnCours.objects.exclude(statut=S.TRAITE).filter(prochaine_relance__lte=aujourdhui).select_related("responsable_suivi", "enregistre_par", "responsable_execution"):
        if dossier_vise.rappel_pour == dossier_vise.prochaine_relance:
            continue
        titulaires = {compte.pk: compte for compte in _titulaires(dossier_vise) if compte.is_active}
        echeance = _jour(dossier_vise.prochaine_relance)
        resume = f"{dossier_vise.reference} · {dossier_vise.objet}"
        if titulaires:
            envois += _prevenir(dossier_vise, titulaires.values(), "Rappel : dossier à traiter", f"{resume} — la date de relance ({echeance}) est atteinte.", urgente=True)
        informes = [compte for compte in (dossier_vise.responsable_suivi, dossier_vise.enregistre_par) if compte is not None and compte.pk not in titulaires]
        message = f"{resume} — rappel envoyé aux responsables du traitement." if titulaires else f"{resume} — la date de relance ({echeance}) est atteinte et le dossier n'est imputé à personne."
        envois += _prevenir(dossier_vise, informes, "Rappel automatique : dossier à relancer", message, urgente=not titulaires)
        dossier_vise.rappel_pour = dossier_vise.prochaine_relance
        dossier_vise.save(update_fields=["rappel_pour"])
        _journaliser(dossier_vise, None, JournalDossier.Nature.RAPPEL, f"Rappel automatique : la date de relance ({echeance}) est atteinte.")
    return envois


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def fiche(request, pk: int):
    """Le bordereau d'imputation du dossier en PDF, tel que le remplirait la main : stylo bleu sur formulaire imprimé."""
    existant = _accessible(request, pk)
    reponse = HttpResponse(construire(existant, _Fiches()), content_type="application/pdf")
    reponse["Content-Disposition"] = f'inline; filename="bordereau-{existant.reference}.pdf"'
    return reponse


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def piece(request, pk: int):
    existant = _accessible(request, pk)
    if not existant.piece:
        return Response({"detail": "Ce dossier n'a pas de pièce jointe."}, status=404)
    return FileResponse(existant.piece.open("rb"), as_attachment=True, filename=Path(existant.piece.name).name)
