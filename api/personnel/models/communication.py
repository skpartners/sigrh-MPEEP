"""Communications, publications, projets RH et sondages."""


from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone




class Communication(models.Model):
    """Information que la DRH choisit de montrer sur la page d'accueil."""

    class Rubrique(models.TextChoices):
        INFORMATION = "information", "Information"
        AVIS = "avis", "Avis"
        CAMPAGNE = "campagne", "Campagne"
        NOTE = "note", "Note de service"

    titre = models.CharField(max_length=200)
    texte = models.TextField()
    rubrique = models.CharField(max_length=20, choices=Rubrique.choices, default=Rubrique.INFORMATION)
    publie = models.BooleanField(default=False)
    publie_le = models.DateField(null=True, blank=True)
    auteur = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="communications",
    )
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-publie_le", "-modifie_le", "-id"]
        verbose_name = "communication"

    def __str__(self) -> str:
        return self.titre


class Publication(models.Model):
    """Note, circulaire ou communiqué diffusé par la DRH."""

    class Nature(models.TextChoices):
        CIRCULAIRE = "circulaire", "Circulaire ministérielle"
        NOTE = "note", "Note de service"
        COMMUNIQUE = "communique", "Communiqué général"
        DECISION = "decision", "Décision"
        FLASH = "flash", "Alerte flash"
        EVENEMENT = "evenement", "Événement"

    class Urgence(models.TextChoices):
        NORMAL = "normal", "Standard"
        IMPORTANT = "important", "Important"
        URGENT = "urgent", "Urgent"

    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        VISA = "visa", "En attente de visa"
        DIFFUSE = "diffuse", "Diffusé"
        CLOTURE = "cloture", "Archivé"

    class Perimetre(models.TextChoices):
        TOUS = "tous", "Ensemble des agents du portefeuille"
        CADRES = "cadres", "Cadres dirigeants et hors catégorie"
        DRH = "drh", "Gestionnaires RH des entreprises publiques"
        # Choisie en cascade : programme, puis direction, sous-direction, service (communication.destinataires_de).
        STRUCTURE = "structure", "Une structure du ministère"
        # Personnalisé : des responsables choisis un à un reçoivent le document et le font suivre dans leur structure.
        RESPONSABLES = "responsables", "Responsables choisis, qui relaient"

    reference = models.CharField(max_length=48, unique=True)
    nature = models.CharField(max_length=20, choices=Nature.choices)
    urgence = models.CharField(max_length=20, choices=Urgence.choices, default=Urgence.NORMAL)
    intitule = models.CharField(max_length=240)
    corps = models.TextField()
    perimetre = models.CharField(max_length=20, choices=Perimetre.choices, default=Perimetre.TOUS)
    perimetre_detail = models.CharField(max_length=200, blank=True)
    # Périmètre « structure » : le programme choisi, et la structure la plus précise choisie dessous (vide : tout le programme).
    cible_pole = models.ForeignKey("PoleMinisteriel", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    cible_structure = models.ForeignKey("EntiteTutelle", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    responsables_seulement = models.BooleanField(default=False, help_text="Seuls les responsables de la structure visée la reçoivent.")
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.BROUILLON)
    publique = models.BooleanField(default=False, help_text="Visible sur la page d'accueil, sans connexion.")
    accuse = models.BooleanField(default=True)
    echeance = models.DateField(null=True, blank=True)
    signataire = models.CharField(max_length=180, blank=True)
    visa = models.CharField(max_length=120, blank=True)
    etape_visa = models.CharField(max_length=120, blank=True)
    taux_lecture = models.PositiveSmallIntegerField(default=0)
    piece = models.FileField(upload_to="communications/%Y/%m", blank=True)
    auteur = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="publications")
    creee_le = models.DateTimeField(auto_now_add=True)
    publiee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-publiee_le", "-creee_le", "-id"]
        verbose_name = "publication"

    def __str__(self) -> str:
        return self.reference


class LecturePublication(models.Model):
    """Suivi de lecture d'une publication par un utilisateur : « Vu » dès qu'il l'ouvre, « Lu » quand il le confirme lui-même."""

    publication = models.ForeignKey(Publication, on_delete=models.CASCADE, related_name="lectures")
    lecteur = models.ForeignKey(User, on_delete=models.CASCADE, related_name="lectures_publications")
    # Vu : l'ouverture suffit, sans rien demander à l'agent.
    vue_le = models.DateTimeField(auto_now_add=True)
    # Lu : l'agent déclare avoir lu le document (accusé de lecture). Toujours postérieur ou égal à la vue.
    lu_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["publication", "lecteur"], name="lecture_publication_unique"),
        ]
        verbose_name = "lecture de publication"

    def __str__(self) -> str:
        return f"{self.lecteur_id} · {self.publication_id}"


