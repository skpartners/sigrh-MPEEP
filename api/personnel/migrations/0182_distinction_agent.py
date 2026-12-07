import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("personnel", "0181_dossierretraite_statut_fonction_publique")]

    operations = [
        migrations.AddField(
            model_name="distinctioncarriere",
            name="agent",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="distinctions", to="personnel.agent",
            ),
        ),
    ]
