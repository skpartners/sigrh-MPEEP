import secrets

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from personnel.sauvegarde import ErreurSauvegarde, sauvegarder


class Command(BaseCommand):
    help = "Sauvegarde chiffrée de la base et des fichiers déposés (voir personnel/sauvegarde.py)."

    def add_arguments(self, parser):
        parser.add_argument("--nouvelle-cle", action="store_true", help="Affiche une clé à inscrire dans api/.env.")

    def handle(self, *args, **options):
        if options["nouvelle_cle"]:
            self.stdout.write(f"SIGRH_SAUVEGARDE_CLE={secrets.token_urlsafe(32)}")
            return
        try:
            archive = sauvegarder()
        except (ErreurSauvegarde, OSError) as cause:
            _prevenir(str(cause))
            raise CommandError(str(cause)) from cause
        self.stdout.write(f"{timezone.localtime():%d/%m/%Y %H:%M} Sauvegarde : {archive} ({archive.stat().st_size // 1024} Ko)")


def _prevenir(motif: str) -> None:
    """Un échec la nuit passerait inaperçu : les administrateurs sont avertis dans l'application."""
    from personnel.models import Notification, Profil

    try:
        for profil in Profil.objects.filter(administrateur=True).select_related("user"):
            Notification.objects.create(
                destinataire=profil.user,
                categorie=Notification.Categorie.SYSTEME,
                titre="Sauvegarde en échec",
                message=motif[:500],
                lien="/app",
                creee_le=timezone.now(),
            )
    except Exception:  # noqa: BLE001 - base injoignable : le code de sortie reste le seul signal
        pass
