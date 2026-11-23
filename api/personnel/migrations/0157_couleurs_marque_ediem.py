from django.db import migrations, models


def figer_couleurs(apps, _schema_editor):
    ParametresMinistere = apps.get_model("personnel", "ParametresMinistere")
    ParametresMinistere.objects.update(couleur_principale="#954A00", couleur_accent="#006D40")


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0156_couleurs_drapeau"),
    ]

    operations = [
        migrations.AlterField(
            model_name="parametresministere",
            name="couleur_principale",
            field=models.CharField(default="#954A00", help_text="Figée : cacao de la marque e-DIEM.", max_length=7),
        ),
        migrations.AlterField(
            model_name="parametresministere",
            name="couleur_accent",
            field=models.CharField(default="#006D40", help_text="Figée : vert de la marque e-DIEM.", max_length=7),
        ),
        migrations.RunPython(figer_couleurs, migrations.RunPython.noop),
    ]
