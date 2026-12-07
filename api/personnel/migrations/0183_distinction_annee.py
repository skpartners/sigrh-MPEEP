from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("personnel", "0182_distinction_agent")]

    operations = [
        migrations.AddField(
            model_name="distinctioncarriere",
            name="annee",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
    ]
