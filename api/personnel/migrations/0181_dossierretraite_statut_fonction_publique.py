from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("personnel", "0180_dossier_confidentiel")]

    operations = [
        migrations.AlterField(
            model_name="dossierretraite",
            name="statut",
            field=models.CharField(
                choices=[
                    ("notifie", "Agent notifié"),
                    ("reception", "Réception des dossiers"),
                    ("fonction_publique", "Transmission à la Fonction publique"),
                    ("transmis", "Transmission à la CGRAE"),
                ],
                default="notifie",
                max_length=20,
            ),
        ),
    ]
