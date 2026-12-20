"""Dossiers en cours, imputations et journal."""


from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone




class DossierEnCours(models.Model):
    """Courrier ou dossier reçu par le cabinet de la DRH, imputé à des agents puis suivi jusqu'à son traitement : la boussole du travail."""

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente de traitement"
        EN_COURS = "en_cours", "En cours de traitement"
        # Traité, mais une suite est attendue : le dossier n'est pas bouclé.
        TRAITE_PROVISOIRE = "traite_provisoire", "Traité, suite attendue"
        TRAITE = "traite", "Traité définitivement"

    class Nature(models.TextChoices):
        # Un courrier reçu (expéditeur, référence, pièce) ou une tâche confiée sans courrier : même suivi, point de départ différent.
        COURRIER = "courrier", "Courrier"
        TACHE = "tache", "Tâche"

    reference = models.CharField(max_length=32, unique=True)
    nature = models.CharField(max_length=10, choices=Nature.choices, default=Nature.COURRIER)
    objet = models.CharField(max_length=240)
    provenance = models.CharField(max_length=200, blank=True, help_text="Qui a adressé le courrier.")
    # Références portées par le courrier lui-même, reprises sur le bordereau d'imputation.
    reference_courrier = models.CharField(max_length=80, blank=True)
    date_courrier = models.DateField(null=True, blank=True)
    recu_le = models.DateField(default=timezone.localdate)
    traitement = models.TextField(blank=True, help_text="Le traitement à faire.")
    delai = models.DateField(null=True, blank=True)
    responsable_suivi = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="dossiers_suivis")
    responsable_execution = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="dossiers_executes")
    enregistre_par = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="dossiers_enregistres")
    piece = models.FileField(upload_to="dossiers/%Y/%m", blank=True)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)
    # Un dossier rouvert après traitement définitif est un nouveau départ : le cycle augmente et le décompte repart de zéro.
    cycle = models.PositiveSmallIntegerField(default=1)
    ouvert_le = models.DateTimeField(default=timezone.now)
    traite_le = models.DateTimeField(null=True, blank=True)
    prochaine_relance = models.DateField(null=True, blank=True)
    # Date de relance pour laquelle le rappel automatique est déjà parti : il ne se répète pas, et repart si la date change.
    rappel_pour = models.DateField(null=True, blank=True)
    # Le dossier se clôt de lui-même quand chacun a rendu sa part (sauf s'il attend une suite).
    cloture_auto = models.BooleanField(default=True)
    # Dossier confidentiel : la mention figure sur le bordereau d'imputation.
    confidentiel = models.BooleanField(default=False)
    cree_le = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-cree_le", "-id"]
        verbose_name = "dossier en cours"

    def __str__(self) -> str:
        return self.reference


class ImputationDossier(models.Model):
    """Dossier confié à un agent, avec les instructions de celui qui l'impute. L'agent peut l'imputer à son tour : la chaîne est tracée."""

    dossier = models.ForeignKey(DossierEnCours, on_delete=models.CASCADE, related_name="imputations")
    de_user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="imputations_faites")
    a_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="imputations_recues")
    # La secrétaire qui a saisi l'imputation pour le compte de celui qui l'a décidée.
    saisie_par = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    # Le service visé, quand l'imputation est faite à un service et reçue par son responsable.
    a_structure = models.ForeignKey("EntiteTutelle", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    instruction = models.TextField(blank=True)
    # Les cases cochées du bordereau (urgence, étude, réponse…) : clés de `dossiers_perimetre.INSTRUCTIONS`.
    instructions_cochees = models.JSONField(default=list, blank=True)
    delai = models.DateField(null=True, blank=True)
    imputee_le = models.DateTimeField(default=timezone.now)
    vue_le = models.DateTimeField(null=True, blank=True)
    terminee_le = models.DateTimeField(null=True, blank=True)
    compte_rendu = models.TextField(blank=True)

    class Meta:
        ordering = ["imputee_le", "id"]
        verbose_name = "imputation de dossier"

    def __str__(self) -> str:
        return f"{self.dossier_id} → {self.a_user_id}"


class JournalDossier(models.Model):
    """Trace du dossier : enregistrement, modifications, imputations, avancement, changements de statut, relances et rappels."""

    class Nature(models.TextChoices):
        ENREGISTREMENT = "enregistrement", "Enregistrement"
        MODIFICATION = "modification", "Modification"
        IMPUTATION = "imputation", "Imputation"
        AVANCEMENT = "avancement", "Avancement"
        STATUT = "statut", "Statut"
        RELANCE = "relance", "Relance"
        RAPPEL = "rappel", "Rappel automatique"

    dossier = models.ForeignKey(DossierEnCours, on_delete=models.CASCADE, related_name="journal")
    auteur = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    nature = models.CharField(max_length=20, choices=Nature.choices)
    texte = models.TextField(blank=True)
    cree_le = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["cree_le", "id"]
        verbose_name = "ligne du journal d'un dossier"
