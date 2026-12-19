from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("personnel", "0199_acte_demandable_actif")]

    operations = [
        migrations.AddField(
            model_name="typeconge",
            name="actif",
            field=models.BooleanField(default=True, help_text="Un congé désactivé n'est plus proposé aux agents ; il est conservé avec son modèle de certificat."),
        ),
    ]
