"""Compositions et états statistiques."""


from django.contrib.auth.models import User
from django.db import models




class CompositionStatistique(models.Model):
    """Tableau croisé dynamique composé par un utilisateur et recalculé à l'ouverture de l'écran."""

    nom = models.CharField(max_length=160)
    auteur = models.ForeignKey(User, on_delete=models.CASCADE, related_name="compositions_statistiques")
    sujet = models.SlugField(max_length=40, help_text="Source de données du tableau.")
    configuration = models.JSONField(
        default=dict,
        blank=True,
        help_text="Zones du tableau croisé (filtres, colonnes, lignes, valeurs), tri, options et graphique.",
    )
    # Champs des compositions d'avant les tableaux croisés, convertis à la lecture.
    mesure = models.SlugField(max_length=40, blank=True)
    axe_lignes = models.SlugField(max_length=40, blank=True)
    axe_colonnes = models.SlugField(max_length=40, blank=True)
    filtres = models.JSONField(default=list, blank=True)
    volets = models.JSONField(default=list, blank=True, help_text="Dossiers réunis dans la même composition.")
    creee_le = models.DateTimeField(auto_now_add=True)
    modifiee_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-modifiee_le", "-id"]
        verbose_name = "composition statistique"
        verbose_name_plural = "compositions statistiques"

    def __str__(self) -> str:
        return self.nom


class EtatStatistique(models.Model):
    """État composé : plusieurs graphiques, chacun avec son tableau et ses points à retenir, suivis d'une synthèse.

    La configuration porte le titre, les blocs (tableau croisé, titre, commentaires) et leur ordre.
    """

    nom = models.CharField(max_length=160)
    auteur = models.ForeignKey(User, on_delete=models.CASCADE, related_name="etats_statistiques")
    modele = models.SlugField(max_length=40, blank=True, help_text="Composition prête dont l'état est parti (état du personnel…).")
    configuration = models.JSONField(default=dict, blank=True)
    creee_le = models.DateTimeField(auto_now_add=True)
    modifiee_le = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-modifiee_le", "-id"]
        verbose_name = "état statistique composé"
        verbose_name_plural = "états statistiques composés"

    def __str__(self) -> str:
        return self.nom
