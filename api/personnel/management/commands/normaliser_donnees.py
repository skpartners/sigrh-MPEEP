"""Reprend les données déjà en base pour y appliquer les règles de `personnel/normes.py` (emplois, lieux, sexe, contacts, codes…).

Sans option, la commande ne modifie rien : elle écrit le rapport (nombre de valeurs touchées par champ, quelques exemples).
Avec `--appliquer`, elle met à jour en place (`UPDATE` par identifiant, sans `save()` : ni signaux, ni dates de modification).
Rejouée, elle ne change plus rien. Les noms, prénoms et structures ont leurs propres commandes
(`normaliser_identites`, `normaliser_structures`).
"""

from collections import defaultdict

from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import transaction

from personnel.normes import REGLES, valeurs_normalisees

EXEMPLES = 5


class Command(BaseCommand):
    help = "Applique les règles de normalisation aux données existantes (aperçu par défaut)."

    def add_arguments(self, parser):
        parser.add_argument("--appliquer", action="store_true", help="Écrit les changements en base.")

    def handle(self, *args, appliquer=False, **options):
        total = 0
        with transaction.atomic():
            for etiquette, champs in REGLES.items():
                modele = apps.get_model(etiquette)
                compte: dict[str, int] = defaultdict(int)
                exemples: dict[str, list[str]] = defaultdict(list)
                for instance in modele.objects.all().iterator():
                    changes = valeurs_normalisees(instance, champs)
                    if not changes:
                        continue
                    for champ, nouvelle in changes.items():
                        compte[champ] += 1
                        if len(exemples[champ]) < EXEMPLES:
                            exemples[champ].append(f"« {getattr(instance, champ)} » → « {nouvelle} »")
                    total += len(changes)
                    if appliquer:
                        modele.objects.filter(pk=instance.pk).update(**changes)
                for champ, nombre in compte.items():
                    self.stdout.write(f"{etiquette}.{champ} : {nombre}")
                    for exemple in exemples[champ]:
                        self.stdout.write(f"    {exemple}")
        verbe = "mises à jour" if appliquer else "à mettre à jour (relancez avec --appliquer)"
        self.stdout.write(self.style.SUCCESS(f"{total} valeur(s) {verbe}."))
