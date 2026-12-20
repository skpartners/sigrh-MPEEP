"""Dotation, mouvements d'agents, appels et besoins en effectifs."""


from django.contrib.auth.models import User
from django.db import models

from .agents import Agent
from .circuits_demandes import Demande
from .comptes_structures import EntiteTutelle


class MouvementStrategique(models.Model):
    poste = models.CharField(max_length=180)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="mouvements")
    nature = models.CharField(max_length=80)
    statut = models.CharField(max_length=80)
    date_effet = models.DateField()

    class Meta:
        ordering = ["date_effet"]


class AlerteReleve(models.Model):
    poste = models.CharField(max_length=180)
    titulaire = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="alertes")
    depart = models.DateField()
    vivier = models.PositiveSmallIntegerField(help_text="Candidats internes éligibles")
    vivier_cible = models.PositiveSmallIntegerField(default=3)
    risque = models.CharField(max_length=20, choices=[("eleve", "Élevé"), ("modere", "Modéré"), ("faible", "Faible")])

    class Meta:
        ordering = ["depart"]


class ExerciceDotation(models.Model):
    annee = models.PositiveSmallIntegerField(unique=True)
    intitule = models.CharField(max_length=180)
    fondement = models.CharField(max_length=180)
    masse_salariale = models.BigIntegerField(default=0)
    ratio_masse = models.DecimalField(max_digits=4, decimal_places=1, default=0)
    seuil_ratio = models.DecimalField(max_digits=4, decimal_places=1, default=35)

    class Meta:
        ordering = ["-annee"]


class BranchePlafond(models.Model):
    code = models.SlugField(max_length=40, unique=True)
    libelle = models.CharField(max_length=180)
    entites = models.CharField(max_length=240)
    icone = models.CharField(max_length=40)
    effectif = models.PositiveIntegerField()
    plafond = models.PositiveIntegerField()
    note = models.CharField(max_length=200, blank=True)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre", "libelle"]


class DemandeDotation(models.Model):
    class Nature(models.TextChoices):
        AFFECTATION = "affectation", "Affectation (Nouveau fonctionnaire)"
        DISPOSITION = "disposition", "Mise à disposition"
        REDEPLOIEMENT = "redeploiement", "Redéploiement"
        REAFFECTATION = "reaffectation", "Réaffectation après concours professionnel"

    class Statut(models.TextChoices):
        ARBITRAGE = "arbitrage", "En arbitrage DGPE"
        VISA_CF = "visa_cf", "Contrôle des emplois"
        ACTE = "acte", "Avis favorable / acté"
        REJET = "rejet", "Rejet / plafond atteint"

    reference = models.CharField(max_length=32, unique=True)
    entite = models.ForeignKey(EntiteTutelle, on_delete=models.PROTECT, related_name="demandes_dotation")
    direction = models.CharField(max_length=180)
    poste = models.CharField(max_length=200)
    nature = models.CharField(max_length=20, choices=Nature.choices)
    impact = models.IntegerField(default=0)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.ARBITRAGE)
    visa = models.CharField(max_length=180, blank=True)
    detail = models.CharField(max_length=240, blank=True)
    recu_le = models.DateField()
    notifiee = models.BooleanField(default=False)

    class Meta:
        ordering = ["-recu_le", "-id"]


class MouvementAgent(models.Model):
    """Affectation d'un nouvel agent, déclinaison de la programmation des effectifs.

    La réaffectation après concours professionnel n'est plus saisie (opération courante, hors programmation) ; les anciennes
    lignes sont conservées pour l'historique, avec leur structure précédente, mais ne figurent ni dans la Dotation ni au Bilan.
    """

    class Type(models.TextChoices):
        AFFECTATION = "affectation", "Affectation"
        REAFFECTATION = "reaffectation", "Réaffectation après concours professionnel"

    reference = models.CharField(max_length=32, unique=True)
    type = models.CharField(max_length=14, choices=Type.choices)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="affectations_dotation")
    structure = models.ForeignKey(EntiteTutelle, on_delete=models.PROTECT, related_name="mouvements_recus")
    structure_precedente = models.ForeignKey(EntiteTutelle, null=True, blank=True, on_delete=models.SET_NULL, related_name="mouvements_quittes")
    precedente_nom = models.CharField(max_length=240, blank=True, help_text="Structure de l'agent avant le mouvement, conservée même si elle n'est plus au référentiel")
    emploi = models.ForeignKey("EmploiReferentiel", null=True, blank=True, on_delete=models.SET_NULL, related_name="mouvements")
    concours = models.CharField(max_length=200, blank=True, help_text="Concours professionnel réussi (réaffectation)")
    date_effet = models.DateField()
    reference_acte = models.CharField(max_length=120, blank=True)
    document = models.FileField(upload_to="mouvements/%Y/%m", blank=True)
    observation = models.CharField(max_length=240, blank=True)
    etape = models.OneToOneField("EtapeParcours", null=True, blank=True, on_delete=models.SET_NULL, related_name="mouvement")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_effet", "-id"]


