"""Agents, famille, diplômes, parcours, notation et droits à congé."""


from django.db import models

from ..normalisation import nom_structure, normaliser_identite



class Agent(models.Model):
    matricule = models.CharField(max_length=32, unique=True)
    nom = models.CharField(max_length=80)
    prenoms = models.CharField(max_length=120)
    initiales = models.CharField(max_length=4)
    corps = models.CharField(max_length=180)
    grade = models.CharField(max_length=40)
    echelon = models.CharField(max_length=20)
    indice = models.PositiveIntegerField(default=0)
    structure = models.CharField(max_length=240)
    direction = models.CharField(max_length=240, blank=True)
    sous_direction = models.CharField(max_length=240, blank=True)
    service = models.CharField(max_length=240, blank=True)
    emploi = models.CharField(max_length=240, blank=True)
    type_agent = models.CharField(max_length=80, blank=True)
    mode_recrutement = models.CharField(max_length=120, blank=True)
    fonction = models.CharField(max_length=180, blank=True)
    situation = models.CharField(max_length=80, default="En activité")
    anciennete = models.CharField(max_length=80, blank=True)
    prise_service = models.CharField(max_length=40, blank=True)
    prise_service_ministere = models.DateField(null=True, blank=True)
    prise_service_emploi = models.DateField(null=True, blank=True)
    prise_service_fonction = models.DateField(null=True, blank=True)
    visite_medicale = models.CharField(max_length=160, blank=True)
    affiliation_cgrae = models.CharField(max_length=160, blank=True)
    conges_acquis = models.PositiveSmallIntegerField(default=30)
    conges_consommes = models.PositiveSmallIntegerField(default=0)
    report_conges = models.PositiveSmallIntegerField(default=0)
    autorisations_acquises = models.PositiveSmallIntegerField(default=10)
    categorie = models.CharField(max_length=40, blank=True)
    sexe = models.CharField(max_length=1, choices=[("H", "Homme"), ("F", "Femme")], default="H")
    date_naissance = models.DateField(null=True, blank=True)
    lieu_naissance = models.CharField(max_length=160, blank=True)
    nom_jeune_fille = models.CharField(max_length=120, blank=True)
    statut_matrimonial = models.CharField(
        max_length=12,
        blank=True,
        choices=[
            ("celibataire", "Célibataire"),
            ("marie", "Marié(e)"),
            ("veuf", "Veuf / veuve"),
            ("divorce", "Divorcé(e)"),
        ],
    )
    date_mariage = models.DateField(null=True, blank=True)
    type_piece_identite = models.CharField(
        max_length=20,
        blank=True,
        choices=[
            ("cni", "Carte nationale d'identité (CNI)"),
            ("passeport", "Passeport"),
            ("attestation", "Attestation d'identité"),
            ("permis", "Permis de conduire"),
            ("consulaire", "Carte consulaire"),
        ],
    )
    numero_piece_identite = models.CharField(max_length=40, blank=True)
    piece_identite = models.FileField(upload_to="identite/%Y/%m", blank=True)
    niveau_etude = models.CharField(
        max_length=10,
        blank=True,
        choices=[
            ("cepe", "CEPE"),
            ("bepc", "BEPC"),
            ("bac", "BAC"),
            ("licence", "Licence"),
            ("master", "Master"),
            ("doctorat", "Doctorat"),
        ],
    )
    libelle_diplome = models.CharField(max_length=240, blank=True)
    domaine_formation = models.CharField(max_length=160, blank=True)
    conjoint_nom = models.CharField(max_length=120, blank=True)
    conjoint_prenoms = models.CharField(max_length=160, blank=True)
    conjoint_telephone = models.CharField(max_length=40, blank=True)
    conjoint_courriel = models.EmailField(blank=True)
    adresse_residence = models.CharField(max_length=240, blank=True)
    ville = models.CharField(max_length=120, blank=True)
    telephone_secondaire = models.CharField(max_length=40, blank=True)
    contact_urgence_nom = models.CharField(max_length=160, blank=True)
    contact_urgence_telephone = models.CharField(max_length=40, blank=True)
    telephone = models.CharField(max_length=40, blank=True)
    courriel = models.EmailField(blank=True)
    localisation = models.CharField(max_length=200, blank=True)
    habilitation = models.CharField(max_length=80, blank=True)
    photo = models.FileField(upload_to="portraits/%Y/%m", blank=True)

    class Meta:
        indexes = [models.Index(fields=["nom", "prenoms"], name="agent_nom_prenoms")]
        ordering = ["nom", "prenoms"]

    def save(self, *args, **kwargs):
        # Une seule graphie, quelle que soit la saisie : voir personnel/normalisation.py.
        identite = normaliser_identite(self.nom, self.prenoms, self.nom_jeune_fille, deduire_epoux=False)
        self.nom, self.prenoms, self.nom_jeune_fille = identite.nom, identite.prenoms, identite.nom_jeune_fille
        for champ in ("structure", "direction", "sous_direction", "service"):
            setattr(self, champ, nom_structure(getattr(self, champ)))
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.nom} {self.prenoms}"

    @property
    def nom_complet(self) -> str:
        return f"{self.nom} {self.prenoms}".strip()

    @property
    def reliquat_conges(self) -> int:
        return self.conges_acquis - self.conges_consommes


