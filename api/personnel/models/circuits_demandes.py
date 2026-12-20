"""Habilitations, circuits de validation, demandes, absences et congés."""


from django.contrib.auth.models import User
from django.db import models

from ..hors_ligne_catalogue import capacites_defaut as capacites_hors_ligne_defaut
from .agents import Agent


class VisaEnAttente(models.Model):
    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente"
        VISE = "vise", "Visé"
        COMPLEMENT = "complement", "Complément demandé"

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="visas")
    acte = models.ForeignKey("Acte", on_delete=models.SET_NULL, null=True, blank=True, related_name="visas_drh")
    objet = models.CharField(max_length=280)
    echeance = models.CharField(max_length=120)
    visa_amont = models.CharField(max_length=180)
    categorie = models.CharField(max_length=40)
    urgent = models.BooleanField(default=False)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)
    traite_le = models.DateTimeField(null=True, blank=True)
    signature = models.FileField(upload_to="visas/%Y/%m", blank=True)

    class Meta:
        ordering = ["id"]


class LigneAvancement(models.Model):
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="avancements")
    emploi = models.CharField(max_length=180)
    structure = models.CharField(max_length=200)
    grade_echelon = models.CharField(max_length=80)
    anciennete = models.CharField(max_length=80)
    proposition = models.CharField(max_length=80)
    mode = models.CharField(max_length=80)
    note = models.CharField(max_length=16)
    avis = models.CharField(max_length=80)
    statut = models.CharField(max_length=80)

    class Meta:
        ordering = ["id"]


class EtapeCircuit(models.Model):
    ordre = models.PositiveSmallIntegerField(unique=True)
    titre = models.CharField(max_length=80)
    compteur = models.CharField(max_length=16)
    detail = models.CharField(max_length=80)

    class Meta:
        ordering = ["ordre"]


