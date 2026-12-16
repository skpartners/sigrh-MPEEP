from django.db import migrations


def appliquer(apps, _schema_editor):
    from personnel.habilitations_defaut import fermer_grh_au_chef_de_service

    fermer_grh_au_chef_de_service(apps.get_model("personnel", "FonctionHabilitation"), apps.get_model("personnel", "RoleMatrice"))


class Migration(migrations.Migration):
    """Le chef de service suit son équipe dans « Mon équipe » : il n'entre plus dans le module GRH."""

    dependencies = [("personnel", "0186_service_courrier")]
    operations = [migrations.RunPython(appliquer, migrations.RunPython.noop)]
