from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from personnel.sauvegarde import ErreurSauvegarde, derniere, essayer, extraire


class Command(BaseCommand):
    help = "Essaie une sauvegarde (--essai) ou la déballe dans un dossier (--vers). Ne touche jamais à la base en service."

    def add_arguments(self, parser):
        parser.add_argument("archive", nargs="?", help="Fichier .sauve ; le plus récent par défaut.")
        choix = parser.add_mutually_exclusive_group(required=True)
        choix.add_argument("--essai", action="store_true", help="Restaure dans une base jetable et contrôle le contenu.")
        choix.add_argument("--vers", help="Dossier où déchiffrer la base et les fichiers.")

    def handle(self, *args, **options):
        try:
            archive = Path(options["archive"]) if options["archive"] else derniere()
            if options["essai"]:
                for ligne in essayer(archive):
                    self.stdout.write(ligne)
                self.stdout.write(f"Essai réussi : {archive.name}")
                return
            releve = extraire(archive, Path(options["vers"]))
            self.stdout.write(f"Sauvegarde du {releve['date']} déballée dans {options['vers']}.")
        except (ErreurSauvegarde, OSError) as cause:
            raise CommandError(str(cause)) from cause
