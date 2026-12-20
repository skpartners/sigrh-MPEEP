"""Notifications et messagerie."""


from django.contrib.auth.models import User
from django.db import models




class Notification(models.Model):
    class Categorie(models.TextChoices):
        VISA = "visa", "Visa à apposer"
        DEMANDE = "demande", "Demande en circuit"
        RELEVE = "releve", "Avis et mouvements"
        DOSSIER = "dossier", "Dossier agent"
        SYSTEME = "systeme", "Système"

    destinataire = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    categorie = models.CharField(max_length=20, choices=Categorie.choices)
    titre = models.CharField(max_length=160)
    message = models.CharField(max_length=280)
    lien = models.CharField(max_length=200, blank=True, help_text="Route du front ouverte au clic")
    urgente = models.BooleanField(default=False)
    lue = models.BooleanField(default=False)
    creee_le = models.DateTimeField()

    class Meta:
        indexes = [models.Index(fields=["destinataire", "lue", "-creee_le"], name="notification_boite")]
        ordering = ["lue", "-creee_le"]


class Conversation(models.Model):
    sujet = models.CharField(max_length=160, blank=True, help_text="Vide pour un échange à deux")
    participants = models.ManyToManyField(User, through="Participation", related_name="conversations")
    mise_a_jour = models.DateTimeField(help_text="Date du dernier message, pour le tri")

    class Meta:
        ordering = ["-mise_a_jour"]


class Participation(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="participations")
    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE, related_name="participations")
    lu_jusqu_a = models.DateTimeField(null=True, blank=True)
    # Le client de ce participant a reçu les messages jusqu'ici (double coche grise).
    recu_jusqu_a = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("conversation", "utilisateur")]


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    auteur = models.ForeignKey(User, on_delete=models.CASCADE, related_name="messages_envoyes")
    texte = models.TextField(max_length=2000, blank=True)
    envoye_le = models.DateTimeField()
    # Message cité en réponse, et suppression « pour tous » (le texte et les médias sont alors effacés).
    reponse_a = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="reponses")
    supprime = models.BooleanField(default=False)

    class Meta:
        ordering = ["envoye_le", "id"]
        indexes = [models.Index(fields=["conversation", "envoye_le"])]


class PieceMessage(models.Model):
    """Média joint à un message. Le fichier ne se garde que 48 h : ensuite il est supprimé, la ligne reste pour l'indiquer."""

    class Categorie(models.TextChoices):
        IMAGE = "image", "Image"
        AUDIO = "audio", "Audio"
        VIDEO = "video", "Vidéo"
        DOCUMENT = "document", "Document"

    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="pieces")
    fichier = models.FileField(upload_to="messagerie/%Y/%m/%d", blank=True)
    apercu = models.FileField(upload_to="messagerie/apercus/%Y/%m/%d", blank=True)
    nom = models.CharField(max_length=200)
    type_contenu = models.CharField(max_length=120)
    taille = models.PositiveIntegerField(default=0)
    categorie = models.CharField(max_length=10, choices=Categorie.choices)
    expire_le = models.DateTimeField()
    expiree = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["expiree", "expire_le"])]
