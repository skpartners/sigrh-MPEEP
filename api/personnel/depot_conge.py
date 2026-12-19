"""Dépôt d'une demande de congé ou d'absence dans le circuit de visa."""

import re
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_date

from .circuits_config import etapes_pour_absence, etapes_pour_conge
from .hors_ligne import aujourdhui
from .inscriptions import _reference
from .models import PLAFOND_EXERCICE, Absence, Demande, TypeAbsence, TypeConge, VisaDemande

ETAPE = ("Étape 2 : chef de service", "Avis hiérarchique attendu")


def _echeance_hierarchie() -> str:
    from .parametres import libelle_echeance_hierarchie

    return libelle_echeance_hierarchie()


def deposer(agent, payload: dict) -> str | None:
    """Ouvre le circuit. Retourne un message d'erreur, ou None."""
    code = (payload.get("type") or "").strip()
    type_conge = TypeConge.objects.filter(code=code).first()
    absence = None if type_conge is not None else TypeAbsence.objects.filter(code=code).first()
    if type_conge is None and absence is None:
        return "Choisissez la nature de la demande."
    element = type_conge or absence
    if type_conge is not None and not (type_conge.actif and (type_conge.parent is None or type_conge.parent.actif)):
        return "Ce congé n'est plus proposé."
    debut = parse_date(str(payload.get("debut") or ""))
    fin = parse_date(str(payload.get("fin") or ""))
    if debut is None or fin is None:
        return "Indiquez la date de début et la date de reprise."
    if fin <= debut:
        return "La date de reprise doit être postérieure à la date de début."
    # Le congé annuel se décompte en jours calendaires (samedis et dimanches compris) ; le reste, en jours ouvrables.
    jours = _decompte(debut, fin, annuel=type_conge is not None and _annuel(type_conge))
    if jours <= 0:
        return "Cette période ne compte aucun jour ouvrable."
    # Le congé annuel suit les dates validées de son calendrier annuel : l'agent n'en donne pas d'autres,
    # il active l'une de ses périodes. Sans calendrier validé, la saisie des dates reste libre.
    exercice = None
    hors_plan = False
    motif_hors_plan = ""
    if type_conge is not None and _annuel(type_conge):
        hors_plan = str(payload.get("hors_planification") or "").lower() in ("1", "true", "on", "oui")
        motif_hors_plan = " ".join(str(payload.get("motif_hors_planification") or "").split())[:240]
        if hors_plan and len(motif_hors_plan) < 10:
            return "Indiquez le motif du cas de force majeure (au moins une phrase) : votre supérieur doit pouvoir le juger."
        erreur, exercice = _controler_exercice(agent, payload, debut, fin, jours)
        if erreur:
            return erreur
    interim = " ".join(str(payload.get("interim") or "").split())  # facultatif
    observations = " ".join(str(payload.get("observations") or "").split())
    if type_conge is not None and _annuel(type_conge) and jours > PLAFOND_EXERCICE:
        return f"On ne peut pas prendre plus de {PLAFOND_EXERCICE} jours au titre d'un seul exercice : déposez une demande par exercice."
    if type_conge is not None and _annuel(type_conge) and _deja_ouvert(agent) + jours > agent.reliquat_conges:
        return f"Le reliquat de congé annuel ({agent.reliquat_conges} j) ne couvre pas cette demande."
    # Date de saisie : une demande déposée hors ligne compte à la date où l'agent l'a validée, pas à celle de la synchronisation.
    aujourd_hui = aujourdhui()
    from .demande_acte import adresser_au_superieur, signaler_absence_superieur, superieur_de

    from .demande_acte import ETAPES_SANS_N1, sans_n1_par_defaut

    configurees = etapes_pour_conge(type_conge) if type_conge is not None else etapes_pour_absence(absence)
    # Sans circuit attribué, le circuit par défaut choisi pour cet élément : avec le N+1, ou sans (visa RH directement).
    sans_n1 = not configurees and sans_n1_par_defaut(element)
    superieur = superieur_de(agent)
    if superieur is None and not sans_n1:
        return signaler_absence_superieur(agent)
    if sans_n1:
        configurees = list(ETAPES_SANS_N1)
    if hors_plan:
        observations = f"Hors planification (cas de force majeure) : {motif_hors_plan} {observations}".strip()
    plan = None
    if type_conge is not None and _annuel(type_conge) and not hors_plan:
        from .models import PlanConge

        plan = PlanConge.objects.filter(agent__username=agent.matricule, palier=PlanConge.Palier.PUBLIE).order_by("-exercice").first()
    if configurees:
        etape, responsable = f"Étape 2 : {configurees[0][0]}", configurees[0][1] or "Avis attendu"
    else:
        etape, responsable = ETAPE[0], ETAPE[1]
    with transaction.atomic():
        demande = Demande.objects.create(
            reference=_reference(aujourd_hui.year),
            agent=agent,
            nature=f"{element.libelle} ({jours} j)" + (" · hors planification" if hors_plan else ""),
            icone="calendar_month",
            etape=etape,
            responsable=responsable,
            echeance=_echeance_hierarchie(),
            depose_le=aujourd_hui,
            categorie="conge",
            debut=debut,
            fin=fin,
            exercice=exercice,
            hors_planification=hors_plan,
            motif_hors_planification=motif_hors_plan,
            plan=plan,
        )
        _visas(demande, aujourd_hui, debut, fin, interim, observations, configurees, avec_acte=True, sans_n1=sans_n1)
        if not sans_n1:
            adresser_au_superieur(demande, superieur)
        from .demande_acte import _prevenir_suivants

        _prevenir_suivants(demande)
        if absence is not None:
            _inscrire_au_registre(demande, absence, agent, debut, fin, jours, interim)
    return None


