"""Formation continue : catalogue, sessions, inscriptions et besoins."""


from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

from .agents import Agent
from .circuits_demandes import Demande


class TypeFormation(models.Model):
    """Cycles de formation retenus, avec les fonctionnaires concernés."""

    code = models.SlugField(max_length=40, unique=True)
    libelle = models.CharField(max_length=160)
    ordre = models.PositiveSmallIntegerField(default=0)
    piece_requise = models.BooleanField(default=False)
    piece_libelle = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["ordre", "libelle"]

    def __str__(self) -> str:
        return self.libelle


class PublicFormation(models.Model):
    type_formation = models.ForeignKey(TypeFormation, on_delete=models.CASCADE, related_name="publics")
    libelle = models.CharField(max_length=160)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre", "libelle"]

    def __str__(self) -> str:
        return self.libelle


class Prestataire(models.Model):
    """Organisme qui dispense les modules (école publique, institut, cabinet agréé, formateurs internes)."""

    class Categorie(models.TextChoices):
        ECOLE = "ecole", "École publique de formation"
        INSTITUT = "institut", "Institut ou université"
        CABINET = "cabinet", "Cabinet privé agréé"
        INTERNE = "interne", "Formateurs internes"

    nom = models.CharField(max_length=160, unique=True)
    categorie = models.CharField(max_length=20, choices=Categorie.choices)
    specialites = models.CharField(max_length=240, blank=True)
    ville = models.CharField(max_length=80, blank=True)
    contact_nom = models.CharField(max_length=120, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_telephone = models.CharField(max_length=40, blank=True)
    convention_debut = models.DateField(null=True, blank=True)
    convention_fin = models.DateField(null=True, blank=True)
    actif = models.BooleanField(default=True)

    class Meta:
        ordering = ["nom"]

    def __str__(self) -> str:
        return self.nom


class SessionFormation(models.Model):
    """Module ouvert par la direction de la formation continue pour un type de formation.

    La planification (dates, lieu, places, coût) est saisie par la sous-direction ; l'état
    (planifiée, inscriptions ouvertes, en cours, terminée, annulée) en découle.
    """

    code = models.SlugField(max_length=40, unique=True)
    type_formation = models.ForeignKey(TypeFormation, on_delete=models.PROTECT, related_name="sessions")
    libelle = models.CharField(max_length=160, default="")
    cadre_budgetaire = models.CharField(max_length=160, default="")
    CADRES = [
        ("hors_ci_courte", "Formation de courte durée"),
        ("hors_ci_longue", "Formation de longue durée"),
        ("ci_ministere", "Formations dispensées par le ministère"),
        ("ci_concours", "Formations après concours professionnel"),
        ("ci_partenaires", "Formations dispensées par des partenaires techniques"),
    ]
    ZONES = {"hors_ci": "Formation hors Côte d'Ivoire", "ci": "Formation en Côte d'Ivoire"}

    @staticmethod
    def zone_du_cadre(cadre: str) -> str:
        return "hors_ci" if cadre.startswith("hors_ci") else "ci" if cadre else ""

    @property
    def zone_libelle(self) -> str:
        return self.ZONES.get(self.zone_du_cadre(self.cadre), "")
    cadre = models.CharField(max_length=20, choices=CADRES, blank=True, default="")
    objectif = models.CharField(max_length=240, default="")
    ouverte = models.BooleanField(default=False)
    ouverte_le = models.DateField(null=True, blank=True)
    inscriptions_fin = models.DateField(null=True, blank=True, help_text="Dernier jour des inscriptions")
    prestataire = models.ForeignKey(Prestataire, on_delete=models.SET_NULL, null=True, blank=True, related_name="sessions")
    lieu = models.CharField(max_length=160, blank=True)
    formateur = models.CharField(max_length=160, blank=True)
    date_debut = models.DateField(null=True, blank=True)
    date_fin = models.DateField(null=True, blank=True)
    heures = models.PositiveSmallIntegerField(default=0)
    places = models.PositiveSmallIntegerField(default=20)
    cout_participant = models.PositiveIntegerField(default=0, help_text="Coût par participant, en FCFA")
    annulee = models.BooleanField(default=False)
    motif_annulation = models.CharField(max_length=240, blank=True)
    cloturee_le = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["type_formation__ordre", "libelle"]

    def __str__(self) -> str:
        return self.libelle


class InscriptionFormation(models.Model):
    """Candidature d'un agent à un module, avec la pièce exigée par le type le cas échéant."""

    demande = models.OneToOneField(Demande, on_delete=models.CASCADE, related_name="inscription_formation")
    session = models.ForeignKey(SessionFormation, on_delete=models.PROTECT, related_name="inscriptions")
    fichier = models.FileField(upload_to="inscriptions/%Y/%m", blank=True)
    # Émargement et évaluation à chaud, saisis par la sous-direction pendant la session.
    present = models.BooleanField(null=True, blank=True)
    note_satisfaction = models.PositiveSmallIntegerField(null=True, blank=True, help_text="De 1 à 5")
    # Suivi de l'agent : issue particulière (abandon, report) et observation de la sous-direction.
    ISSUES = [("abandon", "Abandon"), ("reporte", "Reportée")]
    issue = models.CharField(max_length=10, choices=ISSUES, blank=True, default="")
    observation = models.CharField(max_length=240, blank=True, default="")


class FormationExterne(models.Model):
    """Formation suivie par un agent hors du plan du ministère : le ministère n'en est pas l'organisateur, il en suit l'agent."""

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="formations_externes")
    intitule = models.CharField(max_length=200)
    cadre = models.CharField(max_length=20, choices=SessionFormation.CADRES)
    dispensateur = models.CharField(max_length=200, blank=True, help_text="Établissement, partenaire ou organisme qui forme")
    lieu = models.CharField(max_length=160, blank=True, help_text="Ville et pays")
    date_debut = models.DateField()
    date_fin = models.DateField(null=True, blank=True)
    observation = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["-date_debut", "agent__nom"]


