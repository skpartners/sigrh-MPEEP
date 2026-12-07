"""La programmation des effectifs ne connaît plus que des fonctionnaires.

Les contractuels déjà demandés ou retenus sont abandonnés : chaque total se ramène aux seuls fonctionnaires, et un besoin
qui ne demandait que des contractuels disparaît. La dotation ne distingue plus fonctionnaire et contractuel.
"""

from django.db import migrations, models


def ramener_aux_fonctionnaires(apps, schema_editor):
    FicheBesoin = apps.get_model("personnel", "FicheBesoin")
    ValidationBesoin = apps.get_model("personnel", "ValidationBesoin")
    FicheBesoin.objects.filter(fonctionnaires=0).delete()
    FicheBesoin.objects.update(volume=models.F("fonctionnaires"))
    ValidationBesoin.objects.update(volume=models.F("fonctionnaires"))


class Migration(migrations.Migration):

    dependencies = [
        ('personnel', '0166_publication_cible_structure'),
    ]

    operations = [
        migrations.RunPython(ramener_aux_fonctionnaires, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='fichebesoin',
            name='contractuels',
        ),
        migrations.RemoveField(
            model_name='mouvementagent',
            name='categorie',
        ),
        migrations.RemoveField(
            model_name='validationbesoin',
            name='contractuels',
        ),
        migrations.AlterField(
            model_name='fichebesoin',
            name='volume',
            field=models.PositiveSmallIntegerField(help_text='Fonctionnaires demandés'),
        ),
        migrations.AlterField(
            model_name='validationbesoin',
            name='volume',
            field=models.PositiveSmallIntegerField(help_text='Fonctionnaires validés à cette étape'),
        ),
    ]