# Nature d'autorisation du registre des absences selon le type de demande de l'agent ; à défaut, une autorisation d'absence.
AUTORISATION_PAR_TYPE = {
    "convenance-personnelle": Absence.TypeAutorisation.AUTORISATION,
    "evenement-familial": Absence.TypeAutorisation.PERMISSION,
    "formation": Absence.TypeAutorisation.SPECIALE,
    "mission": Absence.TypeAutorisation.SPECIALE,
}


def _inscrire_au_registre(demande: Demande, absence: TypeAbsence, agent, debut: date, fin: date, jours: int, interim: str) -> None:
    """La demande d'absence de l'agent apparaît dans « Suivi des absences », à statuer par le gestionnaire."""
    Absence.objects.create(
        agent=agent,
        demande=demande,
        nature=absence.libelle,
        debut=debut,
        fin=fin,
        jours=jours,
        statut="En instruction",
        interim=interim,
        type_autorisation=AUTORISATION_PAR_TYPE.get(absence.code, Absence.TypeAutorisation.AUTORISATION),
        justificatif=f"Demande {demande.reference}",
        decision=Absence.Decision.EN_ATTENTE,
    )


def periodes_arretees(agent) -> list[tuple[date, date]]:
    """Périodes de congé annuel arrêtées pour l'agent (début, jour de reprise), dans l'ordre du calendrier."""
    from .models import PlanConge

    plan = PlanConge.objects.filter(agent__username=agent.matricule, palier=PlanConge.Palier.PUBLIE).order_by("-exercice").first()
    if plan is None:
        return []
    periodes = [(plan.debut, plan.fin + timedelta(days=1))]
    if plan.debut2 and plan.fin2:
        periodes.append((plan.debut2, plan.fin2 + timedelta(days=1)))
    return periodes


def _periode_demandee(agent, debut: date, fin: date) -> bool:
    return agent.demandes.filter(categorie="conge", debut=debut, fin=fin).exclude(etape__icontains="refus").exists()


def _controler_plan_arrete(agent, debut: date, fin: date, hors_plan: bool = False) -> str | None:
    if hors_plan:
        return None  # force majeure : dates libres, le supérieur en juge et le responsable RH le voit
    arretees = periodes_arretees(agent)
    if not arretees:
        return "Votre calendrier de congés n'est pas encore validé : tant qu'il ne l'est pas, vous ne pouvez pas demander votre congé annuel. En cas de force majeure, cochez « Hors planification » et indiquez le motif."
    if (debut, fin) not in arretees:
        return "Votre congé annuel suit les dates validées de votre calendrier : choisissez l'une de vos périodes."
    if _periode_demandee(agent, debut, fin):
        return "Cette période a déjà été demandée."
    # Deux tranches : la plus ancienne se demande d'abord.
    restantes = [periode for periode in arretees if not _periode_demandee(agent, *periode)]
    if restantes and (debut, fin) != restantes[0]:
        return "Demandez d'abord votre première période : la tranche la plus ancienne se prend en premier."
    return None


def _controler_exercice(agent, payload: dict, debut: date, fin: date, jours: int) -> tuple[str | None, int | None]:
    """Exercice dont relève le congé annuel, et règle de dates qui en découle. Retourne (erreur, exercice)."""
    from .droits_conges import annee_courante, est_reliquat
    from .models import DroitConge

    hors_plan = str(payload.get("hors_planification") or "").lower() in ("1", "true", "on", "oui")
    droits = list(DroitConge.objects.filter(agent=agent))
    if not droits:
        # Droits non chargés pour cet agent : seule la règle du calendrier validé s'applique.
        return _controler_plan_arrete(agent, debut, fin, hors_plan), None
    ouverts = {droit.annee: droit for droit in droits if droit.restant > 0}
    if not ouverts:
        return "Aucun jour de congé annuel ne reste à prendre.", None
    normal = annee_courante() - 1
    try:
        exercice = int(payload.get("exercice") or 0)
    except (TypeError, ValueError):
        exercice = 0
    if not exercice:
        exercice = normal if normal in ouverts else min(ouverts)
    if exercice not in ouverts:
        return f"Aucun jour de congé annuel n'est dû au titre de {exercice}.", None
    deja = sum(
        int(trouve.group(1))
        for demande in agent.demandes.filter(categorie="conge", exercice=exercice)
        if not _close(demande.etape) and "refus" not in demande.etape.lower() and (trouve := re.search(r"\((\d+) j", demande.nature))
    )
    if jours > ouverts[exercice].restant - deja:
        return f"Il reste {max(ouverts[exercice].restant - deja, 0)} j au titre de {exercice} : la demande en compte {jours}.", None
    if est_reliquat(exercice):
        # Reliquat : l'agent choisit son départ, mais en année N.
        if debut.year != annee_courante():
            return f"Les jours de {exercice} se prennent en {annee_courante()} : choisissez un départ en {annee_courante()}.", None
        return None, exercice
    return _controler_plan_arrete(agent, debut, fin, hors_plan), exercice