class Demande(models.Model):
    reference = models.CharField(max_length=32, unique=True)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="demandes")
    nature = models.CharField(max_length=140)
    icone = models.CharField(max_length=40, default="edit_note")
    etape = models.CharField(max_length=140)
    responsable = models.CharField(max_length=140)
    echeance = models.CharField(max_length=80)
    depose_le = models.DateField()
    categorie = models.CharField(max_length=40)
    # Demande d'acte déposée par l'agent (categorie « acte »).
    type_acte = models.CharField(max_length=40, blank=True)
    motif = models.TextField(blank=True)
    debut = models.DateField(null=True, blank=True)
    fin = models.DateField(null=True, blank=True)
    destinataire = models.CharField(max_length=160, blank=True)
    justificatif = models.FileField(upload_to="justificatifs/%Y/%m", blank=True)
    # Document final signé physiquement, joint par le secrétariat une fois toutes les validations obtenues.
    document_signe = models.FileField(upload_to="documents-signes/%Y/%m", blank=True)
    signe_le = models.DateField(null=True, blank=True)
    signe_par = models.CharField(max_length=120, blank=True)
    # Congé annuel : exercice dont relèvent les jours accordés (le plus ancien exercice qui comptait encore des jours).
    exercice = models.PositiveSmallIntegerField(null=True, blank=True)
    # Congé annuel : demandé hors du calendrier validé (cas de force majeure, motif obligatoire, validé par le N+1) ou rattaché à son plan.
    hors_planification = models.BooleanField(default=False)
    motif_hors_planification = models.CharField(max_length=240, blank=True)
    plan = models.ForeignKey("PlanConge", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        indexes = [models.Index(fields=["depose_le"], name="demande_depot"), models.Index(fields=["categorie"], name="demande_categorie")]
        ordering = ["-depose_le"]


class VisaDemande(models.Model):
    """Visa d'une étape du circuit, avec le commentaire laissé par la hiérarchie."""

    demande = models.ForeignKey(Demande, on_delete=models.CASCADE, related_name="visas")
    ordre = models.PositiveSmallIntegerField()
    instance = models.CharField(max_length=120)
    titulaire = models.CharField(max_length=120, blank=True)
    fonction = models.CharField(max_length=160, blank=True)
    avis = models.CharField(max_length=40)
    commentaire = models.TextField(blank=True)
    date = models.DateField(null=True, blank=True)
    # Instant exact de l'étape (la date seule n'a pas d'heure) : sert à afficher le temps passé chez chaque acteur.
    fait_le = models.DateTimeField(null=True, blank=True)
    reference = models.CharField(max_length=80, blank=True)
    signature = models.FileField(upload_to="visas/%Y/%m", blank=True)
    # Étape « reçu par la secrétaire du signataire » : la secrétaire chez qui l'acte a été déposé, choisie par celle qui l'a déposé.
    destinataire = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["ordre"]
        unique_together = [("demande", "ordre")]


class PieceDemande(models.Model):
    """Pièce jointe supplémentaire d'une demande d'acte (le premier fichier reste sur la demande)."""

    demande = models.ForeignKey(Demande, on_delete=models.CASCADE, related_name="pieces_jointes")
    fichier = models.FileField(upload_to="justificatifs/%Y/%m")


class RoleMatrice(models.Model):
    ordre = models.PositiveSmallIntegerField(unique=True)
    role = models.CharField(max_length=80)
    description = models.CharField(max_length=180)
    icone = models.CharField(max_length=40)
    droits = models.JSONField(default=list)
    superieurs = models.JSONField(default=list)
    # Exceptions par fonction : clé = id de fonction, valeur = lecture, saisie, validation ou refus.
    precisions = models.JSONField(default=dict)

    class Meta:
        ordering = ["ordre"]


class DroitHorsLigne(models.Model):
    """Ce qu'un rôle peut faire hors ligne (codes de `hors_ligne_catalogue.CAPACITES`).

    Table à part : la matrice des rôles est lue par d'anciennes migrations avec le modèle courant, elle ne doit pas gagner de colonne.
    Un rôle sans ligne reçoit toutes les capacités.
    """

    role = models.OneToOneField(RoleMatrice, on_delete=models.CASCADE, related_name="droit_hors_ligne")
    capacites = models.JSONField(default=capacites_hors_ligne_defaut)

    class Meta:
        verbose_name = "droit hors ligne"


class ModuleHabilitation(models.Model):
    """Colonne de la matrice : un module dont chaque rôle reçoit un niveau d'accès."""

    ordre = models.PositiveSmallIntegerField(unique=True)
    libelle = models.CharField(max_length=80, unique=True)

    class Meta:
        ordering = ["ordre"]
        verbose_name = "module d'habilitation"


class FonctionHabilitation(models.Model):
    """Fonction précise d'un module. Sans exception, elle suit le droit du module."""

    module = models.ForeignKey(ModuleHabilitation, on_delete=models.CASCADE, related_name="fonctions")
    ordre = models.PositiveSmallIntegerField()
    libelle = models.CharField(max_length=80)

    class Meta:
        ordering = ["module__ordre", "ordre"]
        constraints = [
            models.UniqueConstraint(fields=["module", "ordre"], name="fonction_habilitation_ordre"),
            models.UniqueConstraint(fields=["module", "libelle"], name="fonction_habilitation_libelle"),
        ]
        verbose_name = "fonction d'habilitation"


class TypeConge(models.Model):
    """Référentiel des congés : une famille peut regrouper des durées."""

    code = models.SlugField(max_length=40, unique=True)
    libelle = models.CharField(max_length=80)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="enfants")
    ordre = models.PositiveSmallIntegerField(default=0)
    actif = models.BooleanField(default=True, help_text="Un congé désactivé n'est plus proposé aux agents ; il est conservé avec son modèle de certificat.")

    defaut_n1 = models.CharField(
        max_length=5, blank=True, default="", choices=[("avec", "Circuit par défaut avec N+1"), ("sans", "Circuit par défaut sans N+1")],
        help_text="Circuit par défaut suivi sans circuit attribué ; vide = automatique (sans N+1 pour un acte sans période, avec N+1 sinon).",
    )

    class Meta:
        ordering = ["ordre", "libelle"]

    def __str__(self) -> str:
        return self.libelle


