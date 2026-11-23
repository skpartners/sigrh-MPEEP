from django.db import migrations, models


def figer_couleurs(apps, _schema_editor):
    ParametresMinistere = apps.get_model("personnel", "ParametresMinistere")
    ParametresMinistere.objects.update(couleur_principale="#FF8200", couleur_accent="#009A44")


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0158_orange_vif"),
    ]

    operations = [
        migrations.AlterField(
            model_name="parametresministere",
            name="couleur_principale",
            field=models.CharField(default="#FF8200", help_text="Figée : orange du drapeau, Pantone 151 C.", max_length=7),
        ),
        migrations.AlterField(
            model_name="parametresministere",
            name="couleur_accent",
            field=models.CharField(default="#009A44", help_text="Figée : vert du drapeau, Pantone 347 C.", max_length=7),
        ),
        migrations.RunPython(figer_couleurs, migrations.RunPython.noop),
    ]
