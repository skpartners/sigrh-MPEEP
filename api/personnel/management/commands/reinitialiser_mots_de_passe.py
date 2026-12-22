"""Remet le mot de passe d'origine (`matricule@2026`) à tous les comptes, sauf l'administrateur.

Chaque agent devra le changer à sa prochaine connexion. Les sessions ouvertes sont fermées.
Sans option, la commande ne modifie rien : elle dit combien de comptes seraient touchés.
Avec `--appliquer`, elle écrit en base. `--matricule` (répétable) limite l'opération à ces comptes ;
un matricule inconnu, ou celui de l'administrateur, arrête la commande sans rien modifier.
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from rest_framework.authtoken.models import Token

from personnel.import_effectif import MOT_DE_PASSE_INITIAL
from personnel.models import EchecConnexion


class Command(BaseCommand):
    help = "Remet le mot de passe d'origine à tous les comptes sauf l'administrateur, avec changement obligatoire (aperçu par défaut)."

    def add_arguments(self, parser):
        parser.add_argument("--appliquer", action="store_true", help="Écrit les changements en base.")
        parser.add_argument("--matricule", action="append", default=[], help="Ne traite que ce matricule (option répétable).")

    def handle(self, *args, appliquer=False, matricule=(), **options):
        comptes = User.objects.filter(profil__administrateur=False, is_superuser=False).select_related("profil").order_by("username")
        if matricule:
            comptes = comptes.filter(username__in=[m.strip() for m in matricule])
        comptes = list(comptes)
        if matricule:
            trouves = {user.username for user in comptes}
            absents = [m.strip() for m in matricule if m.strip() not in trouves]
            if absents:
                raise CommandError(f"Aucun compte réinitialisable pour : {', '.join(absents)} (matricule inconnu, ou compte administrateur, que la commande ne touche jamais). Vérifiez la casse.")
        if not appliquer:
            noms = f" : {', '.join(f'{u.username} ({u.last_name} {u.first_name})'.strip() for u in comptes)}" if matricule else ""
            self.stdout.write(f"{len(comptes)} compte(s) seraient remis au mot de passe d'origine (administrateur exclu){noms}. Relancez avec --appliquer.")
            return
        with transaction.atomic():
            for user in comptes:
                user.set_password(MOT_DE_PASSE_INITIAL.format(matricule=user.username))
                user.save(update_fields=["password"])
                user.profil.mot_de_passe_a_changer = True
                user.profil.save(update_fields=["mot_de_passe_a_changer"])
            ids = [user.pk for user in comptes]
            Token.objects.filter(user_id__in=ids).delete()
            EchecConnexion.objects.filter(matricule__in=[user.username.lower() for user in comptes]).delete()
        self.stdout.write(self.style.SUCCESS(f"{len(comptes)} compte(s) remis au mot de passe d'origine ; changement exigé à la prochaine connexion."))