class RelaiPublication(models.Model):
    """Maillon d'une communication « personnalisée » : l'émetteur confie le document à un responsable choisi, qui le fait
    suivre à son tour. Soit à un autre responsable de sa structure (`destinataire`), soit à tout le personnel de sa structure
    (`destinataire` vide, `structure` renseignée). Tant qu'aucun relais n'a eu lieu, les agents des structures visées ne reçoivent
    rien : la hiérarchie n'est jamais sautée."""

    publication = models.ForeignKey(Publication, on_delete=models.CASCADE, related_name="relais")
    expediteur = models.ForeignKey(User, on_delete=models.CASCADE, related_name="relais_envoyes")
    destinataire = models.ForeignKey(User, null=True, blank=True, on_delete=models.CASCADE, related_name="relais_recus")
    structure = models.ForeignKey("EntiteTutelle", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    message = models.TextField(blank=True)
    cree_le = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["cree_le", "id"]
        constraints = [
            # Un responsable reçoit un document une fois ; le personnel d'une structure n'est prévenu qu'une fois.
            models.UniqueConstraint(fields=["publication", "destinataire"], condition=models.Q(destinataire__isnull=False), name="relais_destinataire_unique"),
            models.UniqueConstraint(fields=["publication", "structure"], condition=models.Q(destinataire__isnull=True, structure__isnull=False), name="relais_structure_unique"),
        ]
        verbose_name = "relais de publication"

    def __str__(self) -> str:
        return f"{self.publication_id} · {self.expediteur_id} → {self.destinataire_id or self.structure_id}"


class ProjetRH(models.Model):
    """Projet ou étude de ressources humaines mené par la DRH, avec ses organes (comités, groupes de travail, secrétariat)."""

    class Nature(models.TextChoices):
        PROJET = "projet", "Projet"
        ETUDE = "etude", "Étude"

    class Statut(models.TextChoices):
        EN_COURS = "en_cours", "En cours"
        SUSPENDU = "suspendu", "Suspendu"
        TERMINE = "termine", "Terminé"

    intitule = models.CharField(max_length=200)
    nature = models.CharField(max_length=10, choices=Nature.choices, default=Nature.PROJET)
    description = models.TextField(blank=True)
    statut = models.CharField(max_length=10, choices=Statut.choices, default=Statut.EN_COURS)
    debut = models.DateField(null=True, blank=True)
    echeance = models.DateField(null=True, blank=True)
    cree_par = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="projets_crees")
    cree_le = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-cree_le", "-id"]
        verbose_name = "projet ou étude RH"

    def __str__(self) -> str:
        return self.intitule


class OrganeProjet(models.Model):
    """Groupe de personnes d'un projet : comité technique, groupe de travail, secrétariat technique."""

    projet = models.ForeignKey(ProjetRH, on_delete=models.CASCADE, related_name="organes")
    nom = models.CharField(max_length=120)
    description = models.CharField(max_length=240, blank=True)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre", "id"]
        constraints = [models.UniqueConstraint(fields=["projet", "nom"], name="organe_projet_nom_unique")]
        verbose_name = "organe de projet"

    def __str__(self) -> str:
        return self.nom


class MembreProjet(models.Model):
    """Un agent d'un organe, repéré par son matricule : il peut ne pas avoir de compte (il n'est alors pas prévenu en ligne)."""

    organe = models.ForeignKey(OrganeProjet, on_delete=models.CASCADE, related_name="membres")
    matricule = models.CharField(max_length=40)
    fonction = models.CharField(max_length=120, blank=True, help_text="Rôle dans l'organe : président, rapporteur…")
    ajoute_le = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["organe", "matricule"], name="membre_projet_unique")]
        verbose_name = "membre de projet"

    def __str__(self) -> str:
        return f"{self.matricule} · {self.organe_id}"


class CommunicationProjet(models.Model):
    """Message adressé aux membres d'un projet, à tous ou à certains de ses organes, avec une pièce jointe possible."""

    projet = models.ForeignKey(ProjetRH, on_delete=models.CASCADE, related_name="communications")
    # Vide : tous les membres du projet.
    organes = models.ManyToManyField(OrganeProjet, blank=True, related_name="communications")
    auteur = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="communications_projets")
    objet = models.CharField(max_length=200)
    message = models.TextField()
    piece = models.FileField(upload_to="projets/%Y/%m", blank=True)
    cree_le = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-cree_le", "-id"]
        verbose_name = "communication de projet"

    def __str__(self) -> str:
        return self.objet


class ReponseSondage(models.Model):
    """Voix d'un agent sur un sondage ouvert à l'ensemble des comptes."""

    sondage = models.ForeignKey("ConsultationFlash", on_delete=models.CASCADE, related_name="reponses")
    lecteur = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reponses_sondages")
    choix = models.CharField(max_length=160)
    repondu_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["sondage", "lecteur"], name="reponse_sondage_unique"),
        ]
        verbose_name = "réponse à un sondage"

    def __str__(self) -> str:
        return self.choix


class ConsultationFlash(models.Model):
    """Sondage proposé à l'ensemble des agents."""

    question = models.CharField(max_length=240)
    cloture = models.DateField()
    participants = models.PositiveIntegerField(default=0)
    options = models.JSONField(default=list)

    class Meta:
        verbose_name = "consultation flash"

    def __str__(self) -> str:
        return self.question
