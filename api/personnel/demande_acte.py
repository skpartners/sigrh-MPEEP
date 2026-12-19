"""Demandes d'actes déposées par l'agent : attestations, permissions et autorisations d'absence.

Les actes demandables se configurent avec les circuits de validation. Un acte attribué à un circuit
en suit les étapes ; sinon il suit le circuit par défaut (visa du chef de service, puis visa du DRH).
La première étape est toujours transmise au supérieur hiérarchique (N+1) auquel l'agent est rattaché.
Sans ce rattachement, la demande n'est pas ouverte et le manque est signalé.
L'acte est délivré à l'agent après le dernier visa.
"""

import re
from datetime import date
from pathlib import Path

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.dateparse import parse_date

from .circuits_config import etapes_pour_acte
from .demo_ecrans import jours_ouvres
from .hors_ligne import aujourdhui
from .inscriptions import _reference
from .models import Absence, ActeDemandable, Agent, Demande, Notification, VisaDemande
from .acte_conge import ETAPES as ETAPES_PAPIER, INSTANCES as INSTANCES_ACTE, LIBELLE_ACTEUR, a_un_parcours, demarrer
from .signatures import copie_signature

CATEGORIE = "acte"
DUREE_MAX_JOURS = 30
# Actes dont la période dépasse le plafond des absences (l'allaitement s'étend sur quinze mois).
SANS_PLAFOND = {"autorisation-horaire-allaitement"}

ROLES_CHEF = {"Chef de service", "Sous directeur", "Directeur", "Directeur général"}
ROLES_DRH = {"Directeur", "Directeur général"}

# Circuit par défaut, quand l'acte n'est attribué à aucun circuit configuré.
ROLES_SOUS_DIRECTION = {"Sous directeur", "Directeur", "Directeur général"}
ROLES_DEFAUT = {"Visa du chef de service": ROLES_CHEF, "Visa de la sous-direction": ROLES_SOUS_DIRECTION, "Visa DRH": ROLES_DRH}
LIVRAISON = ("Acte délivré", "Délivrance de l'acte à l'agent")
# La première étape d'une demande porte le matricule du N+1, le temps qu'il vise.
MARQUE_N1 = "n1:"
ETAPE_N1 = "Supérieur hiérarchique"
TITRE_SANS_N1 = "Agent sans supérieur hiérarchique"
# Dernière étape d'un congé : le papier est versé une fois les visas apposés ; ce n'est pas un visa.
PAPIER_CONGE = "Scan versé"
# Visa du congé qui revient à l'équipe RH ou, tant que le DRH n'est pas nommé, au sous-directeur du personnel.
# Le DRH ne vise pas un congé : il signe l'acte, une fois l'accord de la hiérarchie obtenu.
INSTANCE_RH = "Visa RH ou sous-direction du personnel"
# Circuit par défaut des actes RH sans période (attestations, autre acte) : pas de N+1, seul le visa RH, qui délivre l'acte.
# Les actes pour une période (permissions, autorisations d'absence) suivent, comme les congés, le circuit avec N+1 (ETAPES_DEFAUT).
ETAPES_SANS_N1 = [(INSTANCE_RH, "Responsable RH ou sous-directeur du personnel")]
# Circuit par défaut avec N+1, celui des congés : le N+1, puis le visa RH ; ensuite le parcours papier de l'acte.
ETAPES_DEFAUT = [("Visa du chef de service", "Supérieur hiérarchique"), *ETAPES_SANS_N1]
SANS_VISA = {LIVRAISON[0], PAPIER_CONGE} | set(INSTANCES_ACTE)
# Étape que personne ne peut viser dans la hiérarchie de l'agent : elle est passée et disparaît de la chaîne affichée.
SANS_OBJET = "Sans objet"
# Le rôle attendu à chaque étape du circuit par défaut ; les autres rôles habilités ne sont nommés qu'à défaut.
ROLE_PRINCIPAL = {"Visa du chef de service": "Chef de service", "Visa de la sous-direction": "Sous directeur", "Visa DRH": "Directeur"}
AUCUN_VALIDEUR = "Aucun valideur désigné"
# Demandes visées par ce circuit (peut_decider, decider) : actes et permissions, congés, mutations.
CIRCUITS_VISES = {"acte", "conge", "mutation"}
A_SIGNER = ("Validée : à signer", "Secrétariat : impression et signature")
CLOTURE_OK = ("Clôturée : acte délivré", "Original à retirer au secrétariat")
CLOTURE_CONGE = ("Clôturée : congé accordé", "Congé accordé")
CLOTURE_REFUS = ("Clôturée : demande refusée", "Voir le motif du refus")

