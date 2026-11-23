from django.db import migrations, models


def figer_couleurs(apps, _schema_editor):
    ParametresMinistere = apps.get_model("personnel", "ParametresMinistere")
    ParametresMinistere.objects.update(couleur_principale="#FF6600", couleur_accent="#084101")


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0155_couleurs_nationales"),
    ]

    operations = [
        migrations.AlterField(
            model_name="parametresministere",
            name="couleur_principale",
            field=models.CharField(default="#FF6600", help_text="Figée : orange du drapeau de la Côte d'Ivoire.", max_length=7),
        ),
        migrations.AlterField(
            model_name="parametresministere",
            name="couleur_accent",
            field=models.CharField(default="#084101", help_text="Figée : vert du drapeau de la Côte d'Ivoire.", max_length=7),
        ),
        migrations.RunPython(figer_couleurs, migrations.RunPython.noop),
    ]
