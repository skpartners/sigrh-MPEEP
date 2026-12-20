"""Discipline, fin de carrière et distinctions."""


from django.db import models

from .agents import Agent


class TypeFinCarriere(models.Model):
    """Motifs de sortie des cadres retenus pour la fin de carrière."""

    code = models.SlugField(max_length=40, unique=True)
    libelle = models.CharField(max_length=80)
    ordre = models.PositiveSmallIntegerField(default=0)
    automatique = models.BooleanField(default=False, help_text="L'admission à la retraite s'ouvre seule, à la limite d'âge.")

    class Meta:
        ordering = ["ordre", "libelle"]

    def __str__(self) -> str:
        return self.libelle


class ProcedureDisciplinaire(models.Model):
    """Procédure ouverte devant la commission paritaire (écran Carrières · Procédures disciplinaires)."""

    class Avis(models.TextChoices):
        INSTRUCTION = "instruction", "Instruction ouverte"
        RECEVABLE = "recevable", "Recevabilité validée"
        ATTENTE_REPONSE = "attente_reponse", "En attente de réponse"
        VISA_RAPPORTEUR = "visa_rapporteur", "Visa du rapporteur"
        DELIBERE = "delibere", "En délibéré paritaire"
        SANCTION = "sanction", "Sanction prononcée"
        CLASSEE = "classee", "Classée sans suite"

    reference = models.CharField(max_length=40, unique=True)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="procedures")
    saisine = models.DateField()
    grief = models.CharField(max_length=160)
    description = models.TextField()
    degre = models.PositiveSmallIntegerField(default=1, help_text="Degré de sanction encouru (1 ou 2) ; 0 : non-lieu")
    rapporteur = models.CharField(max_length=120, blank=True)
    stade = models.CharField(max_length=120)
    stade_detail = models.CharField(max_length=160, blank=True)
    avis = models.CharField(max_length=20, choices=Avis.choices, default=Avis.INSTRUCTION)

    class Phase(models.TextChoices):
        INSTRUCTION = "instruction", "Instruction"
        AUDIENCE = "audience", "Audience"
        DECISION = "decision", "Décision"

    phase = models.CharField(max_length=20, choices=Phase.choices, default=Phase.INSTRUCTION)
    sanction_nature = models.CharField(max_length=160, blank=True, help_text="Nature de la sanction prononcée (décision et exécution)")
    decision = models.CharField(max_length=240, blank=True)
    date_decision = models.DateField(null=True, blank=True)
    executee_le = models.DateField(null=True, blank=True)
    # Durée de la sanction, en jours, quand elle en a une (exclusion temporaire…) ; réintégration quand elle prend fin.
    duree_jours = models.PositiveSmallIntegerField(null=True, blank=True)
    duree_unite = models.CharField(
        max_length=10, default="jours",
        choices=[("jours", "Jours"), ("mois", "Mois"), ("annees", "Années")],
        help_text="Unité de la durée saisie : jours, mois ou années",
    )
    reintegre_le = models.DateField(null=True, blank=True)
    arrete = models.FileField(upload_to="discipline/arretes/%Y/%m", blank=True, help_text="Arrêté ou décision qui prononce la sanction")

    class Meta:
        ordering = ["saisine", "reference"]


class SanctionDisciplinaire(models.Model):
    """Sanction prononcée ; celles du 1er degré s'effacent après trois ans sans récidive."""

    class Nature(models.TextChoices):
        AVERTISSEMENT = "avertissement", "Avertissement"
        BLAME = "blame", "Blâme"
        DEPLACEMENT = "deplacement", "Déplacement d'office"
        RETROGRADATION = "retrogradation", "Rétrogradation"
        EXCLUSION = "exclusion", "Exclusion temporaire"
        REVOCATION = "revocation", "Révocation"

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="sanctions")
    procedure = models.ForeignKey(
        "ProcedureDisciplinaire", null=True, blank=True, on_delete=models.CASCADE, related_name="sanctions",
    )
    nature = models.CharField(max_length=160, choices=Nature.choices)
    degre = models.PositiveSmallIntegerField(default=1)
    prononcee_le = models.DateField()

    class Meta:
        ordering = ["-prononcee_le"]


