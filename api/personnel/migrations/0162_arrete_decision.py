from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0161_sanction_saisie_libre"),
    ]

    operations = [
        migrations.AddField(
            model_name="proceduredisciplinaire",
            name="arrete",
            field=models.FileField(blank=True, help_text="Arrêté ou décision qui prononce la sanction", upload_to="discipline/arretes/%Y/%m"),
        ),
    ]
