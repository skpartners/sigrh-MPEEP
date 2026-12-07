from django.db import migrations, models


class Migration(migrations.Migration):
    """« Vu » (ouverture) et « Lu » (confirmation) deviennent deux statuts distincts du suivi de lecture."""

    dependencies = [
        ("personnel", "0169_rattachement_equipe"),
    ]

    operations = [
        migrations.RenameField(model_name="lecturepublication", old_name="lue_le", new_name="vue_le"),
        migrations.AddField(model_name="lecturepublication", name="lu_le", field=models.DateTimeField(blank=True, null=True)),
    ]