class TypeAbsence(models.Model):
    """Autorisations et absences distinctes des congés statutaires."""

    code = models.SlugField(max_length=40, unique=True)
    libelle = models.CharField(max_length=120)
    ordre = models.PositiveSmallIntegerField(default=0)

    defaut_n1 = models.CharField(
        max_length=5, blank=True, default="", choices=[("avec", "Circuit par défaut avec N+1"), ("sans", "Circuit par défaut sans N+1")],
        help_text="Circuit par défaut suivi sans circuit attribué ; vide = automatique (sans N+1 pour un acte sans période, avec N+1 sinon).",
    )

    class Meta:
        ordering = ["ordre", "libelle"]

    def __str__(self) -> str:
        return self.libelle


class ActeDemandable(models.Model):
    """Acte que l'agent peut demander depuis son profil ; configuré avec les circuits de validation."""

    code = models.SlugField(max_length=40, unique=True)
    libelle = models.CharField(max_length=160)
    icone = models.CharField(max_length=40, default="description")
    periode = models.BooleanField(default=False, help_text="L'agent indique une date de début et une date de fin.")
    destinataire = models.BooleanField(default=False, help_text="L'agent peut préciser à qui l'acte est destiné.")
    justificatif = models.CharField(max_length=200, blank=True, help_text="Conseil affiché pour le justificatif à joindre.")
    justificatif_obligatoire = models.BooleanField(default=False, help_text="La demande n'est pas recevable sans justificatif.")
    ordre = models.PositiveSmallIntegerField(default=0)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="enfants")
    libelle_groupe = models.CharField(max_length=160, blank=True, help_text="Titre du groupe dans la liste des actes, quand la rubrique en a ; sinon son libellé")
    actif = models.BooleanField(default=True, help_text="Un acte désactivé n'est plus proposé aux agents ; il est conservé avec son modèle.")

    defaut_n1 = models.CharField(
        max_length=5, blank=True, default="", choices=[("avec", "Circuit par défaut avec N+1"), ("sans", "Circuit par défaut sans N+1")],
        help_text="Circuit par défaut suivi sans circuit attribué ; vide = automatique (sans N+1 pour un acte sans période, avec N+1 sinon).",
    )

    class Meta:
        ordering = ["ordre", "libelle"]

    def __str__(self) -> str:
        return self.libelle


class CircuitValidation(models.Model):
    """Chaîne de visas, attribuée ensuite à un congé ou à une absence précis."""

    nom = models.CharField(max_length=120)
    actif = models.BooleanField(default=True, help_text="Un circuit désactivé n'est plus appliqué (les éléments suivent le circuit par défaut) mais reste conservé.")

    class Meta:
        ordering = ["nom"]

    def __str__(self) -> str:
        return self.nom


class ModeleDocument(models.Model):
    """Modèle de document (acte demandable) rédigé dans l'application : un brouillon, et la version publiée qui fait foi.

    Le contenu (titre, réglages, corps en texte riche avec champs automatiques) est un JSON validé par `modeles_documents`.
    Tant qu'aucune version n'est publiée, c'est le modèle d'origine du système qui s'applique.
    """

    famille = models.CharField(max_length=20, default="acte")
    code = models.SlugField(max_length=40)
    brouillon = models.JSONField(default=dict, blank=True)
    publie = models.JSONField(null=True, blank=True)
    version = models.PositiveIntegerField(default=0, help_text="Numéro de la version publiée.")
    publie_le = models.DateTimeField(null=True, blank=True)
    publie_par = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("famille", "code")]

    def __str__(self) -> str:
        return f"{self.famille}:{self.code} (v{self.version})"


