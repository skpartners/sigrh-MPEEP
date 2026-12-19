from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("personnel", "0198_modele_document")]

    operations = [
        migrations.AddField(
            model_name="actedemandable",
            name="actif",
            field=models.BooleanField(default=True, help_text="Un acte désactivé n'est plus proposé aux agents ; il est conservé avec son modèle."),
        ),
    ]
