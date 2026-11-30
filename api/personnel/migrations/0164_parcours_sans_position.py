from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0163_duree_unite"),
    ]

    operations = [
        migrations.AlterField(
            model_name="etapeparcours",
            name="type",
            field=models.CharField(
                choices=[
                    ("nomination", "Nomination"),
                    ("promotion", "Promotion"),
                    ("mutation", "Mutation"),
                    ("autre", "Autre événement"),
                ],
                max_length=12,
            ),
        ),
    ]