class EtapeValidation(models.Model):
    circuit = models.ForeignKey(CircuitValidation, on_delete=models.CASCADE, related_name="etapes")
    ordre = models.PositiveSmallIntegerField()
    instance = models.CharField(max_length=120)
    fonction = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["ordre"]
        unique_together = [("circuit", "ordre")]


class AttributionCircuit(models.Model):
    """Un élément (congé ou absence) ne suit qu'un seul circuit."""

    class Famille(models.TextChoices):
        CONGE = "conge", "Congé"
        ABSENCE = "absence", "Absence"
        ACTE = "acte", "Acte administratif"

    circuit = models.ForeignKey(CircuitValidation, on_delete=models.CASCADE, related_name="attributions")
    famille = models.CharField(max_length=20, choices=Famille.choices)
    code = models.SlugField(max_length=40)

    class Meta:
        unique_together = [("famille", "code")]


class TypeActe(models.Model):
    """Actes et pièces que la plateforme gère pour le moment."""

    code = models.SlugField(max_length=40, unique=True)
    libelle = models.CharField(max_length=160)
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordre", "libelle"]

    def __str__(self) -> str:
        return self.libelle


class Absence(models.Model):
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="absences")
    nature = models.CharField(max_length=120)
    debut = models.DateField()
    fin = models.DateField()
    jours = models.PositiveSmallIntegerField()
    statut = models.CharField(max_length=40)
    interim = models.CharField(max_length=160, blank=True)

    # Autorisations instruites par le gestionnaire (écran Carrières · Absences).
    class TypeAutorisation(models.TextChoices):
        AUTORISATION = "autorisation", "Autorisation d'absence"
        SPECIALE = "autorisation-speciale", "Autorisation spéciale d'absence"
        PERMISSION = "permission-speciale", "Permission spéciale d'absence"

    class Decision(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente de décision"
        VALIDEE = "validee", "Validée"
        INVALIDEE = "invalidee", "Invalidée"

    type_autorisation = models.CharField(max_length=40, choices=TypeAutorisation.choices, blank=True)
    justificatif = models.CharField(max_length=200, blank=True)
    decision = models.CharField(max_length=20, choices=Decision.choices, blank=True)
    motif_decision = models.TextField(blank=True)
    decide_le = models.DateField(null=True, blank=True)

    # Congés soumis à l'arbitrage de la sous-direction des carrières (écran Carrières · Congés).
    class Instruction(models.TextChoices):
        PRET_SIGNATURE = "pret_signature", "Prêt pour signature de l'arrêté DRH"
        APPROBATION_AUTO = "approbation_auto", "Approbation automatique"
        REMPLACEMENT = "remplacement", "Remplacement temporaire acté"
        CONFLIT_QUORUM = "conflit_quorum", "Conflit de quorum de service"
        SIGNE = "signe", "Arrêté signé"
        REJETE = "rejete", "Demande rejetée"
        DECALE = "decale", "Avis défavorable : départ à décaler"

    instruction = models.CharField(max_length=20, choices=Instruction.choices, blank=True)
    interim_detail = models.CharField(max_length=120, blank=True)
    # Demande déposée par l'agent depuis son profil, dont cette absence est l'inscription au registre.
    demande = models.OneToOneField("Demande", null=True, blank=True, on_delete=models.SET_NULL, related_name="absence_liee")

    class Meta:
        indexes = [models.Index(fields=["debut", "fin"], name="absence_periode")]
        ordering = ["-debut"]


class VisaDossier(models.Model):
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="visas_dossier")
    ordre = models.PositiveSmallIntegerField()
    instance = models.CharField(max_length=120)
    titulaire = models.CharField(max_length=120)
    fonction = models.CharField(max_length=160)
    avis = models.CharField(max_length=40)
    commentaire = models.TextField(blank=True)
    date = models.DateField(null=True, blank=True)
    reference = models.CharField(max_length=80, blank=True)

    class Meta:
        ordering = ["ordre"]


