"""Comptes, structures du ministère, référentiels, paramètres et supports techniques."""

import uuid

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

from ..normalisation import nom_structure
from .agents import Agent


class Profil(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profil")
    fonction = models.CharField(max_length=160)
    role = models.CharField(max_length=80, default="Agent")
    structure = models.ForeignKey(
        "EntiteTutelle", null=True, blank=True, on_delete=models.PROTECT, related_name="comptes",
    )
    superieur = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.PROTECT, related_name="subordonnes",
    )
    # Poste dont ce compte assure pleinement les fonctions : en l'absence du titulaire, ou si le poste n'est pas désigné.
    interim = models.ForeignKey(
        "EntiteTutelle", null=True, blank=True, on_delete=models.PROTECT, related_name="interimaires",
    )
    # Le compte qui ouvre la connexion : tous les droits, hors hiérarchie et hors structure.
    administrateur = models.BooleanField(default=False)

    # Étendue des données du personnel : tout le ministère, ou les seuls agents rattachés à la structure du compte (et à ses subordonnés).
    class AccesPersonnel(models.TextChoices):
        TOUS = "tous", "Tout le personnel"
        STRUCTURE = "structure", "Sa structure uniquement"

    acces_personnel = models.CharField(max_length=10, choices=AccesPersonnel.choices, default=AccesPersonnel.STRUCTURE)
    # Null : les droits du rôle s'appliquent. Une liste : délégation propre à ce compte.
    habilitations = models.JSONField(null=True, blank=True)
    # Exceptions par fonction, seulement si les habilitations sont personnalisées.
    precisions = models.JSONField(null=True, blank=True)
    # Sans DRH nommé, le DAAF désigne les comptes qui tiennent le rôle de la DRH par délégation : ils donnent le visa RH des congés.
    delegue_drh = models.BooleanField(default=False)
    # Sans DRH nommé : le directeur qui tient son rôle (signe l'acte de congé). La délégation à un sous-directeur ne vaut que sous lui.
    interim_drh = models.BooleanField(default=False)
    # Posé quand le mot de passe est celui d'origine, trop faible, ou choisi par un administrateur.
    mot_de_passe_a_changer = models.BooleanField(default=False)
    signature = models.FileField(upload_to="signatures/%Y/%m", blank=True)

    class Meta:
        indexes = [models.Index(fields=["role"], name="profil_role")]

    def __str__(self) -> str:
        return self.user.get_full_name() or self.user.username


class SnapshotExercice(models.Model):
    annee = models.PositiveIntegerField(unique=True)
    accueil = models.JSONField(default=dict)
    dashboard = models.JSONField(default=dict)
    carriere = models.JSONField(default=dict)
    modules = models.JSONField(default=dict)


class BlocEcran(models.Model):
    """Contenu de pilotage d'un écran sans source dans la base (indicateur externe, calendrier, référentiel affiché).

    Modifiable dans l'administration ; les registres, eux, sont des modèles à part entière.
    """

    ecran = models.SlugField(max_length=40)
    cle = models.SlugField(max_length=60)
    contenu = models.JSONField(default=dict)

    class Meta:
        unique_together = [("ecran", "cle")]
        ordering = ["ecran", "cle"]

    def __str__(self) -> str:
        return f"{self.ecran} · {self.cle}"


class RattachementEquipe(models.Model):
    """Ajout d'un agent à l'équipe d'un responsable (Mon équipe › Ma team).

    Le responsable (N) peut ajouter qui il veut, mais l'ajout ne prend effet que lorsque son supérieur (N+1) l'a confirmé ;
    l'ajout de N+1 est confirmé par N+2, et ainsi de suite jusqu'au sommet, qui n'a personne à consulter. Un supérieur qui
    ajoute d'autorité dans l'équipe d'un de ses collaborateurs n'attend la confirmation de personne.
    """

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente de confirmation"
        VALIDE = "valide", "Confirmé"
        REFUSE = "refuse", "Refusé"
        ANNULE = "annule", "Annulé"

    membre = models.ForeignKey(User, on_delete=models.CASCADE, related_name="rattachements_membre")
    responsable = models.ForeignKey(User, on_delete=models.CASCADE, related_name="rattachements_equipe")
    propose_par = models.ForeignKey(User, on_delete=models.CASCADE, related_name="rattachements_proposes")
    # Le supérieur du responsable au moment de la demande : celui qui confirme (aucun, au sommet de la hiérarchie).
    valideur = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="rattachements_a_valider")
    ancien_superieur = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)
    d_autorite = models.BooleanField(default=False)
    motif = models.CharField(max_length=240, blank=True)
    cree_le = models.DateTimeField(default=timezone.now)
    decide_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le", "-id"]


