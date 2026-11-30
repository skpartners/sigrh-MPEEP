from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0160_maj_profil_et_acte_autre"),
    ]

    operations = [
        migrations.AlterField(
            model_name="proceduredisciplinaire",
            name="sanction_nature",
            field=models.CharField(blank=True, help_text="Nature de la sanction prononcée (décision et exécution)", max_length=160),
        ),
        migrations.AlterField(
            model_name="sanctiondisciplinaire",
            name="nature",
            field=models.CharField(
                choices=[
                    ("avertissement", "Avertissement"),
                    ("blame", "Blâme"),
                    ("deplacement", "Déplacement d'office"),
                    ("retrogradation", "Rétrogradation"),
                    ("exclusion", "Exclusion temporaire"),
                    ("revocation", "Révocation"),
                ],
                max_length=160,
            ),
        ),
    ]