EXTENSIONS_JUSTIFICATIF = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
TAILLE_MAX_JUSTIFICATIF = 5 * 1024 * 1024


def types() -> list[dict]:
    """Actes que l'agent peut demander, tels que configurés."""
    actes = list(ActeDemandable.objects.filter(actif=True).select_related("parent"))
    racines = [acte for acte in actes if acte.parent_id is None]
    ordonnes = [
        element
        for racine in racines
        for element in (racine, *[acte for acte in actes if acte.parent_id == racine.pk])
    ]
    return [
        {
            "code": acte.code,
            "libelle": acte.libelle,
            "parent": acte.parent.code if acte.parent_id else "",
            "groupe": acte.libelle_groupe,
            "icone": acte.icone,
            "periode": acte.periode,
            "destinataire": acte.destinataire,
            "justificatif": acte.justificatif or ("Pièce justificative." if acte.justificatif_obligatoire else "Pièce justificative (facultatif)."),
            "justificatif_obligatoire": acte.justificatif_obligatoire,
            "circuit": [instance for instance, _fonction in etapes_circuit(acte.code)],
        }
        for acte in ordonnes
    ]


def sans_n1_par_defaut(element) -> bool:
    """Le circuit par défaut de l'élément (congé, absence, acte) est-il sans N+1 ? Le choix de l'administrateur prime ; à défaut,
    seul un acte sans période (attestation…) se passe du N+1."""
    if element.defaut_n1:
        return element.defaut_n1 == "sans"
    return isinstance(element, ActeDemandable) and not element.periode


def sans_n1(acte: ActeDemandable) -> bool:
    """Vrai pour un acte qui suit le circuit par défaut sans N+1 : le visa RH, sans passer par le N+1."""
    return sans_n1_par_defaut(acte) and not etapes_pour_acte(acte.code)


def etapes_circuit(code: str) -> list[tuple[str, str]]:
    """Visas du circuit de l'acte : le circuit attribué, sinon le circuit par défaut (sans N+1 pour un acte RH sans période)."""
    configurees = etapes_pour_acte(code)
    if configurees:
        return configurees
    acte = ActeDemandable.objects.filter(code=code).first()
    return ETAPES_SANS_N1 if acte is not None and sans_n1(acte) else ETAPES_DEFAUT


def roles_pour(instance: str) -> set[str]:
    """Rôles habilités à viser une étape : le rôle de l'étape, ou ceux du circuit par défaut."""
    return ROLES_DEFAUT.get(instance) or {instance}


def comptes_visa_rh() -> list[User]:
    """Qui tient le rôle de la DRH, donc donne le visa de l'étape 3 d'un congé : le DRH quand il est nommé ; sinon le sous-directeur à qui
    le DAAF a délégué ce rôle ; et sans délégation, le DAAF lui-même, qui l'a gardé. L'équipe RH ne vise pas : elle prépare l'acte."""
    from .planification import _Acteurs

    acteurs = _Acteurs()
    if acteurs.drh_nomme:
        return list(acteurs.finaux_comptes)
    return list(acteurs.sd_comptes) or list(acteurs.finaux_comptes)


def comptes_visa_rh_pour(matricule: str) -> list[User]:
    """Qui donne le visa RH de la demande de cet agent. Celui qui tient le rôle ne vise pas sa propre demande : elle passe au niveau
    supérieur, le DAAF qui a délégué le rôle (ou, s'il est lui-même demandeur, personne n'est déduit)."""
    from .planification import _Acteurs

    titulaires = [compte for compte in comptes_visa_rh() if compte.username != matricule]
    if titulaires or matricule not in {compte.username for compte in comptes_visa_rh()}:
        return titulaires
    return [compte for compte in _Acteurs().finaux_comptes if compte.username != matricule]


def superieur_de(agent: Agent) -> User | None:
    """Le N+1 rattaché au compte de l'agent. Vide s'il n'y en a pas, ou s'il s'agit de l'agent lui-même."""
    compte = User.objects.filter(username=agent.matricule).select_related("profil__superieur").first()
    superieur = getattr(getattr(compte, "profil", None), "superieur", None)
    if superieur is None or not superieur.is_active or superieur.username == agent.matricule:
        return None
    return superieur


def nom_superieur(agent: Agent) -> str:
    superieur = superieur_de(agent)
    if superieur is None:
        return ""
    return superieur.get_full_name() or superieur.username