class PoleMinisteriel(models.Model):
    """Pôle du ministère auquel se rattachent les structures."""

    code = models.SlugField(max_length=40, unique=True)
    nom = models.CharField(max_length=180)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre", "nom"]
        verbose_name = "pôle"

    def __str__(self) -> str:
        return self.nom


class EntiteTutelle(models.Model):
    """Ministère, direction générale, direction centrale, sous-direction ou service."""

    class Niveau(models.TextChoices):
        MINISTERE = "ministere", "Ministère"
        DIRECTION_GENERALE = "direction-generale", "Direction générale"
        DIRECTION_CENTRALE = "direction-centrale", "Direction centrale"
        SOUS_DIRECTION = "sous-direction", "Sous-direction"
        SERVICE = "service", "Service"

    code = models.SlugField(max_length=40, unique=True)
    nom = models.CharField(max_length=220)
    pole = models.ForeignKey(PoleMinisteriel, on_delete=models.PROTECT, related_name="structures")
    niveau = models.CharField(max_length=20, choices=Niveau.choices, default=Niveau.DIRECTION_CENTRALE)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="enfants",
    )
    ordre = models.PositiveSmallIntegerField(default=0)
    quorum_presence_pourcent = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text="Présence minimale de la structure ; vide : celle de la structure qui la contient, puis le quorum par défaut",
    )

    class Meta:
        ordering = ["ordre", "nom"]
        verbose_name = "structure"

    def save(self, *args, **kwargs):
        self.nom = nom_structure(self.nom)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.nom


class PosteSensible(models.Model):
    """Poste clé dont le titulaire part : la relève se prépare en binôme."""

    intitule = models.CharField(max_length=160)
    titulaire = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="postes_sensibles")
    depart = models.DateField()
    successeur = models.CharField(max_length=160, blank=True)
    progression = models.PositiveSmallIntegerField(default=0, help_text="Avancement du tutorat, en %")
    commentaire = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["depart"]


class GradeReferentiel(models.Model):
    """Grade de la fonction publique, liste de référence du ministère."""

    code = models.CharField(max_length=8, unique=True)
    categorie = models.CharField(max_length=1)
    libelle = models.CharField(max_length=320)
    ordre = models.PositiveSmallIntegerField(default=0)
    en_vigueur = models.BooleanField(default=True)

    class Meta:
        ordering = ["ordre", "code"]
        verbose_name = "grade"

    def __str__(self) -> str:
        return self.code


class EmploiReferentiel(models.Model):
    """Emploi classé par le décret de 2015, ou ajouté par le ministère."""

    code = models.SlugField(max_length=96, unique=True)
    libelle = models.CharField(max_length=220)
    famille = models.CharField(max_length=40)
    grade = models.ForeignKey(GradeReferentiel, on_delete=models.PROTECT, related_name="emplois")
    ordre = models.PositiveSmallIntegerField(default=0)
    SOURCES = [("fonction_publique", "Reconnu par la Fonction publique"), ("ministere", "Ajouté par le ministère")]
    source = models.CharField(max_length=20, choices=SOURCES, default="fonction_publique")

    class Meta:
        ordering = ["ordre", "libelle"]
        verbose_name = "emploi"

    def __str__(self) -> str:
        return self.libelle


class CorrespondanceColonne(models.Model):
    """Mémoire des chargements de la base du personnel : l'en-tête d'une colonne du classeur de l'administration, et le champ de SIGRH qu'elle alimente.

    Le chargement suivant reconnaît les mêmes en-têtes sans rien demander. Un champ vide signifie « colonne volontairement ignorée ».
    """

    entete = models.CharField(max_length=200, unique=True, help_text="En-tête du classeur, sans accents ni casse")
    champ = models.CharField(max_length=40, blank=True)
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["entete"]

    def __str__(self) -> str:
        return f"{self.entete} → {self.champ or 'ignorée'}"


class PosteTravail(models.Model):
    """Poste de travail d'une structure, avec l'emploi attendu et, s'il est occupé, l'agent qui le tient.

    La cartographie des postes sert de référence : la situation optimale la rapproche des agents réellement en place.
    """

    structure = models.ForeignKey("EntiteTutelle", on_delete=models.CASCADE, related_name="postes_travail")
    intitule = models.CharField(max_length=200)
    emploi = models.ForeignKey(EmploiReferentiel, null=True, blank=True, on_delete=models.SET_NULL, related_name="postes_travail")
    titulaire = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.SET_NULL, related_name="postes_travail")
    ordre = models.PositiveSmallIntegerField(default=0)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["structure__ordre", "structure__nom", "ordre", "intitule", "id"]
        verbose_name = "poste de travail"
        verbose_name_plural = "postes de travail"
        indexes = [models.Index(fields=["structure"], name="poste_travail_structure")]

    def __str__(self) -> str:
        return f"{self.intitule} ({self.structure})"