class PlanFormation(models.Model):
    """Plan annuel de formation : dotation budgétaire et objectif d'agents à former."""

    annee = models.PositiveSmallIntegerField(unique=True)
    dotation = models.PositiveBigIntegerField(default=0, help_text="En FCFA")
    objectif_agents = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-annee"]


class CollecteBesoinFormation(models.Model):
    """Campagne : le ministère demande à chaque agent d'exprimer ses besoins, ou de dire RAS."""

    annee = models.PositiveSmallIntegerField()
    date_limite = models.DateField()
    communique = models.CharField(max_length=280, blank=True)
    lancee_le = models.DateTimeField()
    lancee_par = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="collectes_formation")
    cloturee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-lancee_le"]

    @property
    def ouverte(self) -> bool:
        """Ouverte jusqu'à sa date limite (incluse), sauf clôture anticipée."""
        return self.cloturee_le is None and self.date_limite >= timezone.localdate()


class CollecteReponseFormation(models.Model):
    """Réponse d'un agent à une collecte : besoins saisis, ou RAS."""

    collecte = models.ForeignKey(CollecteBesoinFormation, on_delete=models.CASCADE, related_name="reponses")
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="reponses_collecte_formation")
    ras = models.BooleanField(default=False)
    repondu_le = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["collecte", "agent"], name="collecte_reponse_agent_unique"),
        ]


class BesoinFormation(models.Model):
    """Besoin exprimé par un agent (collecte) ou formulé par la sous-direction, à couvrir par un module."""

    class Priorite(models.TextChoices):
        HAUTE = "haute", "Haute"
        MOYENNE = "moyenne", "Moyenne"
        BASSE = "basse", "Basse"

    class Statut(models.TextChoices):
        EXPRIME = "exprime", "Exprimé"
        RETENU = "retenu", "Formulé au plan"
        COUVERT = "couvert", "Couvert par un module"

    annee = models.PositiveSmallIntegerField()
    structure = models.ForeignKey("EntiteTutelle", on_delete=models.PROTECT, related_name="besoins_formation")
    agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.SET_NULL, related_name="besoins_formation")
    collecte = models.ForeignKey(CollecteBesoinFormation, null=True, blank=True, on_delete=models.SET_NULL, related_name="besoins")
    type_formation = models.ForeignKey(TypeFormation, on_delete=models.PROTECT, related_name="besoins")
    intitule = models.CharField(max_length=200)
    effectif = models.PositiveSmallIntegerField(default=1)
    priorite = models.CharField(max_length=10, choices=Priorite.choices, default=Priorite.MOYENNE)
    statut = models.CharField(max_length=10, choices=Statut.choices, default=Statut.EXPRIME)
    session = models.ForeignKey(SessionFormation, on_delete=models.SET_NULL, null=True, blank=True, related_name="besoins")
    exprime_le = models.DateField()

    class Meta:
        ordering = ["-annee", "statut", "-exprime_le"]