def signaler_absence_superieur(agent: Agent) -> str:
    """La demande ne part pas. Le DRH et les administrateurs sont prévenus, une fois, tant qu'ils n'ont pas lu l'alerte."""
    from django.db.models import Q

    message = f"{agent.nom_complet} ({agent.matricule}) n'est rattaché à aucun supérieur hiérarchique (N+1). Sa demande ne peut pas être transmise."
    destinataires = User.objects.filter(is_active=True).filter(
        Q(profil__administrateur=True) | Q(profil__role="Directeur", profil__structure__code="drh")
    ).exclude(username=agent.matricule).distinct()
    maintenant = timezone.now()
    for compte in destinataires:
        if Notification.objects.filter(destinataire=compte, titre=TITRE_SANS_N1, message=message[:280], lue=False).exists():
            continue
        Notification.objects.create(
            destinataire=compte, categorie="demande", titre=TITRE_SANS_N1, message=message[:280],
            # Le dossier GRH de l'agent : son profil n'est ouvert qu'à lui-même et à l'administrateur.
            lien=f"/app/dossiers/{agent.matricule}", creee_le=maintenant,
        )
    return f"{agent.nom_complet} n'est rattaché à aucun supérieur hiérarchique (N+1). La demande ne peut pas être transmise."


def matricule_n1(visa: VisaDemande) -> str:
    if (visa.reference or "").startswith(MARQUE_N1):
        return visa.reference[len(MARQUE_N1):]
    return ""


def adresser_au_superieur(demande: Demande, superieur: User) -> None:
    """La première étape encore ouverte est celle du N+1, et de lui seul."""
    visa = etape_courante(demande)
    if visa is None:
        return
    nom = (superieur.get_full_name() or superieur.username)[:120]
    fonction = (getattr(getattr(superieur, "profil", None), "fonction", "") or ETAPE_N1)[:160]
    visa.instance = ETAPE_N1
    visa.titulaire = nom
    visa.fonction = fonction
    visa.reference = f"{MARQUE_N1}{superieur.username}"[:80]
    visa.save(update_fields=["instance", "titulaire", "fonction", "reference"])
    demande.etape = f"Étape {visa.ordre} : {ETAPE_N1}"
    demande.responsable = nom[:140]
    demande.save(update_fields=["etape", "responsable"])


def realigner_n1() -> None:
    """Le N+1 d'un agent peut changer après le dépôt : le visa « supérieur hiérarchique » encore en attente suit le supérieur actuel.
    Sans supérieur actuel, le visa reste tel quel (le dépôt, lui, est refusé dans ce cas)."""
    visas = VisaDemande.objects.filter(avis="En attente", reference__startswith=MARQUE_N1).select_related("demande__agent")
    for visa in visas:
        demande = visa.demande
        if etape_courante(demande) is None or etape_courante(demande).pk != visa.pk:
            continue
        superieur = superieur_de(demande.agent)
        if superieur is None or superieur.username == matricule_n1(visa):
            continue
        adresser_au_superieur(demande, superieur)
        _prevenir_suivants(demande)