class ParametresMinistere(models.Model):
    """Réglages uniques du ministère : identité et portrait officiel de la ministre."""

    class Civilite(models.TextChoices):
        MADAME = "Madame", "Madame"
        MONSIEUR = "Monsieur", "Monsieur"

    civilite = models.CharField(max_length=20, blank=True, choices=Civilite.choices)
    nom = models.CharField(max_length=160, blank=True)
    ministre_matricule = models.CharField(
        max_length=150, blank=True,
        help_text="Matricule du compte ministre, renseigné depuis les paramètres. Provisoire tant que le matricule définitif n'est pas connu.",
    )
    photo = models.FileField(upload_to="ministere", blank=True)
    logo = models.FileField(upload_to="ministere/logo", blank=True, help_text="Logo de la structure ; vide : les armoiries par défaut")
    logotype = models.FileField(
        upload_to="ministere/logotype", blank=True,
        help_text="Logotype du ministère (connexion, barre du haut, exports Excel) ; vide : le logotype livré avec l'application",
    )
    donnees_reelles = models.BooleanField(default=False, help_text="Vrai une fois l'effectif réel chargé : plus de données de démonstration")
    connexion_active = models.BooleanField(default=False)
    admin_matricule = models.CharField(max_length=150, blank=True)
    inactivite_minutes = models.PositiveSmallIntegerField(default=15)
    # Sans connexion, le poste n'est plus surveillé par le serveur : la session se ferme plus vite.
    inactivite_hors_ligne_minutes = models.PositiveSmallIntegerField(default=5)
    quorum_presence_pourcent = models.PositiveSmallIntegerField(default=65)
    # Vrai : le quorum du ministère est la moyenne de ceux que les responsables ont définis dans leurs structures (65 % faute d'en trouver).
    quorum_automatique = models.BooleanField(default=True)
    delai_visa_acte_jours = models.PositiveSmallIntegerField(default=2)
    delai_validation_hierarchie_jours = models.PositiveSmallIntegerField(default=3)
    couleur_principale = models.CharField(max_length=7, default="#FF8200", help_text="Figée : orange du drapeau, Pantone 151 C.")
    couleur_accent = models.CharField(max_length=7, default="#009A44", help_text="Figée : vert du drapeau, Pantone 347 C.")
    signataire_matricule = models.CharField(max_length=32, blank=True, help_text="Matricule de l'agent qui signe les documents finaux")

    class Meta:
        verbose_name = "paramètres du ministère"
        verbose_name_plural = "paramètres du ministère"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)


class AdhesionJuridique(models.Model):
    """Acceptation, par un compte, d'une version d'un document juridique (CGU, confidentialité, protection des données).

    Une ligne par compte, document et version : une nouvelle version du document redemande l'adhésion.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="adhesions")
    document = models.CharField(max_length=40)
    version = models.CharField(max_length=20)
    accepte_le = models.DateTimeField(default=timezone.now)
    adresse_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["accepte_le"]
        constraints = [models.UniqueConstraint(fields=["user", "document", "version"], name="adhesion_unique")]


class TacheFond(models.Model):
    """Traitement long confié à Celery : import, export ou génération. Seul celui qui l'a lancé la suit et en retire le résultat."""

    class Statut(models.TextChoices):
        ATTENTE = "attente", "En attente"
        EN_COURS = "en_cours", "En cours"
        TERMINEE = "terminee", "Terminée"
        ECHEC = "echec", "Échec"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE, related_name="taches_fond")
    libelle = models.CharField(max_length=160)
    statut = models.CharField(max_length=12, choices=Statut.choices, default=Statut.ATTENTE)
    progression = models.PositiveSmallIntegerField(default=0)
    message = models.CharField(max_length=240, blank=True)
    # Ce que la vue a répondu : code HTTP et corps JSON (ou fichier produit).
    code_http = models.PositiveSmallIntegerField(default=0)
    resultat = models.JSONField(null=True, blank=True)
    fichier = models.FileField(upload_to="taches/%Y/%m", blank=True)
    nom_fichier = models.CharField(max_length=200, blank=True)
    type_contenu = models.CharField(max_length=120, blank=True)
    # De quoi rejouer la requête dans le worker.
    vue = models.CharField(max_length=200)
    requete = models.JSONField(default=dict)
    cree_le = models.DateTimeField(auto_now_add=True)
    termine_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le"]
        indexes = [models.Index(fields=["utilisateur", "-cree_le"])]
        verbose_name = "tâche de fond"


