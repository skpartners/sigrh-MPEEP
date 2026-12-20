"""Action sociale."""


from django.db import models

from .agents import Agent


class PrestationSociale(models.Model):
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="prestations")
    reference = models.CharField(max_length=40)
    nature = models.CharField(max_length=120)
    objet = models.CharField(max_length=240)
    montant = models.PositiveIntegerField(help_text="Montant en FCFA")
    date_demande = models.DateField()
    statut = models.CharField(max_length=40)
    echeancier = models.CharField(max_length=160, blank=True)

    # Requêtes instruites par la sous-direction de l'action sociale (écran Action sociale).
    class Etat(models.TextChoices):
        COMMISSION = "commission", "Avis de la commission attendu"
        CONFORME = "conforme", "Conforme pour validation"
        RESERVE = "reserve", "Pièces manquantes"
        MANDATEE = "mandatee", "Mandatée"

    etat = models.CharField(max_length=20, choices=Etat.choices, blank=True)
    ayant_droit = models.CharField(max_length=160, blank=True)
    pieces = models.CharField(max_length=200, blank=True)
    avis_commission = models.CharField(max_length=160, blank=True)
    urgent = models.BooleanField(default=False)

    class Meta:
        ordering = ["-date_demande"]


class SituationSociale(models.Model):
    """Couverture maladie de l'agent, servie à l'onglet action sociale."""

    agent = models.OneToOneField(Agent, on_delete=models.CASCADE, related_name="situation_sociale")
    numero_cmu = models.CharField(max_length=40, blank=True)


class EnveloppeSociale(models.Model):
    """Dotation d'action sociale du ministère pour un exercice."""

    exercice = models.PositiveSmallIntegerField()
    ligne = models.CharField(max_length=80)
    allouee = models.PositiveIntegerField()
    engagee = models.PositiveIntegerField()
    session_numero = models.PositiveSmallIntegerField(default=1)
    session_date = models.DateField()
    contact = models.CharField(max_length=120, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["exercice"], name="enveloppe_sociale_unique")]

    @property
    def reliquat(self) -> int:
        return self.allouee - self.engagee


class DispositifSocial(models.Model):
    """Plafond ou taux d'un secours ou d'un prêt, commun à tous les dossiers."""

    code = models.SlugField(max_length=40, unique=True)
    ancre = models.CharField(max_length=80)
    valeur = models.CharField(max_length=80)

    class Meta:
        ordering = ["code"]