def libelle_sanction(code: str) -> str:
    """Libellé d'une sanction connue, ou le texte saisi lorsqu'elle ne figurait pas au catalogue."""
    if not code:
        return ""
    return dict(SanctionDisciplinaire.Nature.choices).get(code, code)


class SessionParitaire(models.Model):
    """Séance de la commission mixte paritaire."""

    class Etat(models.TextChoices):
        CONVOQUEE = "convoquee", "Convocation notifiée"
        A_CONFIRMER = "a_confirmer", "En cours de confirmation"
        TENUE = "tenue", "Séance tenue"

    code = models.CharField(max_length=40, unique=True)
    intitule = models.CharField(max_length=120)
    date = models.DateTimeField()
    etat = models.CharField(max_length=20, choices=Etat.choices, default=Etat.A_CONFIRMER)
    ordre_du_jour = models.CharField(max_length=240)
    description = models.TextField(blank=True)
    composition = models.JSONField(default=list)
    lieu = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["date"]


class DossierRetraite(models.Model):
    """Dossier de départ à la retraite instruit par la sous-direction des carrières."""

    class Statut(models.TextChoices):
        NOTIFIE = "notifie", "Agent notifié"
        RECEPTION = "reception", "Réception des dossiers"
        FONCTION_PUBLIQUE = "fonction_publique", "Transmission à la Fonction publique"
        TRANSMIS = "transmis", "Transmission à la CGRAE"

    agent = models.OneToOneField(Agent, on_delete=models.CASCADE, related_name="dossier_retraite")
    motif = models.ForeignKey(TypeFinCarriere, null=True, blank=True, on_delete=models.PROTECT, related_name="dossiers")
    age_limite = models.PositiveSmallIntegerField(default=60)
    entree_service = models.DateField(null=True, blank=True)
    date_cessation = models.DateField(null=True, blank=True, help_text="Date d'effet des cessations saisies (démission, décès…).")
    decret = models.CharField(max_length=80, blank=True, help_text="Référence du décret présidentiel qui reporte la retraite.")
    date_decret = models.DateField(null=True, blank=True)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.NOTIFIE)
    statut_detail = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["agent__date_naissance"]


class PilotageFinCarriere(models.Model):
    """Textes et indicateurs de l'écran Fin de carrière. Une seule ligne, modifiable."""

    fil = models.JSONField(default=list)
    titre = models.CharField(max_length=240, blank=True)
    chapeau = models.TextField(blank=True)
    reference = models.CharField(max_length=80, blank=True)
    etat_passerelle = models.CharField(max_length=180, blank=True)
    taux_cgrae = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    detail_cgrae = models.CharField(max_length=180, blank=True)
    renouvellement = models.CharField(max_length=180, blank=True)
    programme_titre = models.CharField(max_length=200, blank=True)
    programme_texte = models.TextField(blank=True)

    class Meta:
        verbose_name = "pilotage de fin de carrière"


class ActionAccompagnement(models.Model):
    """Action du programme de préparation à la retraite."""

    titre = models.CharField(max_length=160)
    detail = models.CharField(max_length=200, blank=True)
    quand = models.CharField(max_length=120, blank=True)
    valeur = models.CharField(max_length=80, blank=True)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre", "id"]
        verbose_name = "action d'accompagnement"


class DistinctionCarriere(models.Model):
    """Décoration instruite avant la radiation des cadres."""

    FAMILLES = [
        ("prix_excellence", "Prix d'excellence"),
        ("ordre_merite", "Distinction dans l'ordre du mérite de la fonction publique"),
        ("autre", "Autre distinction"),
    ]
    # Le grade dans l'ordre du mérite (Chevalier, Officier, Commandeur) : la colonne garde son ancien nom « rang ».
    rang = models.CharField(max_length=12)
    # Le bénéficiaire. Vide pour les anciennes lignes saisies sans agent.
    agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.CASCADE, related_name="distinctions")
    # Année de la distinction.
    annee = models.PositiveSmallIntegerField(null=True, blank=True)
    titre = models.CharField(max_length=200)
    detail = models.CharField(max_length=240, blank=True)
    etat = models.CharField(max_length=80, blank=True)
    famille = models.CharField(max_length=20, choices=FAMILLES, default="autre")
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre", "id"]
        verbose_name = "distinction"