def deposer(agent: Agent, payload: dict, justificatif=None, pieces=None) -> str | None:
    """Ouvre le circuit. Retourne un message d'erreur, ou None."""
    acte = ActeDemandable.objects.filter(code=str(payload.get("type") or "").strip()).first()
    if acte is None:
        return "Choisissez l'acte demandé."
    if not acte.actif:
        return "Cet acte n'est plus proposé."
    fichiers = [fichier for fichier in (pieces or []) if fichier is not None]
    if justificatif is not None and justificatif not in fichiers:
        fichiers.insert(0, justificatif)
    if len(fichiers) > 5:
        return "Vous pouvez joindre 5 pièces au plus."
    precision = ""
    if acte.code == "autre":
        precision = " ".join(str(payload.get("precision") or "").split())
        if not precision:
            return "Précisez le type d'acte que vous demandez."
        if len(precision) > 140:
            return "Le type d'acte est trop long (140 caractères au plus)."
    motif = " ".join(str(payload.get("motif") or "").split())
    if not motif:
        return "Précisez le motif de votre demande."
    if len(motif) > 600:
        return "Le motif est trop long (600 caractères au plus)."
    debut = fin = None
    if acte.periode:
        debut = parse_date(str(payload.get("debut") or ""))
        fin = parse_date(str(payload.get("fin") or ""))
        if debut is None or fin is None:
            return "Indiquez la date de début et la date de fin."
        if fin < debut:
            return "La date de fin précède la date de début."
        if debut < aujourdhui():
            return "La date de début ne peut pas être dans le passé."
        if acte.code not in SANS_PLAFOND and (fin - debut).days + 1 > DUREE_MAX_JOURS:
            return f"Une absence ne peut pas dépasser {DUREE_MAX_JOURS} jours."
    if acte.justificatif_obligatoire and not fichiers:
        return "Joignez le justificatif de votre demande : cet acte n'est pas recevable sans pièce."
    for fichier in fichiers:
        erreur_fichier = _controler_justificatif(fichier)
        if erreur_fichier:
            return erreur_fichier
    if acte.code == "autorisation-speciale" and debut and fin:
        from .present import conges_agent

        restants = conges_agent(agent)["autorisations_restantes"] - _jours_en_cours(agent, acte.code)
        if jours_ouvres(debut, fin) > restants:
            return f"Il vous reste {max(0, restants)} jour(s) d'autorisation spéciale cette année : cette demande les dépasse."
    destinataire = " ".join(str(payload.get("destinataire") or "").split())[:160] if acte.destinataire else ""
    superieur = superieur_de(agent)
    sans_superieur = sans_n1(acte)
    if superieur is None and not sans_superieur:
        return signaler_absence_superieur(agent)
    etapes = etapes_circuit(acte.code)
    aujourd_hui = aujourdhui()
    from .parametres import libelle_echeance_hierarchie

    with transaction.atomic():
        demande = Demande.objects.create(
            reference=_reference(aujourd_hui.year),
            agent=agent,
            icone=acte.icone,
            etape=f"Étape 2 : {etapes[0][0]}",
            responsable=etapes[0][1] or "Avis attendu",
            echeance=libelle_echeance_hierarchie(),
            depose_le=aujourd_hui,
            categorie=CATEGORIE,
            type_acte=acte.code,
            nature=precision or acte.libelle,
            motif=motif,
            debut=debut,
            fin=fin,
            destinataire=destinataire,
            justificatif=fichiers[0] if fichiers else "",
        )
        from .models import PieceDemande

        for fichier in fichiers[1:]:
            PieceDemande.objects.create(demande=demande, fichier=fichier)
        VisaDemande.objects.create(
            demande=demande, ordre=1, instance="Requête déposée", titulaire=agent.nom_complet,
            fonction=agent.fonction or "Agent demandeur", avis="Déposée", commentaire=motif, date=aujourd_hui, fait_le=timezone.now(),
        )
        # Circuit par défaut sans N+1 : après le visa RH, l'acte suit le même parcours papier qu'un congé (rédaction, signature, courrier, remise).
        # Il en va de même, après le N+1 et le visa RH, pour un acte pour une période : tout circuit par défaut finit par le parcours papier.
        fin_de_circuit = [(libelle, LIBELLE_ACTEUR[acteur]) for _code, libelle, acteur in ETAPES_PAPIER] if not etapes_pour_acte(acte.code) else [LIVRAISON]
        suite = [*etapes, *fin_de_circuit]
        VisaDemande.objects.bulk_create(
            [
                VisaDemande(demande=demande, ordre=ordre, instance=instance, fonction=fonction or "Validation", avis="En attente")
                for ordre, (instance, fonction) in enumerate(suite, start=2)
            ]
        )
        if not sans_superieur and superieur is not None:
            adresser_au_superieur(demande, superieur)
        _prevenir_suivants(demande)
    return None


def _controler_justificatif(fichier) -> str | None:
    """Le justificatif est facultatif ; s'il est joint, c'est un PDF ou une image de 5 Mo au plus."""
    if fichier is None:
        return None
    if Path(getattr(fichier, "name", "") or "").suffix.lower() not in EXTENSIONS_JUSTIFICATIF:
        return "Le justificatif doit être un PDF ou une image (PNG, JPG, WEBP)."
    if fichier.size > TAILLE_MAX_JUSTIFICATIF:
        return "Le justificatif dépasse 5 Mo."
    return None


def _jours_en_cours(agent: Agent, code: str) -> int:
    """Jours ouvrés déjà demandés, pas encore décidés, pour ce type d'acte."""
    total = 0
    for item in agent.demandes.filter(categorie=CATEGORIE, type_acte=code, debut__isnull=False):
        if not item.etape.startswith("Clôturée"):
            total += jours_ouvres(item.debut, item.fin)
    return total


# Rapprochement avec le registre des absences (écran Carrières · Absences).
TYPE_AUTORISATION = {
    "permission-speciale": Absence.TypeAutorisation.PERMISSION,
    "autorisation-speciale": Absence.TypeAutorisation.SPECIALE,
    "permission": Absence.TypeAutorisation.AUTORISATION,
}


