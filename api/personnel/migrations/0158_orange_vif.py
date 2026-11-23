from django.db import migrations, models


def figer_couleurs(apps, _schema_editor):
    ParametresMinistere = apps.get_model("personnel", "ParametresMinistere")
    ParametresMinistere.objects.update(couleur_principale="#FF8200", couleur_accent="#006D40")


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0157_couleurs_marque_ediem"),
    ]

    operations = [
        migrations.AlterField(
            model_name="parametresministere",
            name="couleur_principale",
            field=models.CharField(default="#FF8200", help_text="Figée : orange vif de l'application.", max_length=7),
        ),
        migrations.RunPython(figer_couleurs, migrations.RunPython.noop),
    ]
