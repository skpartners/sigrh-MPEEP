from django.db import migrations, models


def figer_couleurs(apps, _schema_editor):
    ParametresMinistere = apps.get_model("personnel", "ParametresMinistere")
    ParametresMinistere.objects.update(couleur_principale="#954A00", couleur_accent="#7BF7B0")


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0153_droit_hors_ligne"),
    ]

    operations = [
        migrations.AlterField(
            model_name="parametresministere",
            name="couleur_principale",
            field=models.CharField(default="#954A00", help_text="Figée : orange des boutons et des liens d'e-MINDERPV.", max_length=7),
        ),
        migrations.AlterField(
            model_name="parametresministere",
            name="couleur_accent",
            field=models.CharField(default="#7BF7B0", help_text="Figée : vert clair des pastilles d'e-MINDERPV.", max_length=7),
        ),
        migrations.RunPython(figer_couleurs, migrations.RunPython.noop),
    ]
