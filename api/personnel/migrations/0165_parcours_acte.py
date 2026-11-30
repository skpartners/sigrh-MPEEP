from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0164_parcours_sans_position"),
    ]

    operations = [
        migrations.AddField(
            model_name="etapeparcours",
            name="document",
            field=models.FileField(blank=True, help_text="Acte qui prononce la nomination, la promotion ou la mutation", upload_to="parcours/%Y/%m"),
        ),
    ]