class Acte(models.Model):
    class Domaine(models.TextChoices):
        CARRIERE = "carriere", "Carrière"
        SOCIAL = "social", "Action sociale"
        FORMATION = "formation", "Formation"
        CONGE = "conge", "Congé"

    class Statut(models.TextChoices):
        VALIDE = "valide", "Validé"
        ACCORDE = "accorde", "Accord acquis — papier à en-tête à établir"
        INSTRUCTION = "instruction", "En instruction"
        COMPLEMENT = "complement", "Complément requis"
        REJETE = "rejete", "Rejeté"

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="actes")
    reference = models.CharField(max_length=80)
    nature = models.CharField(max_length=120)
    titre = models.CharField(max_length=240)
    resume = models.TextField(blank=True)
    domaine = models.CharField(max_length=20, choices=Domaine.choices)
    statut = models.CharField(max_length=20, choices=Statut.choices)
    date_effet = models.DateField(null=True, blank=True)
    date_enregistrement = models.DateField()
    signataire = models.CharField(max_length=180, blank=True)
    publie = models.BooleanField(default=False)
    scan = models.FileField(upload_to="entetes/%Y/%m", blank=True)

    class Meta:
        indexes = [models.Index(fields=["date_enregistrement", "id"], name="acte_enregistrement"), models.Index(fields=["reference"], name="acte_reference")]
        ordering = ["-date_enregistrement", "-id"]


class ParcoursEtape(models.Model):
    ordre = models.PositiveSmallIntegerField(unique=True)
    acteur = models.CharField(max_length=80)
    titre = models.CharField(max_length=120)
    texte = models.TextField()
    metas = models.JSONField(default=list)

    class Meta:
        ordering = ["ordre"]


class MajProfil(models.Model):
    """Mise à jour du profil déposée par l'agent : elle n'entre au dossier qu'après validation d'un agent RH."""

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente de validation"
        VALIDEE = "validee", "Validée"
        REFUSEE = "refusee", "Refusée"

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="maj_profil")
    valeurs = models.JSONField(default=dict)
    statut = models.CharField(max_length=12, choices=Statut.choices, default=Statut.EN_ATTENTE)
    motif = models.TextField(blank=True)
    depose_le = models.DateTimeField()
    decide_le = models.DateTimeField(null=True, blank=True)
    decide_par = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["-depose_le"]