class Mutation(models.Model):
    """Demande de mutation vers une autre structure, déposée par l'agent ou par sa hiérarchie, validée par le circuit."""

    class Statut(models.TextChoices):
        EN_COURS = "en_cours", "En cours de validation"
        ACCORDEE = "accordee", "Accordée"
        REFUSEE = "refusee", "Refusée"

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="mutations")
    demande = models.OneToOneField(Demande, on_delete=models.CASCADE, related_name="mutation")
    demandeur = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="mutations_demandees")
    demandeur_nom = models.CharField(max_length=160, blank=True)
    structure_demandee = models.ForeignKey("EntiteTutelle", on_delete=models.PROTECT, related_name="mutations_demandees")
    origine_nom = models.CharField(max_length=240, blank=True, help_text="Structure de l'agent au dépôt de la demande")
    motif = models.CharField(max_length=500)
    date_souhaitee = models.DateField(null=True, blank=True)
    statut = models.CharField(max_length=10, choices=Statut.choices, default=Statut.EN_COURS)
    decidee_le = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]


class MiseADisposition(models.Model):
    """Demande de l'agent d'être mis à disposition d'une autre structure.

    La hiérarchie en prend connaissance et accepte ou rejette avec motif. La DRH constate ensuite la mise à
    disposition et la suit : le constat ouvre la période dans les positions administratives de l'agent.
    """

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente de la hiérarchie"
        ACCEPTEE = "acceptee", "Acceptée, à constater par la DRH"
        REJETEE = "rejetee", "Rejetée par la hiérarchie"
        CONSTATEE = "constatee", "Constatée par la DRH"

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="mises_a_disposition")
    demande = models.OneToOneField(Demande, null=True, blank=True, on_delete=models.SET_NULL, related_name="mise_a_disposition")
    position = models.OneToOneField("PositionAdministrative", null=True, blank=True, on_delete=models.SET_NULL, related_name="mise_a_disposition")
    ministere_accueil = models.CharField(max_length=200, blank=True, help_text="Vide : le même ministère")
    structure_accueil = models.CharField(max_length=200)
    date_debut = models.DateField()
    date_fin = models.DateField(null=True, blank=True)
    motif = models.CharField(max_length=240, blank=True)
    avis_document = models.FileField(upload_to="mises_a_disposition/%Y/%m", help_text="Avis favorable de la structure d'accueil")
    statut = models.CharField(max_length=12, choices=Statut.choices, default=Statut.EN_ATTENTE)
    motif_decision = models.TextField(blank=True)
    decide_par = models.CharField(max_length=160, blank=True)
    decide_le = models.DateField(null=True, blank=True)
    constate_le = models.DateField(null=True, blank=True)
    reference_acte = models.CharField(max_length=120, blank=True)
    observation = models.CharField(max_length=240, blank=True)
    depose_le = models.DateField()

    class Meta:
        ordering = ["-depose_le", "-id"]


class Redeploiement(models.Model):
    """Agent envoyé dans une autre structure par sa hiérarchie, pour les besoins du service."""

    class Statut(models.TextChoices):
        DECLENCHE = "declenche", "Déclenché, en attente de la hiérarchie montante"
        CONNU = "connu", "Pris en connaissance, suivi par la DRH"
        EFFECTUE = "effectue", "Effectué"

    reference = models.CharField(max_length=32, unique=True)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="redeploiements")
    initiateur = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="redeploiements_declenches")
    initiateur_nom = models.CharField(max_length=160, blank=True)
    structure_origine = models.ForeignKey(EntiteTutelle, null=True, blank=True, on_delete=models.SET_NULL, related_name="redeploiements_quittes")
    origine_nom = models.CharField(max_length=240, blank=True)
    structure_destination = models.ForeignKey(EntiteTutelle, on_delete=models.PROTECT, related_name="redeploiements_recus")
    motif = models.TextField(help_text="Le besoin du service qui justifie le redéploiement")
    date_effet = models.DateField(null=True, blank=True)
    statut = models.CharField(max_length=10, choices=Statut.choices, default=Statut.DECLENCHE)
    connaissance_par = models.CharField(max_length=160, blank=True)
    connaissance_le = models.DateField(null=True, blank=True)
    observation_connaissance = models.CharField(max_length=240, blank=True)
    effectue_le = models.DateField(null=True, blank=True)
    reference_acte = models.CharField(max_length=120, blank=True)
    observation = models.CharField(max_length=240, blank=True)
    etape = models.OneToOneField("EtapeParcours", null=True, blank=True, on_delete=models.SET_NULL, related_name="redeploiement")
    depose_le = models.DateField()

    class Meta:
        ordering = ["-depose_le", "-id"]