class CleIdempotence(models.Model):
    """Réponse mémorisée d'une action rejouable (voir `hors_ligne.idempotente`).

    Une action saisie hors ligne est envoyée au retour de la connexion ; si la coupure survient après l'envoi, le client
    la renvoie. La clé (choisie par le client, unique par utilisateur) fait renvoyer la réponse déjà donnée au lieu de
    refaire l'action. `statut` reste vide tant que la première exécution n'est pas terminée.
    """

    utilisateur = models.CharField(max_length=40)
    cle = models.CharField(max_length=80)
    empreinte = models.CharField(max_length=64)
    statut = models.PositiveSmallIntegerField(null=True, blank=True)
    reponse = models.JSONField(null=True, blank=True)
    creee_le = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["utilisateur", "cle"], name="idempotence_unique_par_utilisateur")]
        indexes = [models.Index(fields=["creee_le"])]
        verbose_name = "clé d'idempotence"


class TicketDsi(models.Model):
    """Demande d'assistance adressée à la DSI depuis la page d'accueil (connexion, enrôlement, donnée erronée…).

    Elle s'ouvre sans connexion : un agent qui n'arrive pas à se connecter doit pouvoir la déposer. L'administrateur la prend en charge,
    la résout et laisse une réponse ; si l'auteur était connecté, il en est notifié.
    """

    class Categorie(models.TextChoices):
        CONNEXION = "connexion", "Connexion ou mot de passe"
        ENROLEMENT = "enrolement", "Enrôlement ou synchronisation d'un matricule"
        DONNEES = "donnees", "Donnée erronée ou manquante"
        AUTRE = "autre", "Autre difficulté"

    class Statut(models.TextChoices):
        OUVERT = "ouvert", "Ouvert"
        EN_COURS = "en_cours", "En cours de traitement"
        RESOLU = "resolu", "Résolu"

    reference = models.CharField(max_length=20, unique=True)
    nom = models.CharField(max_length=160)
    matricule = models.CharField(max_length=150, blank=True)
    courriel = models.CharField(max_length=160, blank=True)
    telephone = models.CharField(max_length=40, blank=True)
    categorie = models.CharField(max_length=20, choices=Categorie.choices, default=Categorie.AUTRE)
    objet = models.CharField(max_length=160)
    description = models.TextField(max_length=3000)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.OUVERT)
    auteur = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="tickets_dsi")
    traite_par = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="tickets_dsi_traites")
    reponse = models.TextField(max_length=2000, blank=True)
    cree_le = models.DateTimeField(default=timezone.now)
    modifie_le = models.DateTimeField(auto_now=True)
    resolu_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le", "-id"]
        verbose_name = "ticket DSI"

    def __str__(self) -> str:
        return f"{self.reference} — {self.objet}"


class EchecConnexion(models.Model):
    """Essai de connexion manqué : au-delà d'un seuil, le compte ou l'adresse attend un quart d'heure."""

    matricule = models.CharField(max_length=150, db_index=True)
    adresse = models.CharField(max_length=45, blank=True, db_index=True)
    le = models.DateTimeField(auto_now_add=True)


class Consultation(models.Model):
    """Lecture d'un dossier par un autre que son titulaire. Les matricules sont écrits en clair : la trace survit au compte."""

    lecteur = models.CharField(max_length=150)
    matricule = models.CharField(max_length=150, db_index=True)
    rubrique = models.CharField(max_length=80)
    prechargement = models.BooleanField(default=False)
    adresse = models.CharField(max_length=45, blank=True)
    le = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [models.Index(fields=["lecteur", "matricule", "le"], name="consultation_lecteur")]


class EtatEdite(models.Model):
    """Registre des états de dossier remis : c'est lui que consulte la vérification publique, et lui qui permet de révoquer un état."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(max_length=60)
    matricule = models.CharField(max_length=20, db_index=True)
    edite_le = models.DateTimeField(default=timezone.now)
    edite_par = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    empreinte = models.CharField(max_length=64)
    revoque_le = models.DateTimeField(null=True, blank=True)
    revoque_par = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    motif = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["-edite_le"]

    def __str__(self) -> str:
        return f"{self.reference} · {self.edite_le:%d/%m/%Y}"