class Evaluation(models.Model):
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="evaluations")
    annee = models.PositiveSmallIntegerField()
    note = models.DecimalField(max_digits=4, decimal_places=2)
    mention = models.CharField(max_length=40)
    appreciation = models.TextField()
    evaluateur = models.CharField(max_length=120)
    fonction_evaluateur = models.CharField(max_length=160)
    statut = models.CharField(max_length=40, default="Notifiée")
    # Circuit de la notation : visa du DRH, puis notification à l'agent.
    avis_drh = models.TextField(blank=True)
    vise_le = models.DateTimeField(null=True, blank=True)
    notifiee_le = models.DateTimeField(null=True, blank=True)
    observation_agent = models.TextField(blank=True)

    class Meta:
        ordering = ["-annee"]


class ObjectifEvaluation(models.Model):
    """Objectif individuel du contrat de l'agent, noté par le supérieur hiérarchique."""

    evaluation = models.ForeignKey(Evaluation, on_delete=models.CASCADE, related_name="objectifs")
    ordre = models.PositiveSmallIntegerField()
    intitule = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    note = models.DecimalField(max_digits=4, decimal_places=2)
    ponderation = models.PositiveSmallIntegerField(help_text="En %")
    taux_atteinte = models.PositiveSmallIntegerField(help_text="En %")
    mention = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["ordre"]


class CritereEvaluation(models.Model):
    """Critère statutaire (compétence, encadrement, assiduité, éthique) noté sur 20."""

    evaluation = models.ForeignKey(Evaluation, on_delete=models.CASCADE, related_name="criteres")
    ordre = models.PositiveSmallIntegerField()
    libelle = models.CharField(max_length=120)
    note = models.DecimalField(max_digits=4, decimal_places=2)
    commentaire = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["ordre"]


class Enfant(models.Model):
    """Enfant à charge d'un agent, tel que déclaré dans son dossier."""

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="enfants")
    nom = models.CharField(max_length=120)
    prenoms = models.CharField(max_length=160)
    sexe = models.CharField(max_length=1, choices=[("H", "Garçon"), ("F", "Fille")])
    date_naissance = models.DateField(null=True, blank=True)
    lieu_naissance = models.CharField(max_length=160, blank=True)
    # Acte de naissance versé au dossier personnel numérique (rubrique « Actes d'état civil »).
    acte_naissance = models.ForeignKey("PieceJointe", null=True, blank=True, on_delete=models.SET_NULL, related_name="enfants_acte")

    class Meta:
        ordering = ["date_naissance", "id"]


class Diplome(models.Model):
    """Une ligne du parcours académique de l'agent : un agent peut en déclarer plusieurs."""

    NIVEAUX = [
        ("cepe", "CEPE"),
        ("bepc", "BEPC"),
        ("bac", "BAC"),
        ("licence", "Licence"),
        ("master", "Master"),
        ("doctorat", "Doctorat"),
    ]

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="diplomes")
    niveau_etude = models.CharField(max_length=10, choices=NIVEAUX)
    libelle = models.CharField(max_length=240, blank=True)
    domaine_formation = models.CharField(max_length=160, blank=True)
    # Justificatif versé au dossier personnel numérique (rubrique « Diplômes & Certifications »).
    piece = models.ForeignKey("PieceJointe", null=True, blank=True, on_delete=models.SET_NULL, related_name="diplomes")

    class Meta:
        ordering = ["id"]


class AyantDroit(models.Model):
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="ayants_droit")
    nom = models.CharField(max_length=160)
    lien = models.CharField(max_length=40)
    detail = models.CharField(max_length=160, blank=True)
    statut = models.CharField(max_length=40)
    initiales = models.CharField(max_length=4)

    class Meta:
        ordering = ["lien", "nom"]


class Formation(models.Model):
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="formations")
    intitule = models.CharField(max_length=200)
    organisme = models.CharField(max_length=160)
    debut = models.DateField()
    fin = models.DateField()
    heures = models.PositiveSmallIntegerField()
    statut = models.CharField(max_length=40)
    certification = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["-debut"]


