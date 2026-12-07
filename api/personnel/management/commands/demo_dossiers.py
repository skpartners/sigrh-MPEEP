"""Dossiers de démonstration entre un responsable et ses collaborateurs : cinq courriers et cinq tâches, de l'enregistrement au traitement.

    python manage.py demo_dossiers --chef 491160T              # aperçu : la base visée, l'équipe retenue, rien n'est écrit
    python manage.py demo_dossiers --chef 491160T --appliquer
    python manage.py demo_dossiers --chef 372511W --jeu personnel --appliquer

`--jeu` choisit le thème : `budget` (chef de service, par défaut) ou `personnel` (sous-direction du personnel). L'équipe retenue est
formée des collaborateurs directs du responsable d'abord, puis du reste de son périmètre, quatre personnes au plus.

Les dossiers passent par les vues de l'application (périmètre d'imputation, notifications, journal) : le responsable n'impute qu'à
ses collaborateurs, et la commande refuse si le compte n'en a aucun. Les dates sont ensuite reculées pour que les décomptes (jours
d'ouverture, retards, relances) aient du sens. Tout est écrit dans une seule transaction : en cas d'échec, rien n'est ajouté.

Les collaborateurs reçoivent les notifications habituelles ; `--sans-notification` les marque comme lues. Rejouée, la commande
refuse : les dossiers de démonstration de ce responsable sont déjà là. Sauvegardez la base avant `--appliquer`.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate

from personnel import dossiers_en_cours as vues
from personnel.dossiers_perimetre import collaborateurs
from personnel.models import DossierEnCours, ImputationDossier, JournalDossier, Notification

NOMBRE_MAX = 4

# Chaque dossier : ses champs (les délais en jours par rapport à aujourd'hui), à qui il est confié (rang dans l'équipe), puis ce que
# font les collaborateurs. Du plus ancien au plus récent : les numéros d'enregistrement suivent la chronologie.
# Premier jeu : un chef de service du budget et son équipe.
SCENARIOS_BUDGET = [
    {
        "nature": "courrier", "objet": "Attestation de disponibilité de crédits pour le marché de fournitures de bureau", "provenance": "Direction des Marchés Publics",
        "reference_courrier": "N° 2026/0278/DMP", "date_courrier": -18, "recu": -15, "delai": -8, "a": [0], "execution": 0, "cases": ["verification", "reponse"],
        "instruction": "Établir l'attestation après vérification de la ligne budgétaire.", "depuis": 15, "fini": 6,
        "actions": [("vu", 0), ("terminer", 0, "Attestation établie après vérification de la ligne 6051 et transmise à la Direction des Marchés Publics.")],
    },
    {
        "nature": "tache", "objet": "Classer les justificatifs du 3e trimestre", "traitement": "Classer et numéroter les pièces par bordereau.", "delai": -4,
        "a": [3], "cases": ["classement"], "instruction": "À ranger dans les chemises du trimestre.", "depuis": 11, "fini": 6,
        "actions": [("vu", 3), ("terminer", 3, "Pièces classées et numérotées : 6 bordereaux.")],
    },
    {
        "nature": "courrier", "objet": "Demande de pièces justificatives de la régie d'avances du 3e trimestre", "provenance": "Direction des Affaires Financières",
        "reference_courrier": "N° 2026/0411/DAF/SB", "date_courrier": -12, "recu": -10, "delai": -2, "relance": -1, "a": [1], "execution": 1,
        "cases": ["verification", "necessaire"], "instruction": "Rassembler les pièces manquantes et vérifier les montants avant transmission.", "depuis": 10,
        "actions": [("avancement", 1, "Il manque trois justificatifs de dépenses de septembre : le comptable de la régie les a réclamés.")],
    },
    {
        "nature": "courrier", "objet": "Avis de virement de la dotation du 4e trimestre", "provenance": "Agence Comptable Centrale du Trésor",
        "reference_courrier": "N° 2026/7788/ACCT", "date_courrier": -10, "recu": -9, "a": [3], "cases": ["information", "classement"],
        "instruction": "Pour information et classement.", "depuis": 9, "fini": 1, "actions": [("terminer", 3, "Avis classé au dossier de la dotation.")],
    },
    {
        "nature": "tache", "objet": "Vérifier les arriérés de paiement des fournisseurs", "traitement": "Lister les factures impayées depuis plus de 60 jours et les rapprocher des engagements.",
        "delai": -2, "a": [2], "execution": 2, "cases": ["verification", "urgence"], "instruction": "Urgent : le point est attendu à la sous-direction.", "depuis": 8,
        "actions": [("avancement", 2, "Liste établie : 14 factures de plus de 60 jours, rapprochement en cours.")],
    },
    {
        "nature": "tache", "objet": "Rédiger la note de présentation du budget rectificatif", "traitement": "Note de deux pages pour la sous-direction, avec le tableau des variations.",
        "delai": 2, "relance": 3, "a": [0], "cases": ["examen_reponse"], "instruction": "Je relis la note avant son départ à la sous-direction.", "depuis": 6,
        "actions": [
            ("avancement", 0, "Note rédigée, tableau des variations joint."),
            ("provisoire", 0, "Note remise au responsable : la validation de la sous-direction est attendue."),
        ],
    },
    {
        "nature": "tache", "objet": "Préparer le projet de budget 2027 du service", "traitement": "Consolider les prévisions des bureaux et produire le tableau récapitulatif des besoins.",
        "delai": 11, "relance": 6, "a": [1, 0], "execution": 1, "cases": ["etude", "necessaire"],
        "instruction": "Répartition : dépenses de fonctionnement d'un côté, investissements de l'autre ; tableau commun à rendre ensemble.", "depuis": 5,
        "actions": [("vu", 0), ("avancement", 1, "Prévisions de fonctionnement recueillies auprès de 4 bureaux sur 6.")],
    },
    {
        "nature": "courrier", "objet": "Demande de situation d'exécution du budget du 4e trimestre 2026", "provenance": "Direction Générale du Budget et des Finances",
        "reference_courrier": "N° 2026/1184/MEF/DGBF", "date_courrier": -7, "recu": -4, "delai": 7, "relance": 4, "traitement": "Réponse à la DGBF sous couvert du directeur.",
        "a": [0], "execution": 0, "cases": ["etude", "examen_reponse"], "instruction": "Préparer le tableau d'exécution par ligne budgétaire avant la réunion de cadrage.",
        "depuis": 4, "actions": [("avancement", 0, "Données d'exécution récupérées auprès de la régie : le tableau est en cours de construction.")],
    },
    {
        "nature": "courrier", "objet": "Calendrier des conférences budgétaires 2027", "provenance": "Cabinet du Ministre", "reference_courrier": "N° 0932/MPEEP/CAB",
        "date_courrier": -3, "recu": -2, "delai": 4, "a": [2, 3], "cases": ["information", "affichage"],
        "instruction": "Diffuser le calendrier aux bureaux et signaler les contraintes de date.", "depuis": 2, "actions": [("vu", 2)],
    },
    {
        "nature": "tache", "objet": "Mettre à jour le tableau de suivi des engagements", "traitement": "Intégrer les engagements de novembre et rapprocher les soldes par ligne.",
        "delai": 5, "a": [2], "cases": ["necessaire", "suivi"], "instruction": "À tenir à jour chaque semaine.", "depuis": 1, "actions": [],
    },
]

# Second jeu : un sous-directeur du personnel, qui impute à ses chefs de service, à sa secrétaire et à leurs équipes.
SCENARIOS_PERSONNEL = [
    {
        "nature": "courrier", "objet": "Demande de la situation des agents admis à la retraite en 2027", "provenance": "Direction Générale de la Fonction Publique",
        "reference_courrier": "N° 2026/0845/MFP/DGFP", "date_courrier": -19, "recu": -16, "delai": -9, "a": [0], "execution": 0, "cases": ["etude", "reponse"],
        "instruction": "Dresser la liste des agents concernés avec leur date de départ et préparer la réponse.", "depuis": 16, "fini": 7,
        "actions": [("vu", 0), ("terminer", 0, "Liste de 23 agents établie et réponse transmise à la Direction Générale de la Fonction Publique.")],
    },
    {
        "nature": "tache", "objet": "Mettre à jour le tableau des effectifs par corps et par grade", "traitement": "Reprendre les mouvements d'octobre et de novembre.",
        "delai": -5, "a": [1], "cases": ["necessaire", "classement"], "instruction": "Tableau à joindre au dossier de la conférence d'effectifs.", "depuis": 12, "fini": 6,
        "actions": [("vu", 1), ("terminer", 1, "Tableau mis à jour au 30 novembre : 412 agents, écarts expliqués en note.")],
    },
    {
        "nature": "courrier", "objet": "Réclamation d'un agent sur la prise en compte de son ancienneté", "provenance": "Agent de la Direction des Affaires Financières",
        "reference_courrier": "N° 2026/0316/DAF/SP", "date_courrier": -12, "recu": -11, "delai": -3, "relance": -1, "a": [0], "execution": 0,
        "cases": ["verification", "examen_reponse"], "instruction": "Vérifier la carrière de l'agent et proposer une réponse motivée.", "depuis": 11,
        "actions": [("avancement", 0, "Il manque l'arrêté de reclassement de 2019 : copie demandée aux archives.")],
    },
    {
        "nature": "courrier", "objet": "Transmission des arrêtés d'avancement de grade de la campagne 2026", "provenance": "Direction des Ressources Humaines",
        "reference_courrier": "N° 2026/1022/DRH", "date_courrier": -10, "recu": -9, "a": [2], "cases": ["information", "classement"],
        "instruction": "Pour information et classement dans les dossiers individuels.", "depuis": 9, "fini": 2,
        "actions": [("terminer", 2, "Arrêtés enregistrés et classés dans les dossiers individuels.")],
    },
    {
        "nature": "tache", "objet": "Vérifier les dossiers d'avancement en instance", "traitement": "Recenser les dossiers incomplets et relancer les structures concernées.",
        "delai": -2, "a": [1], "execution": 1, "cases": ["verification", "urgence"], "instruction": "Urgent : le point est attendu avant la commission d'avancement.", "depuis": 8,
        "actions": [("avancement", 1, "17 dossiers contrôlés sur 31 : 6 incomplets, les structures ont été relancées.")],
    },
    {
        "nature": "tache", "objet": "Préparer la note de présentation du plan de formation 2027", "traitement": "Note de deux pages avec les besoins recensés par direction.",
        "delai": 3, "relance": 3, "a": [0], "cases": ["etude", "examen_reponse"], "instruction": "À relire avant son envoi à la Direction des Ressources Humaines.", "depuis": 6,
        "actions": [
            ("avancement", 0, "Besoins de 9 directions consolidés, projet de note rédigé."),
            ("provisoire", 0, "Projet remis au sous-directeur : la validation de la Direction des Ressources Humaines est attendue."),
        ],
    },
    {
        "nature": "tache", "objet": "Établir le calendrier des congés annuels 2027 de la sous-direction", "traitement": "Recueillir les souhaits de chacun et proposer un calendrier sans rupture de service.",
        "delai": 12, "relance": 7, "a": [1, 2], "execution": 1, "cases": ["necessaire", "suivi"],
        "instruction": "Chacun recueille les souhaits de son équipe ; calendrier commun à rendre ensemble.", "depuis": 5,
        "actions": [("vu", 2), ("avancement", 1, "Souhaits recueillis auprès de 6 agents sur 11.")],
    },
    {
        "nature": "courrier", "objet": "Demande d'état des effectifs par direction au 30 novembre 2026", "provenance": "Cabinet du Ministre",
        "reference_courrier": "N° 1187/MPEEP/CAB", "date_courrier": -6, "recu": -4, "delai": 6, "relance": 4, "traitement": "Réponse sous couvert du directeur.",
        "a": [0], "execution": 0, "cases": ["information", "reponse"], "instruction": "Produire l'état par direction, avec les vacances de poste.", "depuis": 4,
        "actions": [("avancement", 0, "Données recueillies pour 7 directions sur 10 ; trois sont en attente.")],
    },
    {
        "nature": "courrier", "objet": "Invitation à la session sur la gestion prévisionnelle des effectifs", "provenance": "Direction des Ressources Humaines",
        "reference_courrier": "N° 0451/DRH/SF", "date_courrier": -3, "recu": -2, "delai": 5, "a": [1, 2], "cases": ["information", "affichage"],
        "instruction": "Diffuser l'invitation et recueillir les noms des participants.", "depuis": 2, "actions": [("vu", 1)],
    },
    {
        "nature": "tache", "objet": "Recenser les agents sans fiche de poste", "traitement": "Établir la liste par structure et la transmettre aux responsables concernés.",
        "delai": 8, "a": [2], "cases": ["necessaire", "suivi"], "instruction": "Liste à tenir à jour jusqu'à la fin du mois.", "depuis": 1, "actions": [],
    },
]

JEUX = {"budget": SCENARIOS_BUDGET, "personnel": SCENARIOS_PERSONNEL}


class Command(BaseCommand):
    help = "Ajoute des courriers et des tâches de démonstration entre un responsable et ses collaborateurs (aperçu par défaut)."

    def add_arguments(self, parser):
        parser.add_argument("--chef", required=True, help="Matricule du responsable qui impute et confie (ex. 491160T).")
        parser.add_argument("--jeu", choices=sorted(JEUX), default="budget", help="Thème des dossiers : budget (chef de service) ou personnel (sous-direction du personnel).")
        parser.add_argument("--appliquer", action="store_true", help="Écrit les dossiers en base (sans cette option : aperçu).")
        parser.add_argument("--sans-notification", action="store_true", help="Marque comme lues les notifications créées pour les collaborateurs.")

    def handle(self, *args, chef, jeu="budget", appliquer=False, sans_notification=False, **options):
        scenarios = JEUX[jeu]
        base = settings.DATABASES["default"]
        self.stdout.write(f"Base visée : {base['ENGINE'].rsplit('.', 1)[-1]} | {base.get('NAME')} | {base.get('HOST') or 'fichier local'}")
        with connection.cursor() as curseur:
            colonnes = {colonne.name for colonne in connection.introspection.get_table_description(curseur, DossierEnCours._meta.db_table)}
        if "nature" not in colonnes:
            raise CommandError("Cette base n'a pas les dernières migrations (dossiers : courrier et tâche). Appliquez-les (make deploiement) avant de relancer.")

        responsable = User.objects.filter(username=chef, is_active=True, profil__isnull=False).select_related("profil").first()
        if responsable is None:
            raise CommandError(f"Aucun compte actif de matricule « {chef} » sur cette base.")
        # Les collaborateurs directs d'abord (chefs de service, secrétaire), puis le reste du périmètre.
        tous = list(collaborateurs(responsable))
        equipe = ([compte for compte in tous if compte.profil.superieur_id == responsable.pk] + [compte for compte in tous if compte.profil.superieur_id != responsable.pk])[:NOMBRE_MAX]
        if not equipe:
            raise CommandError(
                f"{responsable.get_full_name() or chef} n'a aucun collaborateur sur cette base (rôle « {responsable.profil.role} »). On n'impute qu'à ses collaborateurs : "
                "désignez-le responsable de son service et rattachez-lui son équipe dans l'application, puis relancez l'aperçu."
            )
        if not (vues._peut_enregistrer(responsable) and vues._peut_confier(responsable)):
            raise CommandError(f"Le rôle « {responsable.profil.role} » n'enregistre pas de courrier : il faut un rôle de responsable.")
        objets = [scenario["objet"] for scenario in scenarios]
        if DossierEnCours.objects.filter(enregistre_par=responsable, objet__in=objets).exists():
            raise CommandError("Les dossiers de démonstration de ce responsable sont déjà sur cette base : rien n'est ajouté.")

        def collegue(rang: int) -> User:
            return equipe[rang % len(equipe)]

        self.stdout.write(f"Responsable : {responsable.get_full_name()} ({chef}) — {responsable.profil.role}")
        self.stdout.write("Collaborateurs retenus : " + ", ".join(f"{compte.get_full_name()} ({compte.username})" for compte in equipe))
        for scenario in scenarios:
            destinataires = ", ".join(sorted({collegue(rang).get_full_name() for rang in scenario["a"]}))
            self.stdout.write(f"  {scenario['nature']:<8} {scenario['objet'][:68]:<68} → {destinataires}")
        if not appliquer:
            self.stdout.write("APERÇU : rien n'est écrit. Relancez avec --appliquer une fois la base sauvegardée.")
            return

        with transaction.atomic():
            derniere = Notification.objects.order_by("-id").values_list("id", flat=True).first() or 0
            creees = [self._creer(scenario, responsable, collegue) for scenario in scenarios]
            if sans_notification:
                Notification.objects.filter(id__gt=derniere).update(lue=True)
        self.stdout.write(self.style.SUCCESS(f"{len(creees)} dossiers ajoutés : " + ", ".join(creees)))

    def _creer(self, scenario: dict, responsable: User, collegue) -> str:
        aujourdhui = timezone.localdate()

        def jour(decalage: int) -> str:
            return (aujourdhui + timedelta(days=decalage)).isoformat()

        corps = {
            "nature": scenario["nature"], "objet": scenario["objet"], "instruction": scenario["instruction"], "instructions_cochees": scenario["cases"],
            "impute_a": [collegue(rang).username for rang in scenario["a"]], "responsable_suivi": responsable.username,
        }
        for cle in ("provenance", "reference_courrier", "traitement"):
            if scenario.get(cle):
                corps[cle] = scenario[cle]
        for cle, decalage in (("date_courrier", "date_courrier"), ("recu_le", "recu"), ("delai", "delai"), ("prochaine_relance", "relance")):
            if decalage in scenario:
                corps[cle] = jour(scenario[decalage])
        if "execution" in scenario:
            corps["responsable_execution"] = collegue(scenario["execution"]).username

        dossier = self._appeler(vues.dossiers, responsable, "post", corps)
        for action, rang, *texte in scenario["actions"]:
            compte = collegue(rang)
            if action == "vu":
                self._appeler(vues.dossier, compte, "get", pk=dossier["id"])
            elif action == "avancement":
                self._appeler(vues.avancement, compte, "post", {"texte": texte[0]}, pk=dossier["id"])
            elif action == "provisoire":
                self._appeler(vues.statut, compte, "post", {"statut": "traite_provisoire", "texte": texte[0]}, pk=dossier["id"])
            elif action == "terminer":
                part = next(item["id"] for item in dossier["imputations"] if item["a"]["matricule"] == compte.username)
                self._appeler(vues.terminer, compte, "post", {"texte": texte[0]}, pk=part)
        self._dater(dossier["id"], scenario["depuis"], scenario.get("fini"))
        return dossier["reference"]

    @staticmethod
    def _appeler(vue, compte: User, methode: str, corps: dict | None = None, **url) -> dict:
        """Appelle la vue comme le ferait `compte` : mêmes droits, mêmes refus, sans passer par le réseau."""
        fabrique = APIRequestFactory()
        requete = fabrique.get("/") if methode == "get" else getattr(fabrique, methode)("/", corps or {}, format="json")
        force_authenticate(requete, user=compte)
        reponse = vue(requete, **url)
        if reponse.status_code >= 300:
            raise CommandError(f"{vue.__name__} a refusé ({reponse.status_code}) pour {compte.username} : {reponse.data}")
        return reponse.data

    @staticmethod
    def _dater(dossier_id: int, depuis: int, fini: int | None) -> None:
        """Fait remonter le dossier de `depuis` jours ; `fini` : nombre de jours après lesquels les parts ont été rendues."""
        debut = timezone.now() - timedelta(days=depuis)
        fin = debut + timedelta(days=fini) if fini is not None else None
        traite = DossierEnCours.objects.get(pk=dossier_id).statut == DossierEnCours.Statut.TRAITE
        DossierEnCours.objects.filter(pk=dossier_id).update(ouvert_le=debut, traite_le=fin if traite else None)
        for imputation in ImputationDossier.objects.filter(dossier_id=dossier_id):
            ImputationDossier.objects.filter(pk=imputation.pk).update(
                imputee_le=debut,
                vue_le=debut + timedelta(hours=3) if imputation.vue_le else None,
                terminee_le=fin if imputation.terminee_le else None,
            )
        for rang, ligne in enumerate(JournalDossier.objects.filter(dossier_id=dossier_id).order_by("id")):
            quand = debut + timedelta(minutes=5 * rang) if rang < 2 else debut + timedelta(days=fini if fini is not None else max(depuis // 2, 1), minutes=rang)
            JournalDossier.objects.filter(pk=ligne.pk).update(cree_le=quand)