def _inscrire_absence(demande: Demande, aujourd_hui: date, motif: str) -> None:
    """L'acte délivré inscrit l'absence accordée : elle compte dans le solde et dans l'assiduité."""
    type_autorisation = TYPE_AUTORISATION.get(demande.type_acte)
    if type_autorisation is None or demande.debut is None or demande.fin is None:
        return
    Absence.objects.create(
        agent=demande.agent,
        nature=demande.nature,
        debut=demande.debut,
        fin=demande.fin,
        jours=jours_ouvres(demande.debut, demande.fin),
        statut="Justifiée",
        type_autorisation=type_autorisation,
        justificatif=f"Acte {demande.reference}",
        decision=Absence.Decision.VALIDEE,
        motif_decision=(motif or demande.motif)[:1000],
        decide_le=aujourd_hui,
    )


def est_permission(demande: Demande) -> bool:
    """Une permission (ou une autorisation d'absence) est un acte demandé pour une période.

    Elle a son onglet dans le profil, « Demande de permission », à côté de « Demande d'actes ».
    Même règle côté client (`estPermission`, DemandesActes.tsx).
    """
    return demande.categorie == CATEGORIE and demande.debut is not None


def lien_profil(demande: Demande) -> str:
    """Onglet du profil où l'agent suit sa demande : les permissions ont le leur, le reste reste sous les actes."""
    return "/app/agents?onglet=permissions" if est_permission(demande) else "/app/agents?onglet=demandes"


# Les demandes à viser (congés, permissions, actes, mutations) se traitent dans Mon espace › Mon équipe.
LIEN_A_VISER = "/app/mon-equipe/validations"


def _prevenir_suivants(demande: Demande) -> None:
    """Prévient celui qui peut viser l'étape en cours : le N+1 nommé, ou les rôles de l'étape suivante.

    Appelée après chaque dépôt et chaque visa (congés, permissions, actes, mutations) : c'est là qu'une étape
    que personne ne peut viser est passée, avant de prévenir.
    """
    passer_etapes_sans_valideur(demande)
    visa = etape_courante(demande)
    if visa is None:
        return
    agent = demande.agent
    titre = {"conge": "Demande de congé à viser", "mutation": "Demande de mutation à viser"}.get(
        demande.categorie, "Demande de permission à viser" if est_permission(demande) else "Demande d'acte à viser"
    )
    message = f"{agent.nom_complet} · {demande.nature}."
    lien = LIEN_A_VISER
    cible = matricule_n1(visa)
    if cible:
        compte = User.objects.filter(username=cible, is_active=True).exclude(username=agent.matricule).first()
        if compte is not None:
            Notification.objects.create(
                destinataire=compte, categorie="demande", titre=titre, message=message, lien=lien, creee_le=timezone.now(),
            )
        return
    candidats = comptes_visa_rh_pour(agent.matricule) if visa.instance == INSTANCE_RH else User.objects.filter(profil__role__in=roles_pour(visa.instance))
    for compte in candidats:
        if compte.username == agent.matricule or not peut_decider(compte, demande):
            continue
        Notification.objects.create(
            destinataire=compte, categorie="demande", titre=titre, message=message, lien=lien, creee_le=timezone.now(),
        )


def etape_courante(demande: Demande) -> VisaDemande | None:
    """Prochain visa à apposer ; la délivrance n'est pas un visa."""
    return demande.visas.filter(avis="En attente").exclude(instance__in=SANS_VISA).order_by("ordre").first()


def peut_decider(user, demande: Demande, portee: "PorteeValideurs | None" = None) -> bool:
    """Le rôle de l'étape en cours, dans son périmètre ; jamais sur sa propre demande.
    `portee` garde le périmètre de l'utilisateur d'une demande à l'autre, pour les listes."""
    from .utilisateurs import perimetre_matricules

    if user.username == demande.agent.matricule:
        return False
    visa = etape_courante(demande)
    if visa is None:
        return False
    cible = matricule_n1(visa)
    if cible:
        return user.username == cible
    if visa.instance == INSTANCE_RH:
        return user.id in {compte.id for compte in comptes_visa_rh_pour(demande.agent.matricule)}
    role = getattr(getattr(user, "profil", None), "role", "")
    if role not in roles_pour(visa.instance):
        return False
    if portee is not None:
        return portee.couvre(user, demande.agent.matricule)
    perimetre = perimetre_matricules(user)
    return perimetre is None or demande.agent.matricule in perimetre


def visa_initial(demande: Demande) -> VisaDemande | None:
    """Premier visa du circuit (celui qui suit le dépôt), étapes passées exclues."""
    return demande.visas.filter(ordre__gt=1).exclude(instance__in=SANS_VISA).exclude(avis=SANS_OBJET).order_by("ordre").first()


def visa_final(demande: Demande) -> VisaDemande | None:
    """Dernier visa du circuit : celui qui délivre l'acte."""
    return demande.visas.filter(ordre__gt=1).exclude(instance__in=SANS_VISA).exclude(avis=SANS_OBJET).order_by("-ordre").first()