class PieceJointe(models.Model):
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="pieces")
    intitule = models.CharField(max_length=200)
    categorie = models.CharField(max_length=80)
    date_depot = models.DateField()
    taille_ko = models.PositiveIntegerField()
    verifiee = models.BooleanField(default=True)
    fichier = models.FileField(upload_to="pieces/%Y/%m", blank=True)
    date_expiration = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["categorie", "-date_depot"]


class EtapeParcours(models.Model):
    """Événement du parcours fonction Publique d'un agent : nomination, promotion, mutation…"""

    class Type(models.TextChoices):
        NOMINATION = "nomination", "Nomination"
        PROMOTION = "promotion", "Promotion"
        MUTATION = "mutation", "Mutation"
        AUTRE = "autre", "Autre événement"

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="parcours")
    type = models.CharField(max_length=12, choices=Type.choices)
    intitule = models.CharField(max_length=200)
    date_effet = models.DateField()
    reference_acte = models.CharField(max_length=120, blank=True)
    detail = models.CharField(max_length=300, blank=True)
    document = models.FileField(upload_to="parcours/%Y/%m", blank=True, help_text="Acte qui prononce la nomination, la promotion ou la mutation")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_effet", "-id"]


class PositionAdministrative(models.Model):
    """Période pendant laquelle l'agent n'est pas en activité normale : détachement, mise à disposition, disponibilité, hors-cadre."""

    class Type(models.TextChoices):
        DETACHEMENT = "detachement", "Détachement"
        MISE_A_DISPOSITION = "mise_a_disposition", "Mise à disposition"
        DISPONIBILITE = "disponibilite", "Disponibilité"
        HORS_CADRE = "hors_cadre", "Position hors-cadre"
        EXCLUSION = "exclusion", "Exclusion temporaire"

    # Libellé porté par la situation de l'agent tant que la période est en cours.
    SITUATIONS = {
        "detachement": "En détachement",
        "mise_a_disposition": "Mis à disposition",
        "disponibilite": "En disponibilité",
        "hors_cadre": "Position hors-cadre",
        "exclusion": "Exclu temporairement",
    }

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="positions")
    # Exclusion temporaire prononcée par une procédure disciplinaire : la position suit la décision.
    procedure = models.ForeignKey("ProcedureDisciplinaire", null=True, blank=True, on_delete=models.CASCADE, related_name="positions")
    type = models.CharField(max_length=20, choices=Type.choices)
    structure_accueil = models.CharField(max_length=200, blank=True, help_text="Administration, société ou institution d'accueil")
    motif = models.CharField(max_length=200, blank=True)
    date_debut = models.DateField()
    date_fin = models.DateField(null=True, blank=True, help_text="Vide : la période est sans terme fixé")
    reference_acte = models.CharField(max_length=120, blank=True)
    detail = models.CharField(max_length=300, blank=True)
    document = models.FileField(upload_to="positions/%Y/%m", blank=True, help_text="Acte qui prononce la position")

    class Meta:
        ordering = ["-date_debut", "-id"]


PLAFOND_EXERCICE = 30


class DroitConge(models.Model):
    """Jours de congé annuel dus à un agent au titre d'un exercice ; le plus ancien se consomme en premier."""

    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name="droits_conges")
    annee = models.PositiveSmallIntegerField()
    jours_dus = models.PositiveSmallIntegerField(default=0)
    jours_pris = models.PositiveSmallIntegerField(default=0)
    # Reliquat annulé par le DRH : date et auteur de la remise à zéro.
    remis_a_zero_le = models.DateField(null=True, blank=True)
    remis_a_zero_par = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["annee"]
        constraints = [models.UniqueConstraint(fields=["agent", "annee"], name="droit_conge_agent_annee")]
        verbose_name = "droit de congé annuel"

    @property
    def restant(self) -> int:
        # On ne prend jamais plus de PLAFOND_EXERCICE jours au titre d'un seul exercice.
        return max(min(self.jours_dus, PLAFOND_EXERCICE) - self.jours_pris, 0)
