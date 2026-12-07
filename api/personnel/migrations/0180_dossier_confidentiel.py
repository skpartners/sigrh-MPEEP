from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("personnel", "0179_profil_acces_personnel")]

    operations = [
        migrations.AddField(
            model_name="dossierencours",
            name="confidentiel",
            field=models.BooleanField(default=False),
        ),
    ]