class PorteeValideurs:
    """Les comptes qui visent et leur périmètre, lus une fois pour toute une série de demandes."""

    def __init__(self) -> None:
        self._perimetres: dict[int, set[str] | None] = {}
        self._par_roles: dict[frozenset[str], list[User]] = {}

    def comptes(self, roles: set[str]) -> list[User]:
        cle = frozenset(roles)
        if cle not in self._par_roles:
            self._par_roles[cle] = list(
                User.objects.filter(is_active=True, profil__role__in=cle).select_related("profil__structure").order_by("last_name", "first_name")
            )
        return self._par_roles[cle]

    def couvre(self, compte: User, matricule: str) -> bool:
        from .utilisateurs import perimetre_matricules

        if compte.pk not in self._perimetres:
            self._perimetres[compte.pk] = perimetre_matricules(compte)
        perimetre = self._perimetres[compte.pk]
        return perimetre is None or matricule in perimetre


def _rang(compte: User, instance: str) -> int:
    """0 pour la personne attendue à l'étape (le directeur de la DRH pour le visa DRH), 1 pour un autre rôle habilité."""
    profil = compte.profil
    if instance == "Visa DRH":
        return 0 if profil.role == "Directeur" and getattr(profil.structure, "code", "") == "drh" else 1
    return 0 if profil.role == ROLE_PRINCIPAL.get(instance, instance) else 1


def valideurs_etape(demande: Demande, visa: VisaDemande, portee: PorteeValideurs | None = None) -> list[User]:
    """Les personnes concernées par une étape : le N+1 nommé, sinon ceux qui peuvent la viser (la règle de
    `peut_decider` : le rôle de l'étape, l'agent dans leur périmètre), en préférant le rôle attendu à l'étape."""
    agent = demande.agent.matricule
    cible = matricule_n1(visa)
    if cible:
        return list(User.objects.filter(username=cible, is_active=True).exclude(username=agent))
    if visa.instance == INSTANCE_RH:
        return comptes_visa_rh_pour(agent)
    portee = portee or PorteeValideurs()
    habilites = [compte for compte in portee.comptes(roles_pour(visa.instance)) if compte.username != agent and portee.couvre(compte, agent)]
    if not habilites:
        return []
    meilleur = min(_rang(compte, visa.instance) for compte in habilites)
    return [compte for compte in habilites if _rang(compte, visa.instance) == meilleur]


def _noms(comptes: list[User]) -> str:
    noms = [compte.get_full_name() or compte.username for compte in comptes]
    if len(noms) <= 1:
        return noms[0] if noms else ""
    if len(noms) <= 3:
        return f"{', '.join(noms[:-1])} ou {noms[-1]}"
    return f"{', '.join(noms[:2])} ou {len(noms) - 2} autres"


def chaine_affichee(demande: Demande, portee: PorteeValideurs | None = None) -> list[tuple[VisaDemande, str]]:
    """La chaîne de validation telle qu'on la montre, pour toute demande (congé, permission, acte, mutation).

    Chaque étape porte le nom de la personne concernée : celle qui a visé, ou, pour une étape à venir, celle qui doit
    viser. Une étape passée (« Sans objet ») n'apparaît pas, ni une étape à venir que personne ne peut viser ; l'étape
    en cours et la dernière restent toujours, avec « Aucun valideur désigné » quand personne ne peut les viser.
    """
    visas = sorted(demande.visas.all(), key=lambda visa: visa.ordre)
    if demande.categorie not in CIRCUITS_VISES:
        # Autres circuits (formation…) : leurs valideurs ne suivent pas cette règle, la chaîne reste telle quelle.
        return [(visa, visa.titulaire) for visa in visas if visa.avis != SANS_OBJET]
    validations = [visa for visa in visas if visa.ordre > 1 and visa.instance not in SANS_VISA and visa.avis != SANS_OBJET]
    derniere = validations[-1].ordre if validations else None
    courante = next((visa.ordre for visa in validations if visa.avis == "En attente"), None)
    portee = portee or PorteeValideurs()
    chaine = []
    for visa in visas:
        if visa.avis == SANS_OBJET:
            continue
        titulaire = visa.titulaire
        if visa.avis == "En attente" and visa.ordre > 1 and visa.instance not in SANS_VISA:
            comptes = valideurs_etape(demande, visa, portee)
            if not comptes and visa.ordre not in (courante, derniere):
                continue
            titulaire = titulaire or _noms(comptes) or AUCUN_VALIDEUR
        chaine.append((visa, titulaire))
    return chaine


