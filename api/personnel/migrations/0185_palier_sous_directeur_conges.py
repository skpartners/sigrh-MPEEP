from django.db import migrations, models


class Migration(migrations.Migration):
    """Étape du sous-directeur du personnel : active tant que le DRH n'est pas nommé."""

    dependencies = [("personnel", "0184_calendrier_conges_sans_campagne")]

    operations = [
        migrations.AlterField(
            model_name="planconge",
            name="palier",
            field=models.CharField(
                choices=[("agent", "Chez l'agent"), ("hierarchie", "Chez le supérieur"), ("rh", "Équipe RH"), ("sd", "Sous-directeur du personnel"), ("drh", "Validation finale"), ("publie", "Arrêté publié")],
                default="agent", max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name="repriseconge",
            name="palier",
            field=models.CharField(
                choices=[("hierarchie", "Chez le supérieur"), ("rh", "Équipe RH"), ("sd", "Sous-directeur du personnel"), ("drh", "Validation finale"), ("acceptee", "Acceptée"), ("refusee", "Refusée")],
                default="hierarchie", max_length=20,
            ),
        ),
    ]
