import django.db.models.deletion
from django.db import migrations, models


def poser_acte_autre(apps, _schema_editor):
    ActeDemandable = apps.get_model("personnel", "ActeDemandable")
    if ActeDemandable.objects.filter(code="autre").exists():
        return
    dernier = ActeDemandable.objects.order_by("-ordre").values_list("ordre", flat=True).first() or 0
    ActeDemandable.objects.create(
        code="autre",
        libelle="Autre",
        icone="edit_note",
        periode=False,
        destinataire=False,
        justificatif="Vous pouvez joindre les pièces utiles à votre demande.",
        justificatif_obligatoire=False,
        ordre=dernier + 1,
    )


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0159_couleurs_drapeau_officielles"),
    ]

    operations = [
        migrations.CreateModel(
            name="MajProfil",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("valeurs", models.JSONField(default=dict)),
                ("statut", models.CharField(choices=[("en_attente", "En attente de validation"), ("validee", "Validée"), ("refusee", "Refusée")], default="en_attente", max_length=12)),
                ("motif", models.TextField(blank=True)),
                ("depose_le", models.DateTimeField()),
                ("decide_le", models.DateTimeField(blank=True, null=True)),
                ("decide_par", models.CharField(blank=True, max_length=120)),
                ("agent", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="maj_profil", to="personnel.agent")),
            ],
            options={"ordering": ["-depose_le"]},
        ),
        migrations.CreateModel(
            name="PieceDemande",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("fichier", models.FileField(upload_to="justificatifs/%Y/%m")),
                ("demande", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="pieces_jointes", to="personnel.demande")),
            ],
        ),
        migrations.RunPython(poser_acte_autre, migrations.RunPython.noop),
    ]