def passer_etapes_sans_valideur(demande: Demande) -> None:
    """Une étape que personne ne peut viser dans la hiérarchie de l'agent est passée (« Sans objet ») et la demande
    va à la suivante. La dernière ne l'est jamais : elle garde la décision finale."""
    if demande.categorie not in CIRCUITS_VISES:
        return
    derniere = visa_final(demande)
    portee = PorteeValideurs()
    passee = False
    visa = etape_courante(demande)
    while visa is not None and (derniere is None or visa.pk != derniere.pk) and not valideurs_etape(demande, visa, portee):
        visa.avis, visa.date, visa.fait_le = SANS_OBJET, aujourdhui(), timezone.now()
        visa.commentaire = "Aucune personne concernée dans la hiérarchie de l'agent : étape passée."
        visa.save(update_fields=["avis", "date", "fait_le", "commentaire"])
        passee = True
        visa = etape_courante(demande)
    if passee and visa is not None:
        demande.etape = f"Étape {visa.ordre} : {visa.instance}"
        demande.responsable = (visa.titulaire or visa.fonction or "Avis attendu")[:140]
        demande.save(update_fields=["etape", "responsable"])


def decider(demande: Demande, acteur, sens: str, motif: str) -> str | None:
    """Vise ou refuse l'étape en cours. Le refus exige un motif ; le dernier visa délivre l'acte."""
    if sens not in {"valider", "refuser"}:
        return "Décision inconnue : « valider » ou « refuser » attendu."
    motif = " ".join((motif or "").split())[:600]
    if sens == "refuser" and not motif:
        return "Le motif du refus est obligatoire."
    visa = etape_courante(demande)
    if visa is None:
        return "Cette demande n'attend plus de décision."
    nom = acteur.get_full_name() or acteur.username
    fonction = getattr(getattr(acteur, "profil", None), "fonction", "") or nom
    aujourd_hui = timezone.localdate()
    delivre = False
    with transaction.atomic():
        visa.titulaire, visa.fonction, visa.date, visa.fait_le = nom, fonction, aujourd_hui, timezone.now()
        if sens == "refuser":
            visa.avis, visa.commentaire = "Refusée", motif
            visa.save()
            demande.visas.filter(avis="En attente").update(avis="Sans suite")
            demande.etape, demande.responsable = CLOTURE_REFUS
            demande.echeance = "Aucune suite"
            _solder_registre(demande, False, motif, aujourd_hui)
            if demande.categorie == "mutation":
                from .mutations import refuser

                refuser(demande, motif)
        else:
            suivant = demande.visas.filter(ordre__gt=visa.ordre, avis="En attente").exclude(instance__in=SANS_VISA).order_by("ordre").first()
            visa.avis, visa.commentaire = "Favorable", motif or "Visa apposé."
            visa.signature = copie_signature(acteur)
            visa.reference = f"MPEEP-{aujourd_hui.year}-{demande.id:05d}" if suivant is None else ""
            visa.save()
            if suivant is None and demande.categorie == "mutation":
                from .mutations import accorder

                delivre = True
                accorder(demande, aujourd_hui)
            elif suivant is None and demande.categorie == "conge" and a_un_parcours(demande):
                # Accord de la hiérarchie obtenu : l'acte original va se rédiger, se signer et se remettre ; le congé n'est
                # décompté qu'à la signature.
                demarrer(demande)
            elif suivant is None and demande.categorie == "conge":
                delivre = True
                _accorder_conge(demande, aujourd_hui)
            elif suivant is None and demande.categorie == CATEGORIE and a_un_parcours(demande):
                # Visa RH obtenu : l'acte suit le parcours papier du congé, sans N+1.
                demarrer(demande)
            elif suivant is None:
                delivre = True
                _inscrire_absence(demande, aujourd_hui, motif)
                # Toutes les validations sont obtenues : le secrétariat imprime, fait signer, puis verse le document signé.
                demande.etape, demande.responsable = A_SIGNER
                demande.echeance = "Signature en cours"
            else:
                demande.etape = f"Étape {suivant.ordre} : {suivant.instance}"
                demande.responsable = suivant.fonction or "Avis attendu"
        if not (sens != "refuser" and suivant is None and demande.categorie in {"conge", CATEGORIE} and a_un_parcours(demande)):
            demande.save(update_fields=["etape", "responsable", "echeance"])
        _prevenir(demande, delivre, sens == "refuser", motif)
    # Le demandeur tient le rôle RH et son N+1 vient de viser : le même visa vaut pour l'étape RH, sans second clic.
    suivante = etape_courante(demande) if sens == "valider" and not delivre else None
    if suivante is not None and suivante.instance == INSTANCE_RH and demande.agent.matricule in {c.username for c in comptes_visa_rh()}:
        if [c.pk for c in comptes_visa_rh_pour(demande.agent.matricule)] == [acteur.pk]:
            return decider(demande, acteur, "valider", "Visa RH donné avec celui du N+1 : le demandeur tient lui-même le rôle RH.")
    return None


