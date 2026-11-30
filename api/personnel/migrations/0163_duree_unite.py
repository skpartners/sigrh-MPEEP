from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0162_arrete_decision"),
    ]

    operations = [
        migrations.AddField(
            model_name="proceduredisciplinaire",
            name="duree_unite",
            field=models.CharField(
                choices=[("jours", "Jours"), ("mois", "Mois"), ("annees", "Années")],
                default="jours",
                help_text="Unité de la durée saisie : jours, mois ou années",
                max_length=10,
            ),
        ),
    ]