class PlanConge(models.Model):
    """Calendrier de congés d'un agent pour un exercice : choisi par l'agent, harmonisé et validé par son N+1."""

    class Origine(models.TextChoices):
        SAISIE = "saisie", "Choix de l'agent"
        CHEF = "chef", "Fixé par le responsable"

    class Palier(models.TextChoices):
        AGENT = "agent", "Chez l'agent"
        HIERARCHIE = "hierarchie", "Chez le supérieur"
        RH = "rh", "Équipe RH"
        # Étape du sous-directeur du personnel (DAAF), seulement tant que le DRH n'est pas nommé.
        SD = "sd", "Sous-directeur du personnel"
        # Le DRH, ou le DAAF qui assume son intérim tant qu'il n'est pas nommé.
        DRH = "drh", "Validation finale"
        PUBLIE = "publie", "Calendrier validé"

    exercice = models.PositiveSmallIntegerField()
    agent = models.ForeignKey(User, on_delete=models.CASCADE, related_name="plans_conges")
    debut = models.DateField()
    fin = models.DateField()
    # Les congés peuvent se prendre en deux temps : seconde période, après la première.
    debut2 = models.DateField(null=True, blank=True)
    fin2 = models.DateField(null=True, blank=True)
    origine = models.CharField(max_length=20, choices=Origine.choices, default=Origine.SAISIE)
    palier = models.CharField(max_length=20, choices=Palier.choices, default=Palier.AGENT)
    chez = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="plans_conges_a_voir",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["exercice", "agent"], name="plan_conge_agent_exercice_unique"),
        ]
        ordering = ["agent__last_name", "agent__first_name"]
        verbose_name = "plan de congé"

    def __str__(self) -> str:
        return f"{self.agent_id} · {self.debut} – {self.fin}"


class MouvementPlanConge(models.Model):
    """Trace d'une validation ou d'une modification, avec son motif."""

    plan = models.ForeignKey(PlanConge, on_delete=models.CASCADE, related_name="mouvements")
    auteur = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="mouvements_plans_conges")
    action = models.CharField(max_length=20)
    motif = models.TextField(blank=True)
    debut = models.DateField(null=True, blank=True)
    fin = models.DateField(null=True, blank=True)
    debut2 = models.DateField(null=True, blank=True)
    fin2 = models.DateField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le", "-id"]
        verbose_name = "mouvement de plan de congé"


class RepriseConge(models.Model):
    """Demande ultérieure de changement, qui remonte la hiérarchie jusqu'au DRH."""

    class Palier(models.TextChoices):
        HIERARCHIE = "hierarchie", "Chez le supérieur"
        RH = "rh", "Équipe RH"
        SD = "sd", "Sous-directeur du personnel"
        DRH = "drh", "Validation finale"
        ACCEPTEE = "acceptee", "Acceptée"
        REFUSEE = "refusee", "Refusée"

    plan = models.ForeignKey(PlanConge, on_delete=models.CASCADE, related_name="reprises")
    demandeur = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reprises_conges")
    debut = models.DateField()
    fin = models.DateField()
    debut2 = models.DateField(null=True, blank=True)
    fin2 = models.DateField(null=True, blank=True)
    motif = models.TextField()
    palier = models.CharField(max_length=20, choices=Palier.choices, default=Palier.HIERARCHIE)
    chez = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="reprises_conges_a_voir",
    )
    creee_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creee_le"]
        verbose_name = "reprise de congé"


class RappelRetour(models.Model):
    """Rappel déjà envoyé la veille d'un retour, afin de ne prévenir qu'une fois."""

    destinataire = models.ForeignKey(User, on_delete=models.CASCADE, related_name="rappels_retours")
    cle = models.CharField(max_length=80)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["destinataire", "cle"], name="rappel_retour_unique"),
        ]
        verbose_name = "rappel de retour"
