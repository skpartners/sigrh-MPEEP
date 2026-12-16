from django.db import migrations


def amorcer(apps, _schema_editor):
    from personnel.habilitations_defaut import appliquer_courrier

    appliquer_courrier(
        Module=apps.get_model("personnel", "ModuleHabilitation"),
        Fonction=apps.get_model("personnel", "FonctionHabilitation"),
        Role=apps.get_model("personnel", "RoleMatrice"),
        Compte=apps.get_model("personnel", "Profil"),
    )


class Migration(migrations.Migration):
    """Rôle « Courrier » et sa rubrique : le service courrier a son propre espace, comme les secrétaires."""

    dependencies = [("personnel", "0185_palier_sous_directeur_conges")]
    operations = [migrations.RunPython(amorcer, migrations.RunPython.noop)]