def _solder_registre(demande: Demande, accordee: bool, motif: str, aujourd_hui: date) -> None:
    """Une absence demandée figure aussi au registre : l'issue du circuit la décide, sans seconde validation."""
    Absence.objects.filter(demande=demande, decision=Absence.Decision.EN_ATTENTE).update(
        decision=Absence.Decision.VALIDEE if accordee else Absence.Decision.INVALIDEE,
        statut="Justifiée" if accordee else "Injustifiée",
        motif_decision=(motif or ("Demande accordée au terme du circuit de validation." if accordee else "Demande refusée."))[:1000],
        decide_le=aujourd_hui,
    )


def _clore_acte(demande: Demande, aujourd_hui: date) -> None:
    """Acte signé (parcours papier) : la demande est close ; l'acte reste à remettre à l'agent par le service courrier."""
    _inscrire_absence(demande, aujourd_hui, "")
    demande.etape = CLOTURE_OK[0]
    demande.responsable = "Original à retirer auprès du service courrier"
    demande.echeance = "Acte signé"


def _accorder_conge(demande: Demande, aujourd_hui: date) -> None:
    """Dernier visa d'un congé : la demande est close, le congé annuel est décompté du reliquat de l'agent."""
    VisaDemande.objects.filter(demande=demande, instance=PAPIER_CONGE).update(
        avis="Accordé", titulaire="Direction des Ressources Humaines", fonction="Notification à l'agent",
        date=aujourd_hui, commentaire="Le congé est accordé : l'agent est notifié.",
    )
    demande.etape, demande.responsable = CLOTURE_CONGE
    demande.echeance = "Terminée"
    _solder_registre(demande, True, "", aujourd_hui)
    trouve = re.search(r"\((\d+) j", demande.nature)
    if trouve and "annuel" in demande.nature.lower():
        Agent.objects.filter(pk=demande.agent_id).update(conges_consommes=F("conges_consommes") + int(trouve.group(1)))
        from .droits_conges import consommer, exercice_a_attribuer

        # L'exercice dont relève ce congé est celui choisi au dépôt ; à défaut, celui que désignent les droits.
        demande.exercice = demande.exercice or exercice_a_attribuer(demande.agent)
        demande.save(update_fields=["exercice"])
        consommer(demande.agent, int(trouve.group(1)), demande.exercice)


def _prevenir(demande: Demande, delivre: bool, refuse: bool, motif: str) -> None:
    """Prévient l'agent de l'issue, ou le prochain responsable quand le circuit continue."""
    if not (delivre or refuse):
        _prevenir_suivants(demande)
        return
    if delivre and demande.categorie != "mutation":
        prevenir_secretariat(demande)
    compte = User.objects.filter(username=demande.agent.matricule).first()
    if compte is None:
        return
    if demande.categorie == "mutation":
        return  # la mutation informe elle-même l'agent et celui qui l'a demandée (mutations.py)
    conge = demande.categorie == "conge"
    if delivre:
        titre, message = (
            ("Votre congé est accordé", f"{demande.nature} : toutes les validations sont obtenues.")
            if conge
            else ("Votre demande est validée", f"{demande.nature} : toutes les validations sont obtenues, le document part à la signature.")
        )
    else:
        refus = "Demande de congé refusée" if conge else "Demande de permission refusée" if est_permission(demande) else "Demande d'acte refusée"
        titre, message = refus, f"{demande.nature} : {motif}"[:280]
    Notification.objects.create(
        destinataire=compte, categorie="demande", titre=titre, message=message,
        lien=lien_profil(demande), creee_le=timezone.now(),
    )


def prevenir_secretariat(demande: Demande) -> None:
    """Prévient le secrétariat qu'un document validé de bout en bout attend d'être imprimé."""
    from .secretariat import comptes_secretariat

    for compte in comptes_secretariat(demande.agent.matricule):
        Notification.objects.create(
            destinataire=compte, categorie="demande", titre="Document à imprimer et à faire signer",
            message=f"{demande.agent.nom_complet} · {demande.nature}."[:280], lien="/app/secretariat", creee_le=timezone.now(),
        )


def delivree(demande: Demande) -> bool:
    return demande.categorie == CATEGORIE and demande.etape.startswith("Clôturée : acte délivré")