def _annuel(type_conge: TypeConge) -> bool:
    return type_conge.code == "conge-annuel" or "annuel" in type_conge.libelle.lower()


def _deja_ouvert(agent) -> int:
    total = 0
    for demande in agent.demandes.filter(categorie="conge"):
        if _close(demande.etape) or "annuel" not in demande.nature.lower():
            continue
        trouve = re.search(r"\((\d+) j", demande.nature)
        total += int(trouve.group(1)) if trouve else 0
    return total


def _close(etape: str) -> bool:
    normalise = etape.lower().replace("é", "e").replace("ô", "o")
    return "etape 5" in normalise or "notifie" in normalise or "clotur" in normalise


def _decompte(debut: date, fin: date, annuel: bool) -> int:
    """Jours entre le départ (inclus) et la reprise (exclue) : tous les jours pour le congé annuel, sinon les jours ouvrables."""
    if annuel:
        return max((fin - debut).days, 0)
    return _ouvrables(debut, fin)


def _ouvrables(debut: date, fin: date) -> int:
    compte = 0
    jour = debut
    while jour < fin:
        if jour.weekday() < 5:
            compte += 1
        jour += timedelta(days=1)
    return compte


def _circuit_conge(configurees: list[tuple[str, str]] | None) -> list[tuple[str, str]]:
    """Visas en ligne d'un congé : le N+1, puis l'équipe RH (ou le sous-directeur du personnel). Le DRH ne vise pas : il signe l'acte."""
    from .demande_acte import INSTANCE_RH

    ecartes = {"Visa DRH", "Scan versé", "Visa de la sous-direction", INSTANCE_RH}
    gardees = [(instance, fonction) for instance, fonction in (configurees or []) if instance not in ecartes]
    if not gardees:
        gardees = [("Visa du chef de service", "Supérieur hiérarchique")]
    return [*gardees, (INSTANCE_RH, "Responsable RH ou sous-directeur du personnel")]


def _visas(
    demande: Demande,
    aujourd_hui: date,
    debut: date,
    fin: date,
    interim: str,
    observations: str,
    configurees: list[tuple[str, str]] | None,
    avec_acte: bool = False,
    sans_n1: bool = False,
) -> None:
    agent = demande.agent
    commentaire = f"Demande déposée du {debut.strftime('%d/%m/%Y')} au {fin.strftime('%d/%m/%Y')}."
    if interim:
        commentaire = f"{commentaire} Remplaçant : {interim}."
    if observations:
        commentaire = f"{commentaire} {observations}"
    etapes = [
        (1, "Requête déposée", agent.nom_complet, agent.fonction or "Agent demandeur", "Déposée", commentaire, aujourd_hui),
    ]
    if sans_n1:
        suite = list(configurees)
    elif avec_acte:
        suite = _circuit_conge(configurees)
    else:
        suite = configurees or [
            ("Visa du chef de service", "Supérieur hiérarchique"),
            ("Visa de la sous-direction", "SD Carrières et Actes"),
            ("Visa DRH", "Directeur des Ressources Humaines"),
            ("Scan versé", "Versement du papier à en-tête"),
        ]
    etapes.extend(
        (ordre, instance, "", fonction or "Validation", "En attente", "", None)
        for ordre, (instance, fonction) in enumerate(suite, start=2)
    )
    if avec_acte:
        # Après les visas en ligne, l'acte original suit son parcours papier (rédaction, signature, courrier, remise).
        from .acte_conge import ETAPES, LIBELLE_ACTEUR

        etapes.extend(
            (len(etapes) + 1, libelle, "", LIBELLE_ACTEUR[acteur], "En attente", "", None) for _code, libelle, acteur in ETAPES
        )
    VisaDemande.objects.bulk_create(
        [
            VisaDemande(
                demande=demande,
                ordre=ordre,
                instance=instance,
                titulaire=titulaire,
                fonction=fonction,
                avis=avis,
                commentaire=texte,
                date=jour,
                fait_le=timezone.now() if jour else None,
            )
            for ordre, instance, titulaire, fonction, avis, texte, jour in etapes
        ]
    )