class AlertePoste(models.Model):
    entite = models.ForeignKey(EntiteTutelle, on_delete=models.PROTECT, related_name="alertes_postes")
    intitule = models.CharField(max_length=200)
    detail = models.CharField(max_length=280)
    postes = models.PositiveSmallIntegerField()
    jours = models.PositiveSmallIntegerField(default=0)
    piste = models.CharField(max_length=200)
    traitee = models.BooleanField(default=False)

    class Meta:
        ordering = ["-jours", "id"]


class Passerelle(models.Model):
    class Statut(models.TextChoices):
        PROPOSEE = "proposee", "Proposée"
        ACTEE = "actee", "Actée"

    cedant = models.CharField(max_length=180)
    recepteur = models.CharField(max_length=180)
    profil = models.CharField(max_length=200)
    effectif = models.PositiveSmallIntegerField()
    economie = models.BigIntegerField(default=0)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.PROPOSEE)
    note = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["id"]


class JournalEffectif(models.Model):
    reference = models.CharField(max_length=40)
    titre = models.CharField(max_length=200)
    auteur = models.CharField(max_length=180)
    cree_le = models.DateTimeField()

    class Meta:
        ordering = ["-cree_le", "-id"]


class CampagneBesoin(models.Model):
    """Appel lancé aux responsables de structure pour qu'ils expriment leurs besoins en agents de l'État."""

    exercice = models.PositiveSmallIntegerField(unique=True)
    ouverte = models.BooleanField(default=True)
    cadrage = models.CharField(max_length=240, blank=True, help_text="Consigne adressée aux responsables")
    ouverte_le = models.DateField(null=True, blank=True)
    limite = models.DateField(null=True, blank=True, help_text="Date limite de réponse")

    class Meta:
        ordering = ["-exercice"]


class FicheBesoin(models.Model):
    """Besoin exprimé par le responsable d'une structure : fonctionnaires demandés pour un profil."""

    reference = models.CharField(max_length=32, unique=True)
    campagne = models.ForeignKey(CampagneBesoin, null=True, on_delete=models.CASCADE, related_name="fiches")
    entite = models.ForeignKey(EntiteTutelle, on_delete=models.PROTECT, related_name="fiches_besoin")
    auteur = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="fiches_besoin")
    emploi = models.ForeignKey("EmploiReferentiel", null=True, blank=True, on_delete=models.SET_NULL, related_name="fiches_besoin")
    profil = models.CharField(max_length=200, help_text="Libellé de l'emploi demandé")
    grade = models.CharField(max_length=40, blank=True)
    motif = models.CharField(max_length=240, blank=True)
    fonctionnaires = models.PositiveSmallIntegerField(default=0)
    volume = models.PositiveSmallIntegerField(help_text="Fonctionnaires demandés")
    depose_le = models.DateTimeField()

    class Meta:
        ordering = ["-depose_le", "-id"]


class ValidationBesoin(models.Model):
    """Décision prise, par emploi, à une étape de la programmation.

    La Conférence interne (arbitrage du ministère) valide d'abord les besoins exprimés ; après la Conférence de la
    Fonction publique, le Catalogue des Mesures Nouvelles retient ceux qui sont financés. Le bilan de satisfaction
    compare le volume retenu au catalogue avec la dotation effectivement actée.
    """

    class Etape(models.TextChoices):
        CONFERENCE = "conference", "Conférence interne"
        CATALOGUE = "catalogue", "Catalogue des mesures nouvelles"

    campagne = models.ForeignKey(CampagneBesoin, on_delete=models.CASCADE, related_name="validations")
    emploi = models.ForeignKey("EmploiReferentiel", on_delete=models.CASCADE, related_name="validations_besoin")
    etape = models.CharField(max_length=12, choices=Etape.choices)
    class Decision(models.TextChoices):
        MAINTENU = "maintenu", "Maintenu"
        MODIFIE = "modifie", "Modifié"

    decision = models.CharField(max_length=8, choices=Decision.choices, default=Decision.MAINTENU)
    fonctionnaires = models.PositiveSmallIntegerField(default=0, help_text="Fonctionnaires validés à cette étape")
    volume = models.PositiveSmallIntegerField(help_text="Fonctionnaires validés à cette étape")
    reference = models.CharField(max_length=80, blank=True, help_text="Procès-verbal ou référence du catalogue")
    observations = models.CharField(max_length=240, blank=True)
    valide_le = models.DateField()

    class Meta:
        ordering = ["-valide_le", "-id"]
        constraints = [models.UniqueConstraint(fields=["campagne", "emploi", "etape"], name="validation_unique_par_emploi_et_etape")]
